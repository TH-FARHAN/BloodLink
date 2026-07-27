from django.urls import path
from . import views

app_name = 'donor'

urlpatterns = [
    # Core pages
    path('dashboard/',          views.dashboard,          name='dashboard'),
    path('passport/',           views.passport,           name='passport'),
    path('passport/qr/',        views.passport_qr,        name='passport_qr'),
    path('history/',            views.donation_history,   name='history'),
    path('appointment/',        views.appointment_view,   name='appointment'),
    path('availability/',       views.availability,       name='availability'),
    path('journey/',            views.blood_journey,      name='journey'),

    # BUG-04 FIX — these 4 were missing
    path('requests/',                          views.incoming_requests,  name='incoming_requests'),
    path('requests/<int:req_id>/respond/',     views.respond_request,    name='respond_request'),
    path('notifications/',                     views.notifications_page, name='notifications'),
    path('notifications/mark-all-read/',       views.mark_all_read,      name='mark_all_read'),

    # Donation complete confirmation page
    path('donation/complete/',                 views.complete_donation,         name='complete_donation'),
    path('donation/complete/<int:donation_id>/', views.complete_donation,       name='complete_donation_detail'),
]
