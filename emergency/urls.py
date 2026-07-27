from django.urls import path
from . import views

app_name = 'emergency'

urlpatterns = [
    path('sos/',                      views.sos_request,    name='sos'),
    path('active/',                   views.active_requests, name='active'),
    # FIX #2 — sos_id is a CharField (e.g. "SOS12345"), must be <str:sos_id>
    path('detail/<str:sos_id>/',      views.sos_detail,     name='detail'),
    path('cancel/<str:sos_id>/',  views.cancel_sos,   name='cancel'),
    path('resolve/<str:sos_id>/', views.resolve_sos,  name='resolve_sos'),
    path('accept/<str:sos_id>/',  views.accept_sos,   name='accept'),
]
