from django.contrib import admin
from django.utils import timezone
from .models import DonorProfile, DonationRecord, Appointment, BloodJourney


@admin.register(DonorProfile)
class DonorProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'donor_id', 'availability_status', 'total_donations', 'reliability_score', 'is_eligible']
    list_filter = ['availability_status', 'is_eligible']
    search_fields = ['user__username', 'user__email', 'donor_id']
    list_editable = ['availability_status', 'is_eligible']


@admin.register(DonationRecord)
class DonationRecordAdmin(admin.ModelAdmin):
    list_display = ['donor', 'blood_group', 'units', 'donation_date', 'hospital_name', 'status']
    list_filter = ['blood_group', 'status', 'district']
    search_fields = ['donor__user__username', 'hospital_name']
    ordering = ['-donation_date']


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ['donor', 'hospital_name', 'district', 'appointment_date', 'appointment_time', 'status']
    list_filter = ['status', 'district']
    list_editable = ['status']


# ── Actions to manually advance a BloodJourney's stage from the admin ──
# 'life_impacted' in particular is deliberately manual, not automatic —
# it's a claim about a real-world outcome, so a person should confirm it.

@admin.action(description="Mark selected as Stored")
def mark_stored(modeladmin, request, queryset):
    queryset.update(current_status='stored', stored_at=timezone.now())


@admin.action(description="Mark selected as Issued")
def mark_issued(modeladmin, request, queryset):
    queryset.update(current_status='issued', issued_at=timezone.now())


@admin.action(description="Mark selected as Used")
def mark_used(modeladmin, request, queryset):
    queryset.update(current_status='used', used_at=timezone.now())


@admin.action(description="Mark selected as Life Impacted")
def mark_life_impacted(modeladmin, request, queryset):
    queryset.update(current_status='life_impacted', life_impacted_at=timezone.now())


@admin.register(BloodJourney)
class BloodJourneyAdmin(admin.ModelAdmin):
    list_display = ['donation', 'current_status', 'recipient_hospital']
    list_filter = ['current_status']
    actions = [mark_stored, mark_issued, mark_used, mark_life_impacted]