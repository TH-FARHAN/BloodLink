CRITICAL_THRESHOLD = 3  # notify when units of a blood group drop to this


def check_inventory_levels(bank):
    """
    After any inventory change, call this to fire low-stock notifications.
    Import in bloodbank views where units are updated.
    """
    from .models import BloodUnit
    from notifications import services as notif

    BLOOD_GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']

    for bg in BLOOD_GROUPS:
        count = BloodUnit.objects.filter(
            blood_bank=bank,
            blood_group=bg,
            status='available'
        ).count()
        if count <= CRITICAL_THRESHOLD:
            notif.notify_inventory_low(bank, bg, count)
            
def auto_expire_units(bank):
    """
    Flip any available/reserved unit past its expiry_date to 'expired'.
    Called at the top of dashboard/inventory views since there's no
    Celery/cron worker yet (see CODE_EXPLANATION.md tech-debt notes).
    """
    from django.utils import timezone
    from .models import BloodUnit

    BloodUnit.objects.filter(
        blood_bank=bank,
        status__in=['available', 'reserved'],
        expiry_date__lt=timezone.now().date(),
    ).update(status='expired')
