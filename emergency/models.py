from django.db import models
from django.conf import settings
from django.utils import timezone
from core.constants import BLOOD_GROUPS, KERALA_DISTRICTS

SOS_STATUS = [
    ('active',    'Active'),
    ('matched',   'Matched'),
    ('fulfilled', 'Fulfilled'),
    ('cancelled', 'Cancelled'),
]

PRIORITY_LEVEL = [
    ('critical',  'Critical'),
    ('high',      'High'),
    ('medium',    'Medium'),
]


class SOSRequest(models.Model):
    sos_id           = models.CharField(max_length=20, unique=True, blank=True)
    requested_by     = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='sos_requests'
    )
    blood_group      = models.CharField(max_length=5, choices=BLOOD_GROUPS)
    units_required   = models.IntegerField(default=1)
    patient_name     = models.CharField(max_length=100, blank=True)
    hospital_name    = models.CharField(max_length=200)
    district         = models.CharField(max_length=30, choices=KERALA_DISTRICTS)
    contact_number   = models.CharField(max_length=15)
    priority         = models.CharField(max_length=10, choices=PRIORITY_LEVEL, default='critical')
    status           = models.CharField(max_length=15, choices=SOS_STATUS, default='active')
    additional_notes = models.TextField(blank=True)
    matched_donors   = models.ManyToManyField(
        'donor.DonorProfile',
        blank=True,
        related_name='sos_matches'
    )
    ai_match_score   = models.IntegerField(default=0)
    created_at       = models.DateTimeField(auto_now_add=True)
    updated_at       = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"SOS-{self.sos_id} | {self.blood_group} | {self.hospital_name}"

    def save(self, *args, **kwargs):
        if not self.sos_id:
            import uuid
            self.sos_id = f"SOS{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    @property
    def time_elapsed(self):
        delta = timezone.now() - self.created_at
        minutes = int(delta.total_seconds() / 60)
        if minutes < 60:
            return f"{minutes} mins ago"
        hours = minutes // 60
        return f"{hours} hrs ago"

    @property
    def is_active(self):
        return self.status == 'active'

    class Meta:
        verbose_name = 'SOS Request'
        verbose_name_plural = 'SOS Requests'
        ordering = ['-created_at']


class DonorMatch(models.Model):
    sos_request    = models.ForeignKey(
        SOSRequest,
        on_delete=models.CASCADE,
        related_name='donor_matches'
    )
    donor          = models.ForeignKey(
        'donor.DonorProfile',
        on_delete=models.CASCADE,
        related_name='emergency_matches'
    )
    match_score    = models.IntegerField(default=0)
    distance_km    = models.FloatField(null=True, blank=True)
    is_accepted    = models.BooleanField(default=False)
    notified_at    = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Match: {self.donor} → SOS-{self.sos_request.sos_id}"

    class Meta:
        verbose_name = 'Donor Match'
        verbose_name_plural = 'Donor Matches'
        ordering = ['-match_score']