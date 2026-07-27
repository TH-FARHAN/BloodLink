from django.urls import path
from . import views

app_name = 'notifications'

urlpatterns = [
    # Bell / AJAX
    path('api/unread-count/',           views.api_unread_count,         name='api_unread_count'),
    path('api/recent/',                 views.api_recent_notifications,  name='api_recent'),
    path('api/mark-read/<int:pk>/',     views.api_mark_read,             name='api_mark_read'),
    path('api/mark-all-read/',          views.api_mark_all_read,         name='api_mark_all_read'),

    # Full list page
    path('',                            views.notification_list,          name='list'),

    # Donor → Hospital/BloodBank
    path('donate/',                     views.donate_intent,              name='donate_intent'),
    path('donate/create/',              views.create_donation_request,    name='create_donation_request'),

    # Hospital/BloodBank → manage incoming
    path('donation-requests/',          views.incoming_donation_requests, name='incoming_donation_requests'),
    path('donation-requests/<int:pk>/respond/', views.respond_donation_request, name='respond_donation_request'),
    
    # Blood Bank → Hospital transfers
    path('transfers/',                       views.incoming_transfers, name='incoming_transfers'),
    path('transfers/<int:pk>/respond/',      views.respond_transfer,   name='respond_transfer'),

    # Donor responding to blood request
    path('blood-requests/<int:pk>/respond/', views.blood_request_respond, name='blood_request_respond'),
    path('blood-requests/incoming/',    views.donor_incoming_requests,    name='donor_incoming_requests'),
    path('update-location/', views.update_donor_location, name='update_donor_location'),
    
]
