from django.urls import path
from . import views

app_name = 'hospital'

urlpatterns = [
    # Registration
    path('register/',           views.hospital_register,    name='register'),

    # Dashboard
    path('dashboard/',          views.hospital_dashboard,   name='dashboard'),

    # Blood Requests
    path('request/create/',     views.create_request,       name='create_request'),
    path('request/manage/',     views.request_management,   name='request_management'),
    path('request/<str:request_id>/update/', views.update_request_status, name='update_request'),

    # Donor Tracking
    path('track/<str:request_id>/', views.track_donor,      name='track_donor'),
    path('track-status/<str:request_id>/', views.track_donor_status, name='track_donor_status'),
    path('request/<str:request_id>/tracking/', views.request_tracking_json, name='request_tracking_json'),
]