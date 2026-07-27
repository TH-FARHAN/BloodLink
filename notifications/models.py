from django.db import models
from django.conf import settings

NOTIFICATION_TYPES = [
    ('donation_request_created',  'Donation Request Created'),
    ('donation_request_accepted', 'Donation Request Accepted'),
    ('donation_request_rejected', 'Donation Request Rejected'),
    ('donation_request_info',     'More Info Requested'),
    ('blood_request_created',     'Blood Request Created'),
    ('blood_request_responded',   'Blood Request Responded'),
    ('emergency_created',         'Emergency Request Created'),
    ('appointment_scheduled',     'Appointment Scheduled'),
    ('appointment_completed',     'Appointment Completed'),
    ('donation_completed',        'Donation Completed'),
    ('inventory_low',             'Inventory Low Stock'),
    ('inventory_available',       'Inventory Available'),
    ('emergency_alert',           'Emergency Alert'),
    ('admin_alert',               'Admin Alert'),
    ('donation_request_cancelled', 'Donation Request Cancelled'),
]

PRIORITY_LEVELS = [
    ('normal',    'Normal'),
    ('high',      'High'),
    ('emergency', 'Emergency'),
]


class Notification(models.Model):
    recipient       = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications'
    )
    notification_type = models.CharField(max_length=40, choices=NOTIFICATION_TYPES)
    title           = models.CharField(max_length=200)
    message         = models.TextField()
    priority        = models.CharField(max_length=10, choices=PRIORITY_LEVELS, default='normal')
    is_read         = models.BooleanField(default=False)
    action_url      = models.CharField(max_length=300, blank=True)
    related_object_id = models.IntegerField(null=True, blank=True)
    created_at      = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Notification'

    def __str__(self):
        return f"{self.recipient.username} — {self.title}"

    def mark_read(self):
        self.is_read = True
        self.save(update_fields=['is_read'])


class DonationRequest(models.Model):
    """Donor → Hospital/BloodBank donation request"""
    STATUS_CHOICES = [
        ('pending',     'Pending'),
        ('accepted',    'Accepted'),
        ('rejected',    'Rejected'),
        ('info_needed', 'Info Needed'),
        ('scheduled',   'Scheduled'),
        ('completed',   'Completed'),
        ('cancelled',   'Cancelled'),
    ]
    TARGET_TYPE = [
        ('hospital',   'Hospital'),
        ('bloodbank',  'Blood Bank'),
    ]

    donor           = models.ForeignKey(
        'donor.DonorProfile',
        on_delete=models.CASCADE,
        related_name='donation_requests'
    )
    target_type     = models.CharField(max_length=10, choices=TARGET_TYPE)
    hospital        = models.ForeignKey(
        'hospital.HospitalProfile',
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='incoming_donation_requests'
    )
    blood_bank      = models.ForeignKey(
        'bloodbank.BloodBankProfile',
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='incoming_donation_requests'
    )
    status          = models.CharField(max_length=15, choices=STATUS_CHOICES, default='pending')
    message         = models.TextField(blank=True)
    response_note   = models.TextField(blank=True)
    scheduled_date  = models.DateField(null=True, blank=True)
    scheduled_time  = models.TimeField(null=True, blank=True)
    created_at      = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"DonReq {self.pk} — {self.donor} → {self.status}"

    @property
    def target_name(self):
        if self.hospital:
            return self.hospital.hospital_name
        if self.blood_bank:
            return self.blood_bank.bank_name
        return 'Unknown'

    @property
    def target_user(self):
        if self.hospital:
            return self.hospital.user
        if self.blood_bank:
            return self.blood_bank.user
        return None


class BloodRequestResponse(models.Model):
    """Donor response to a hospital/bloodbank blood request"""
    RESPONSE_CHOICES = [
        ('accepted',       'Accepted'),
        ('rejected',       'Rejected'),
        ('not_available',  'Not Available'),
    ]

    blood_request   = models.ForeignKey(
        'hospital.BloodRequest',
        on_delete=models.CASCADE,
        related_name='donor_responses'
    )
    donor           = models.ForeignKey(
        'donor.DonorProfile',
        on_delete=models.CASCADE,
        related_name='blood_request_responses'
    )
    response        = models.CharField(max_length=15, choices=RESPONSE_CHOICES)
    note            = models.TextField(blank=True)
    created_at      = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ('blood_request', 'donor')

    def __str__(self):
        return f"{self.donor} → REQ#{self.blood_request.request_id}: {self.response}"
