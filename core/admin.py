from django.contrib import admin
from .models import DistrictBloodStatus, BloodStock, BloodCamp, Statistic, DailyAnalytics, DistrictAnalytics
from .models import ContactMessage


@admin.register(DistrictBloodStatus)
class DistrictBloodStatusAdmin(admin.ModelAdmin):
    list_display = ['district', 'status', 'total_units', 'updated_at']
    list_filter = ['status']
    list_editable = ['status', 'total_units']


@admin.register(BloodStock)
class BloodStockAdmin(admin.ModelAdmin):
    list_display = ['blood_group', 'units_available', 'district', 'updated_at']
    list_filter = ['blood_group', 'district']
    list_editable = ['units_available']


@admin.register(BloodCamp)
class BloodCampAdmin(admin.ModelAdmin):
    list_display = ['name', 'location', 'district', 'date', 'time_start', 'is_active']
    list_filter = ['district', 'is_active']
    list_editable = ['is_active']


@admin.register(Statistic)
class StatisticAdmin(admin.ModelAdmin):
    list_display = ['total_donors', 'units_available', 'requests_fulfilled', 'lives_impacted', 'updated_at']


admin.site.register(ContactMessage)
admin.site.register(DailyAnalytics)
admin.site.register(DistrictAnalytics)