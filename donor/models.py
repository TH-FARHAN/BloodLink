from django.db import models
from django.conf import settings
from django.utils import timezone
from core.constants import BLOOD_GROUPS, KERALA_DISTRICTS

AVAILABILITY_STATUS = [
    ('available', 'Available'),
    ('busy', 'Busy'),
    ('unavailable', 'Unavailable'),
    ('unknown', 'Unknown'), 
]

DONATION_STATUS = [
    ('scheduled', 'Scheduled'),
    ('completed', 'Completed'),
    ('cancelled', 'Cancelled'),
]

APPOINTMENT_STATUS = [
    ('pending', 'Pending'),
    ('confirmed', 'Confirmed'),
    ('completed', 'Completed'),
    ('cancelled', 'Cancelled'),
]

JOURNEY_STATUS = [
    ('collected', 'Collected'),
    ('stored', 'Stored'),
    ('issued', 'Issued'),
    ('used', 'Used'),
    ('life_impacted', 'Life Impacted'),
]


class DonorProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='donor_profile'
    )
    donor_id = models.CharField(max_length=20, unique=True, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    weight = models.FloatField(null=True, blank=True, help_text='Weight in kg')
    address = models.TextField(blank=True)
    emergency_contact = models.CharField(max_length=15, blank=True)
    availability_status = models.CharField(
        max_length=15,
        choices=AVAILABILITY_STATUS,
        default='available'
    )
    total_donations = models.IntegerField(default=0)
    reliability_score = models.IntegerField(default=50)
    last_donation_date = models.DateField(null=True, blank=True)
    is_eligible = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Donor: {self.user.username} ({self.donor_id})"

    def save(self, *args, **kwargs):
        if not self.donor_id:
            import uuid
            self.donor_id = f"DLK{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    @property
    def next_eligible_date(self):
        if self.last_donation_date:
            from datetime import timedelta
            return self.last_donation_date + timedelta(days=90)
        return None

    @property
    def can_donate(self):
        if not self.is_eligible:
            return False
        if not self.last_donation_date:  # ← never donated, always eligible
            return True
        from datetime import timedelta
        return timezone.now().date() >= self.last_donation_date + timedelta(days=90)

    class Meta:
        verbose_name = 'Donor Profile'
        verbose_name_plural = 'Donor Profiles'


class DonationRecord(models.Model):
    donor = models.ForeignKey(
        DonorProfile,
        on_delete=models.CASCADE,
        related_name='donations'
    )
    blood_group = models.CharField(max_length=5, choices=BLOOD_GROUPS)
    units = models.FloatField(default=1.0)
    donation_date = models.DateField()
    hospital_name = models.CharField(max_length=200)
    district = models.CharField(max_length=30, choices=KERALA_DISTRICTS, blank=True)
    status = models.CharField(max_length=15, choices=DONATION_STATUS, default='completed')
    certificate_number = models.CharField(max_length=50, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.donor.user.username} - {self.blood_group} - {self.donation_date}"

    class Meta:
        ordering = ['-donation_date']
        verbose_name = 'Donation Record'
        verbose_name_plural = 'Donation Records'


class Appointment(models.Model):
    donor = models.ForeignKey(
        DonorProfile,
        on_delete=models.CASCADE,
        related_name='appointments'
    )
    hospital_name = models.CharField(max_length=200)
    hospital_place_id = models.CharField(max_length=100, blank=True)
    district = models.CharField(max_length=30, choices=KERALA_DISTRICTS)
    appointment_date = models.DateField()
    appointment_time = models.TimeField()
    status = models.CharField(max_length=15, choices=APPOINTMENT_STATUS, default='pending')
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.donor.user.username} - {self.hospital_name} - {self.appointment_date}"

    class Meta:
        ordering = ['-appointment_date']
        verbose_name = 'Appointment'
        verbose_name_plural = 'Appointments'


class BloodJourney(models.Model):
    donation = models.OneToOneField(
        DonationRecord,
        on_delete=models.CASCADE,
        related_name='journey'
    )
    collected_at = models.DateTimeField(null=True, blank=True)
    stored_at = models.DateTimeField(null=True, blank=True)
    issued_at = models.DateTimeField(null=True, blank=True)
    used_at = models.DateTimeField(null=True, blank=True)
    life_impacted_at = models.DateTimeField(null=True, blank=True)
    current_status = models.CharField(max_length=20, choices=JOURNEY_STATUS, default='collected')
    recipient_hospital = models.CharField(max_length=200, blank=True)
    impact_message = models.TextField(blank=True)

    def __str__(self):
        return f"Journey: {self.donation} - {self.current_status}"

    class Meta:
        verbose_name = 'Blood Journey'
        verbose_name_plural = 'Blood Journeys'
