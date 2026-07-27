from django.db import models,transaction
from django.conf import settings
from django.utils import timezone
from core.constants import BLOOD_GROUPS, KERALA_DISTRICTS
from django.core.exceptions import ValidationError

UNIT_STATUS = [
    ('available', 'Available'),
    ('reserved',  'Reserved'),
    ('used',      'Used'),
    ('expired',   'Expired'),
    ('discarded', 'Discarded'),
]

TRANSFER_STATUS = [
    ('pending',   'Pending'),
    ('approved',  'Approved'),
    ('in_transit','In Transit'),
    ('completed', 'Completed'),
    ('rejected',  'Rejected'),
]

BLOODBANK_STATUS = [
    ('pending', 'Pending Approval'),
    ('active',  'Active'),
    ('suspended','Suspended'),
]


class BloodBankProfile(models.Model):
    user              = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='bloodbank_profile'
    )
    bloodbank_id      = models.CharField(max_length=20, unique=True, blank=True)
    bank_name         = models.CharField(max_length=200)
    license_number    = models.CharField(max_length=100, unique=True)
    district          = models.CharField(max_length=30, choices=KERALA_DISTRICTS)
    address           = models.TextField()
    phone             = models.CharField(max_length=15)
    email             = models.EmailField()
    latitude          = models.FloatField(null=True, blank=True)
    longitude         = models.FloatField(null=True, blank=True)
    status            = models.CharField(max_length=15, choices=BLOODBANK_STATUS, default='pending')
    total_units       = models.IntegerField(default=0)
    created_at        = models.DateTimeField(auto_now_add=True)
    updated_at        = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.bank_name} ({self.district})"

    def save(self, *args, **kwargs):
        if not self.bloodbank_id:
            import uuid
            self.bloodbank_id = f"BBK{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    @property
    def available_units(self):
        return self.blood_units.filter(status='available').count()

    @property
    def expiring_soon(self):
        from datetime import timedelta
        expiry_threshold = timezone.now().date() + timedelta(days=7)
        return self.blood_units.filter(
            status='available',
            expiry_date__lte=expiry_threshold
        ).count()

    class Meta:
        verbose_name = 'Blood Bank Profile'
        verbose_name_plural = 'Blood Bank Profiles'
        ordering = ['bank_name']


class BloodUnit(models.Model):
    blood_bank        = models.ForeignKey(
        BloodBankProfile,
        on_delete=models.CASCADE,
        related_name='blood_units'
    )
    unit_id           = models.CharField(max_length=20, unique=True, blank=True)
    blood_group       = models.CharField(max_length=5, choices=BLOOD_GROUPS)
    donor_name        = models.CharField(max_length=100, blank=True)
    donor_id          = models.CharField(max_length=20, blank=True)
    collected_date    = models.DateField()
    expiry_date       = models.DateField()
    status            = models.CharField(max_length=15, choices=UNIT_STATUS, default='available')
    notes             = models.TextField(blank=True)
    created_at        = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.unit_id} | {self.blood_group} | {self.status}"

    def save(self, *args, **kwargs):
        if not self.unit_id:
            import uuid
            self.unit_id = f"BU{uuid.uuid4().hex[:8].upper()}"
        if not self.expiry_date and self.collected_date:
            from datetime import timedelta
            self.expiry_date = self.collected_date + timedelta(days=35)
        super().save(*args, **kwargs)

    @property
    def is_expired(self):
        return timezone.now().date() > self.expiry_date

    @property
    def days_until_expiry(self):
        delta = self.expiry_date - timezone.now().date()
        return delta.days

    @property
    def expiry_status(self):
        days = self.days_until_expiry
        if days < 0:
            return 'expired'
        elif days <= 3:
            return 'critical'
        elif days <= 7:
            return 'warning'
        return 'good'

    class Meta:
        verbose_name = 'Blood Unit'
        verbose_name_plural = 'Blood Units'
        ordering = ['expiry_date']

class BloodTransfer(models.Model):
    transfer_id       = models.CharField(max_length=20, unique=True, blank=True)
    from_bank         = models.ForeignKey(
        BloodBankProfile,
        on_delete=models.CASCADE,
        related_name='outgoing_transfers'
    )
    to_hospital_name  = models.CharField(max_length=200)
    to_hospital       = models.ForeignKey(
        'hospital.HospitalProfile',
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='incoming_transfers'
    )
    blood_group       = models.CharField(max_length=5, choices=BLOOD_GROUPS)
    units             = models.IntegerField(default=1)
    status            = models.CharField(max_length=15, choices=TRANSFER_STATUS, default='pending')
    transfer_date     = models.DateField(null=True, blank=True)
    notes             = models.TextField(blank=True)
    created_at        = models.DateTimeField(auto_now_add=True)
    updated_at        = models.DateTimeField(auto_now=True)
    blood_units       = models.ManyToManyField(
        'BloodUnit',
        blank=True,
        related_name='transfers',
    )

    def __str__(self):
        return f"{self.transfer_id} | {self.blood_group} → {self.to_hospital_name}"

    def save(self, *args, **kwargs):
        if not self.transfer_id:
            import uuid
            self.transfer_id = f"TRF{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    @transaction.atomic
    def reserve_units(self):
        """
        Lock the exact BloodUnit rows for this transfer at creation time.
        Uses select_for_update() so two staff members can't reserve the
        same units in a race condition.
        """
        if self.blood_units.exists():
            return  # already reserved, don't double-assign

        available = list(
            BloodUnit.objects.select_for_update()
            .filter(
                blood_bank=self.from_bank,
                blood_group=self.blood_group,
                status='available',
            )
            .order_by('expiry_date')[: self.units]
        )

        if len(available) < self.units:
            raise ValidationError(
                f"Only {len(available)} unit(s) of {self.blood_group} available, "
                f"but {self.units} requested."
            )

        self.blood_units.set(available)
        BloodUnit.objects.filter(
            pk__in=[u.pk for u in available]
        ).update(status='reserved')

    @transaction.atomic
    def mark_completed(self):
        """Hospital confirmed receipt — units are permanently consumed."""
        self.blood_units.all().update(status='used')
        self.status = 'completed'
        self.save(update_fields=['status', 'updated_at'])

    @transaction.atomic
    def mark_rejected(self):
        """Hospital declined — release units back to available stock."""
        self.blood_units.all().update(status='available')
        self.status = 'rejected'
        self.save(update_fields=['status', 'updated_at'])

    class Meta:
        verbose_name = 'Blood Transfer'
        verbose_name_plural = 'Blood Transfers'
        ordering = ['-created_at']