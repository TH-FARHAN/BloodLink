from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User


@admin.register(User)
class BloodLinkUserAdmin(UserAdmin):
    list_display = ['username', 'email', 'role', 'district', 'blood_group', 'is_verified', 'created_at']
    list_filter = ['role', 'district', 'blood_group', 'is_verified']
    search_fields = ['username', 'email', 'first_name', 'last_name']
    ordering = ['-created_at']

    fieldsets = UserAdmin.fieldsets + (
        ('BloodLink Info', {
            'fields': ('role', 'phone', 'district', 'blood_group', 'profile_picture', 'is_verified')
        }),
    )
