from django.contrib import admin
from .models import HospitalProfile, BloodRequest, RequestTracking


@admin.register(HospitalProfile)
class HospitalProfileAdmin(admin.ModelAdmin):
    list_display  = [
        'hospital_name', 'hospital_id', 'district',
        'status', 'total_requests', 'fulfilled_requests', 'created_at'
    ]
    list_filter   = ['status', 'district']
    search_fields = ['hospital_name', 'hospital_id', 'registration_number', 'email']
    readonly_fields = ['hospital_id', 'created_at', 'updated_at']
    ordering      = ['-created_at']

    fieldsets = (
        ('Basic Info', {
            'fields': ('user', 'hospital_id', 'hospital_name', 'registration_number')
        }),
        ('Location', {
            'fields': ('district', 'address', 'latitude', 'longitude')
        }),
        ('Contact', {
            'fields': ('phone', 'email')
        }),
        ('Status & Stats', {
            'fields': ('status', 'total_requests', 'fulfilled_requests')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(BloodRequest)
class BloodRequestAdmin(admin.ModelAdmin):
    list_display  = [
        'request_id', 'hospital', 'blood_group',
        'units_required', 'priority', 'status', 'created_at'
    ]
    list_filter   = ['status', 'priority', 'blood_group']
    search_fields = ['request_id', 'hospital__hospital_name', 'patient_name']
    readonly_fields = ['request_id', 'created_at', 'updated_at']
    ordering      = ['-created_at']

    fieldsets = (
        ('Request Info', {
            'fields': ('hospital', 'request_id', 'blood_group', 'units_required', 'units_fulfilled')
        }),
        ('Priority & Status', {
            'fields': ('priority', 'status')
        }),
        ('Patient Info', {
            'fields': ('patient_name', 'reason', 'notes', 'required_by')
        }),
        ('Matching', {
            'fields': ('matched_donor',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(RequestTracking)
class RequestTrackingAdmin(admin.ModelAdmin):
    list_display  = ['request', 'distance_km', 'eta_minutes', 'last_updated']
    search_fields = ['request__request_id']
    readonly_fields = ['last_updated']