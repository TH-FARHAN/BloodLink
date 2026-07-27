from django.contrib.auth.models import AbstractUser
from django.db import models
import random
from django.utils import timezone
from datetime import timedelta
from core.constants import KERALA_DISTRICTS, BLOOD_GROUPS

USER_ROLES = [
    ('donor', 'Donor'),
    ('hospital', 'Hospital'),
    ('blood_bank', 'Blood Bank'),
    ('admin', 'Administrator'),
]


class User(AbstractUser):
    role = models.CharField(max_length=20, choices=USER_ROLES, default='donor')
    phone = models.CharField(max_length=15, blank=True)
    district = models.CharField(max_length=30, choices=KERALA_DISTRICTS, blank=True)
    blood_group = models.CharField(max_length=5, choices=BLOOD_GROUPS, blank=True)
    profile_picture = models.ImageField(upload_to='profiles/', blank=True, null=True)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"

    @property
    def is_donor(self):
        return self.role == 'donor'

    @property
    def is_hospital(self):
        return self.role == 'hospital'

    @property
    def is_blood_bank(self):
        return self.role == 'blood_bank'

    @property
    def is_admin_user(self):
        return self.role == 'admin'
    
class PasswordResetOTP(models.Model):
    """Stores a one-time 6-digit OTP for password reset."""

    user       = models.ForeignKey(User, on_delete=models.CASCADE,
                                   related_name='reset_otps')
    otp        = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    is_used    = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Password Reset OTP'

    def is_valid(self):
        """OTP valid for 10 minutes and not used."""
        expiry = self.created_at + timedelta(minutes=10)
        return not self.is_used and timezone.now() < expiry

    @staticmethod
    def generate_otp():
        return str(random.randint(100000, 999999))

    def __str__(self):
        return f"{self.user.username} — {self.otp} ({'used' if self.is_used else 'active'})"
