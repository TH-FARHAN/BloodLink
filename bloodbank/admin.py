from django.contrib import admin
from .models import BloodBankProfile, BloodUnit, BloodTransfer


@admin.register(BloodBankProfile)
class BloodBankProfileAdmin(admin.ModelAdmin):
    list_display    = [
        'bank_name', 'bloodbank_id', 'district',
        'status', 'total_units', 'created_at'
    ]
    list_filter     = ['status', 'district']
    search_fields   = ['bank_name', 'bloodbank_id', 'license_number', 'email']
    readonly_fields = ['bloodbank_id', 'created_at', 'updated_at']
    ordering        = ['-created_at']

    fieldsets = (
        ('Basic Info', {
            'fields': ('user', 'bloodbank_id', 'bank_name', 'license_number')
        }),
        ('Location', {
            'fields': ('district', 'address', 'latitude', 'longitude')
        }),
        ('Contact', {
            'fields': ('phone', 'email')
        }),
        ('Status & Stats', {
            'fields': ('status', 'total_units')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(BloodUnit)
class BloodUnitAdmin(admin.ModelAdmin):
    list_display    = [
        'unit_id', 'blood_bank', 'blood_group',
        'status', 'collected_date', 'expiry_date'
    ]
    list_filter     = ['status', 'blood_group']
    search_fields   = ['unit_id', 'donor_name', 'donor_id']
    readonly_fields = ['unit_id', 'created_at']
    ordering        = ['expiry_date']

    fieldsets = (
        ('Unit Info', {
            'fields': ('blood_bank', 'unit_id', 'blood_group', 'status')
        }),
        ('Donor Info', {
            'fields': ('donor_name', 'donor_id')
        }),
        ('Dates', {
            'fields': ('collected_date', 'expiry_date')
        }),
        ('Notes', {
            'fields': ('notes',),
            'classes': ('collapse',)
        }),
    )


@admin.register(BloodTransfer)
class BloodTransferAdmin(admin.ModelAdmin):
    list_display    = [
        'transfer_id', 'from_bank', 'to_hospital_name',
        'blood_group', 'units', 'status', 'created_at'
    ]
    list_filter     = ['status', 'blood_group']
    search_fields   = ['transfer_id', 'to_hospital_name']
    readonly_fields = ['transfer_id', 'created_at', 'updated_at']
    ordering        = ['-created_at']