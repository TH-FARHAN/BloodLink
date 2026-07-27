from django.contrib import admin
from .models import SOSRequest, DonorMatch


@admin.register(SOSRequest)
class SOSRequestAdmin(admin.ModelAdmin):
    list_display    = [
        'sos_id', 'blood_group', 'hospital_name',
        'district', 'priority', 'status',
        'units_required', 'created_at'
    ]
    list_filter     = ['status', 'priority', 'blood_group', 'district']
    search_fields   = ['sos_id', 'hospital_name', 'patient_name', 'contact_number']
    readonly_fields = ['sos_id', 'created_at', 'updated_at']
    ordering        = ['-created_at']

    fieldsets = (
        ('SOS Info', {
            'fields': (
                'requested_by', 'sos_id',
                'blood_group', 'units_required',
                'priority', 'status'
            )
        }),
        ('Patient & Hospital', {
            'fields': (
                'patient_name', 'hospital_name',
                'district', 'contact_number'
            )
        }),
        ('Matching', {
            'fields': ('matched_donors', 'ai_match_score')
        }),
        ('Notes', {
            'fields': ('additional_notes',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(DonorMatch)
class DonorMatchAdmin(admin.ModelAdmin):
    list_display  = [
        'sos_request', 'donor', 'match_score',
        'distance_km', 'is_accepted', 'notified_at'
    ]
    list_filter   = ['is_accepted']
    search_fields = ['sos_request__sos_id', 'donor__donor_id']
    readonly_fields = ['notified_at']   