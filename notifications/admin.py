from django.contrib import admin
from .models import Notification, DonationRequest, BloodRequestResponse

@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display  = ('recipient', 'notification_type', 'title', 'priority', 'is_read', 'created_at')
    list_filter   = ('notification_type', 'priority', 'is_read')
    search_fields = ('recipient__username', 'title', 'message')

@admin.register(DonationRequest)
class DonationRequestAdmin(admin.ModelAdmin):
    list_display  = ('donor', 'target_type', 'hospital', 'blood_bank', 'status', 'created_at')
    list_filter   = ('status', 'target_type')

@admin.register(BloodRequestResponse)
class BloodRequestResponseAdmin(admin.ModelAdmin):
    list_display  = ('donor', 'blood_request', 'response', 'created_at')
    list_filter   = ('response',)
