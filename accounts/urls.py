from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('login/',            views.login_view,           name='login'),
    path('register/',         views.register_view,        name='register'),
    path('logout/',           views.logout_view,          name='logout'),
    path('forgot-password/',  views.forgot_password_view, name='forgot_password'),
    path('verify-otp/',       views.verify_otp_view,      name='verify_otp'),
    path('reset-password/',   views.reset_password_view,  name='reset_password'),
    path('reset-done/',       views.reset_done_view,      name='reset_done'),

    # ── Profile ──────────────────────────────────────────────────────────────
    path('profile/',           views.profile_view,         name='profile'),
    path('profile/update/',    views.update_profile_view,  name='update_profile'),
    path('profile/password/',  views.change_password_view, name='change_password'),
]
