"""
notifications/context_processors.py

Add to settings.py TEMPLATES[0]['OPTIONS']['context_processors']:
    'notifications.context_processors.notification_context',
"""
from .models import Notification


def notification_context(request):
    if not request.user.is_authenticated:
        return {}

    unread_count = Notification.objects.filter(
        recipient=request.user, is_read=False
    ).count()

    emergency_notifs = Notification.objects.filter(
        recipient=request.user,
        priority='emergency',
        is_read=False,
    ).count()

    # Active emergency SOS count (for banner)
    active_emergency_count = 0
    try:
        from emergency.models import SOSRequest
        active_emergency_count = SOSRequest.objects.filter(status='active').count()
    except Exception:
        pass

    return {
        'unread_notification_count': unread_count,
        'emergency_notification_count': emergency_notifs,
        'active_emergency_count': active_emergency_count,
    }
