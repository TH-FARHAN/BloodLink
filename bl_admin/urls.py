from django.urls import path
from . import views

app_name = 'bl_admin'

urlpatterns = [
    path('dashboard/', views.admin_dashboard, name='dashboard'),
    path('users/', views.all_users, name='users'),
    path('hospitals/', views.all_hospitals, name='hospitals'),
    path('user/<int:user_id>/', views.user_detail, name='user_detail'),
    path('user/<int:user_id>/approve/', views.approve_user, name='approve_user'),
    path('user/<int:user_id>/reject/', views.reject_user, name='reject_user'),
    path('settings/', views.system_settings, name='settings'),
    path('messages/', views.contact_messages, name='contact_messages'),
    path('messages/<int:message_id>/status/', views.update_message_status, name='update_message_status'),
]