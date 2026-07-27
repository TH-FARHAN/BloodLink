from .models import SystemSettings


def site_settings(request):
    """
    Makes the saved SystemSettings row available in every template as
    {{ site_settings.platform_name }}, {{ site_settings.platform_tagline }},
    {{ site_settings.emergency_hotline }}, etc. — without every view having
    to fetch and pass it manually.
    """
    return {'site_settings': SystemSettings.load()}
