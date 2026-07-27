from django.db import models
from django.conf import settings
from django.utils import timezone
from core.constants import KERALA_DISTRICTS, BLOOD_GROUPS

REQUEST_PRIORITY = [
    ('normal', 'Normal'),
    ('urgent', 'Urgent'),
    ('emergency', 'Emergency'),
]

REQUEST_STATUS = [
    ('pending', 'Pending'),
    ('matched', 'Matched'),
    ('in_transit', 'In Transit'),
    ('fulfilled', 'Fulfilled'),
    ('cancelled', 'Cancelled'),
]

HOSPITAL_STATUS = [
    ('pending', 'Pending Approval'),
    ('active', 'Active'),
    ('suspended', 'Suspended'),
]


class HospitalProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='hospital_profile'
    )
    hospital_id        = models.CharField(max_length=20, unique=True, blank=True)
    hospital_name      = models.CharField(max_length=200)
    registration_number= models.CharField(max_length=100, unique=True)
    district           = models.CharField(max_length=30, choices=KERALA_DISTRICTS)
    address            = models.TextField()
    phone              = models.CharField(max_length=15)
    email              = models.EmailField()
    latitude           = models.FloatField(null=True, blank=True)
    longitude          = models.FloatField(null=True, blank=True)
    status             = models.CharField(max_length=15, choices=HOSPITAL_STATUS, default='pending')
    total_requests     = models.IntegerField(default=0)
    fulfilled_requests = models.IntegerField(default=0)
    created_at         = models.DateTimeField(auto_now_add=True)
    updated_at         = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.hospital_name} ({self.district})"

    def save(self, *args, **kwargs):
        if not self.hospital_id:
            import uuid
            self.hospital_id = f"HSP{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    @property
    def fulfillment_rate(self):
        if self.total_requests == 0:
            return 0
        return round((self.fulfilled_requests / self.total_requests) * 100, 1)

    class Meta:
        verbose_name = 'Hospital Profile'
        verbose_name_plural = 'Hospital Profiles'
        ordering = ['hospital_name']


class BloodRequest(models.Model):
    hospital           = models.ForeignKey(
        HospitalProfile,
        on_delete=models.CASCADE,
        related_name='blood_requests'
    )
    request_id         = models.CharField(max_length=20, unique=True, blank=True)
    blood_group        = models.CharField(max_length=5, choices=BLOOD_GROUPS)
    units_required     = models.FloatField(default=1.0)
    units_fulfilled    = models.FloatField(default=0.0)
    priority           = models.CharField(max_length=10, choices=REQUEST_PRIORITY, default='normal')
    status             = models.CharField(max_length=15, choices=REQUEST_STATUS, default='pending')
    patient_name       = models.CharField(max_length=100, blank=True)
    reason             = models.CharField(max_length=200, blank=True)
    notes              = models.TextField(blank=True)
    required_by        = models.DateTimeField(null=True, blank=True)
    matched_donor      = models.ForeignKey(
        'donor.DonorProfile',
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='matched_requests'
    )
    created_at         = models.DateTimeField(auto_now_add=True)
    updated_at         = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"REQ-{self.request_id} | {self.blood_group} | {self.hospital.hospital_name}"

    def save(self, *args, **kwargs):
        if not self.request_id:
            import uuid
            self.request_id = f"REQ{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    @property
    def is_emergency(self):
        return self.priority == 'emergency'

    @property
    def units_pending(self):
        return self.units_required - self.units_fulfilled

    class Meta:
        verbose_name = 'Blood Request'
        verbose_name_plural = 'Blood Requests'
        ordering = ['-created_at']


class RequestTracking(models.Model):
    request      = models.OneToOneField(
        BloodRequest,
        on_delete=models.CASCADE,
        related_name='tracking'
    )
    donor_lat    = models.FloatField(null=True, blank=True)
    donor_lng    = models.FloatField(null=True, blank=True)
    distance_km  = models.FloatField(null=True, blank=True)
    eta_minutes  = models.IntegerField(null=True, blank=True)
    last_updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Tracking: {self.request.request_id}"

    class Meta:
        verbose_name = 'Request Tracking'