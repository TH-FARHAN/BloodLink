from django.urls import path
from . import views

app_name = 'bloodbank'

urlpatterns = [
    path('register/',                      views.bloodbank_register,  name='register'),
    path('dashboard/',                     views.bloodbank_dashboard, name='dashboard'),
    path('inventory/',                     views.inventory,           name='inventory'),
    path('units/add/',                     views.add_units,           name='add_units'),
    path('expiry/',                        views.expiry_monitoring,   name='expiry'),
    path('transfer/',                      views.blood_transfer,      name='transfer'),
    # FIX #13 — fulfill_request URL wired up
    path('request/<int:pk>/fulfill/',      views.fulfill_request,     name='fulfill_request'),
    path('units/<str:unit_id>/update/',    views.update_unit_status,  name='update_unit'),
    path('inventory/unit/<str:unit_id>/status/', views.update_unit_status, name='update_unit_status'),
]
