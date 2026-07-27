from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from datetime import timedelta
import json
import logging
from django.db.models import Count

from core.models import DistrictAnalytics
from donor.models import DonationRecord, DonorProfile
from emergency.models import SOSRequest

logger = logging.getLogger(__name__)


def admin_required(view_func):
    """Reuse the same pattern as bl_admin — staff or role=='admin' only."""
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:login')
        if not (request.user.is_staff or getattr(request.user, 'role', '') == 'admin'):
            messages.info(
                request,
                'The full analytics dashboard is for admins. Here are public BloodLink stats instead.'
            )
            return redirect('analytics:community')
        return view_func(request, *args, **kwargs)
    wrapper.__name__ = view_func.__name__
    return wrapper


@admin_required
def analytics_dashboard(request):
    today        = timezone.now().date()

    # ---- PLATFORM STATS ----
    total_donors    = DonorProfile.objects.count()
    total_donations = DonationRecord.objects.count()
    total_sos       = SOSRequest.objects.count()
    active_sos      = SOSRequest.objects.filter(status='active').count()

    # ---- DONATION TREND (last 7 days) ----
    donation_trend = []
    trend_labels   = []
    for i in range(6, -1, -1):
        day   = today - timedelta(days=i)
        count = DonationRecord.objects.filter(donation_date=day).count()
        donation_trend.append(count)
        trend_labels.append(day.strftime('%d %b'))

    # ---- BLOOD GROUP DISTRIBUTION ----
    blood_distribution = {}
    for bg in ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']:
        blood_distribution[bg] = DonationRecord.objects.filter(blood_group=bg).count()

    # ---- DISTRICT STATS ----
    district_stats = DistrictAnalytics.objects.filter(
        date=today
    ).order_by('-donations')[:7]

    # FIX — 'core.BloodStock' is a separate table nothing in the app ever
    # writes to. Real stock lives in bloodbank.BloodUnit (added via the
    # "Add Blood Units" page). Aggregate live counts from there instead.
    from bloodbank.models import BloodUnit
    from django.db.models import Count as _Count
    blood_stocks = []
    for bg in ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']:
        units_available = BloodUnit.objects.filter(blood_group=bg, status='available').count()
        blood_stocks.append({'blood_group': bg, 'units_available': units_available})

    # ---- SOS TREND (last 7 days) ----
    sos_trend = []
    for i in range(6, -1, -1):
        day   = today - timedelta(days=i)
        count = SOSRequest.objects.filter(created_at__date=day).count()
        sos_trend.append(count)

    context = {
        'total_donors'      : total_donors,
        'total_donations'   : total_donations,
        'total_sos'         : total_sos,
        'active_sos'        : active_sos,
        'trend_labels'      : json.dumps(trend_labels),
        'donation_trend'    : json.dumps(donation_trend),
        'sos_trend'         : json.dumps(sos_trend),
        'blood_distribution': json.dumps(blood_distribution),
        'district_stats'    : district_stats,
        'blood_stocks'      : blood_stocks,
        'today'             : today,
    }
    return render(request, 'analytics/dashboard.html', context)


def predictions(request):
    """
    Real (if simple) forecast, built from actual data:
      - current stock per blood group      (core.BloodStock)
      - average daily demand per group     (avg units_required on SOSRequest, last 28 days)
      - days_of_stock_left = current_stock / avg_daily_demand
      - demand_level: high if <3 days of stock left, medium if <7, else low
    The 7-day chart is a flat baseline forecast (repeats the 28-day daily
    average forward) — simple, but genuinely derived from data instead of
    hardcoded numbers.
    """
    from django.db.models import Sum
    from bloodbank.models import BloodUnit

    blood_groups = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']
    today        = timezone.now().date()
    window_start = today - timedelta(days=28)

    group_data   = []
    most_urgent  = None   # (blood_group, days_left) with the lowest days_left

    for bg in blood_groups:
        # FIX — real stock lives in bloodbank.BloodUnit, not core.BloodStock
        # (which nothing in the app ever writes to).
        current_stock = BloodUnit.objects.filter(blood_group=bg, status='available').count()

        demand_28d = SOSRequest.objects.filter(
            blood_group=bg, created_at__date__gte=window_start
        ).aggregate(total=Sum('units_required'))['total'] or 0
        avg_daily_demand = demand_28d / 28

        if avg_daily_demand > 0:
            days_left = round(current_stock / avg_daily_demand, 1)
        else:
            days_left = None  # no recent demand — can't estimate depletion

        if days_left is None:
            level = 'low'
        elif days_left < 3:
            level = 'high'
        elif days_left < 7:
            level = 'medium'
        else:
            level = 'low'

        group_data.append({
            'blood_group'  : bg,
            'current_stock': current_stock,
            'avg_daily_demand': round(avg_daily_demand, 1),
            'days_left'    : days_left,
            'level'        : level,
        })

        if days_left is not None and (most_urgent is None or days_left < most_urgent['days_left']):
            most_urgent = group_data[-1]

    # ---- 7-day forecast chart: flat baseline = total daily demand across all groups ----
    total_demand_28d = SOSRequest.objects.filter(
        created_at__date__gte=window_start
    ).aggregate(total=Sum('units_required'))['total'] or 0
    avg_total_daily = round(total_demand_28d / 28, 1)
    forecast_labels = [(today + timedelta(days=i)).strftime('%a') for i in range(1, 8)]
    forecast_values = [avg_total_daily] * 7

    context = {
        'blood_groups'   : blood_groups,
        'group_data'     : group_data,
        'most_urgent'    : most_urgent,
        'forecast_labels': json.dumps(forecast_labels),
        'forecast_values': json.dumps(forecast_values),
    }
    return render(request, 'analytics/predictions.html', context)


def community(request):
    today = timezone.now().date()
    total_donors    = DonorProfile.objects.count()
    total_donations = DonationRecord.objects.count()

    donation_trend = []
    trend_labels   = []
    for i in range(6, -1, -1):
        day   = today - timedelta(days=i)
        count = DonationRecord.objects.filter(donation_date=day).count()
        donation_trend.append(count)
        trend_labels.append(day.strftime('%d %b'))

    blood_distribution = {}
    for bg in ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']:
        blood_distribution[bg] = DonationRecord.objects.filter(blood_group=bg).count()

    context = {
        'total_donors'      : total_donors,
        'total_donations'   : total_donations,
        'trend_labels'      : json.dumps(trend_labels),
        'donation_trend'    : json.dumps(donation_trend),
        'blood_distribution': json.dumps(blood_distribution),
    }
    return render(request, 'analytics/community.html', context)




def leaderboard(request):
    top_donors = DonorProfile.objects.annotate(
        actual_donations=Count('donations')
    ).order_by('-actual_donations')[:20]
    
    context = {
        'top_donors': top_donors,
    }
    return render(request, 'analytics/leaderboard.html', context)
