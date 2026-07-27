# donor/signals.py
#
# Auto-creates a BloodJourney the moment a DonationRecord is saved as
# 'completed' — so every completed donation is tracked from the start,
# instead of relying on someone remembering to create one manually.
# It does NOT auto-advance past 'collected' — issued/used/life_impacted
# stages still require a real person (hospital/admin) to confirm them,
# via the admin actions in donor_admin_additions.py.

from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
from .models import DonationRecord, BloodJourney


@receiver(post_save, sender=DonationRecord)
def create_blood_journey(sender, instance, created, **kwargs):
    if instance.status != 'completed':
        return
    BloodJourney.objects.get_or_create(
        donation=instance,
        defaults={
            'current_status': 'collected',
            'collected_at': timezone.now(),
        }
    )
