from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('core.urls')),
    path('accounts/', include('accounts.urls')),
    path('donor/', include('donor.urls')),
    path('hospital/', include('hospital.urls')),
    path('bloodbank/', include('bloodbank.urls')),
    path('emergency/', include('emergency.urls')),
    path('analytics/', include('analytics.urls')),
    path('bl-admin/', include('bl_admin.urls')),
    path('notifications/', include('notifications.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
