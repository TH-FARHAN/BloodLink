from django.urls import path
from . import views

app_name = 'analytics'

urlpatterns = [
    path('dashboard/',   views.analytics_dashboard, name='dashboard'),
    # map/ removed — homepage already has the district blood status map
    path('predictions/', views.predictions,          name='predictions'),
    path('community/',   views.community,            name='community'),
    path('leaderboard/', views.leaderboard,          name='leaderboard'),
]