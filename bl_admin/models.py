from django.db import models
from django.conf import settings

class SystemLog(models.Model):
    ACTION_TYPES = [
        ('user_approved', 'User Approved'),
        ('user_rejected', 'User Rejected'),
        ('hospital_verified', 'Hospital Verified'),
        ('sos_resolved', 'SOS Resolved'),
        ('system', 'System'),
    ]
    action = models.CharField(max_length=30, choices=ACTION_TYPES)
    performed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True
    )
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.action} — {self.created_at}"

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'System Log'


class SystemSettings(models.Model):
    """
    BUG-23 FIX — Singleton settings row.
    The settings page previously showed a form with no `name` attributes
    and a view that never read request.POST. This model gives it something
    real to save to.

    NOTE: SMTP password is intentionally NOT stored here — secrets belong
    in environment variables / settings.py, never in the DB in plaintext.
    The Email Password field on the form is for reference/testing only and
    is not persisted.
    """
    platform_name     = models.CharField(max_length=100, default='BloodLink Kerala')
    emergency_hotline = models.CharField(max_length=20, blank=True)
    platform_tagline  = models.CharField(max_length=200, blank=True)

    smtp_host  = models.CharField(max_length=100, blank=True)
    smtp_port  = models.IntegerField(null=True, blank=True)
    from_email = models.EmailField(blank=True)

    notify_sos_email          = models.BooleanField(default=True)
    notify_critical_sms       = models.BooleanField(default=True)
    notify_donor_eligibility  = models.BooleanField(default=False)
    notify_hospital_verification = models.BooleanField(default=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'System Settings'
        verbose_name_plural = 'System Settings'

    def __str__(self):
        return f"System Settings (updated {self.updated_at:%Y-%m-%d %H:%M})"

    @classmethod
    def load(cls):
        """Always returns the single settings row, creating it if missing."""
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj