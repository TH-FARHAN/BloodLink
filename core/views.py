from django.shortcuts import render,redirect
import requests, logging
from django.conf import settings
from django.utils import timezone
from .models import DistrictBloodStatus, BloodStock, BloodCamp, Statistic
from .models import ContactMessage
from django.contrib import messages
from django.core.mail import send_mail

BLOOD_GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']

KERALA_DISTRICTS = [
    'thiruvananthapuram', 'kollam', 'pathanamthitta', 'alappuzha',
    'kottayam', 'idukki', 'ernakulam', 'thrissur', 'palakkad',
    'malappuram', 'kozhikode', 'wayanad', 'kannur', 'kasaragod'
]

# Default district data — used when DB has no records
DEFAULT_DISTRICT_DATA = {
    'thiruvananthapuram': {'status': 'good',     'units': 320},
    'kollam':             {'status': 'good',     'units': 280},
    'pathanamthitta':     {'status': 'medium',   'units': 180},
    'alappuzha':          {'status': 'good',     'units': 240},
    'kottayam':           {'status': 'good',     'units': 260},
    'idukki':             {'status': 'critical', 'units': 45},
    'ernakulam':          {'status': 'good',     'units': 680},
    'thrissur':           {'status': 'medium',   'units': 210},
    'palakkad':           {'status': 'medium',   'units': 175},
    'malappuram':         {'status': 'good',     'units': 310},
    'kozhikode':          {'status': 'good',     'units': 420},
    'wayanad':            {'status': 'critical', 'units': 38},
    'kannur':             {'status': 'good',     'units': 350},
    'kasaragod':          {'status': 'medium',   'units': 160},
}


def home_view(request):

    # ── Platform Stats ──
    # `Statistic` used to be a manually-maintained singleton row that never
    # auto-updated. All four numbers are now computed live from real data
    # every time the home page loads.
    from bloodbank.models import BloodUnit
    from donor.models import DonorProfile, BloodJourney
    from emergency.models import SOSRequest

    stats, _ = Statistic.objects.get_or_create(pk=1)
    stats.units_available    = BloodUnit.objects.filter(status='available').count()
    stats.total_donors       = DonorProfile.objects.count()
    stats.requests_fulfilled = SOSRequest.objects.filter(status='fulfilled').count()
    stats.lives_impacted     = BloodJourney.objects.filter(current_status='life_impacted').count()

    # ── District Blood Status for Map ──
    district_statuses = DistrictBloodStatus.objects.all()

    # Start with defaults
    district_map = dict(DEFAULT_DISTRICT_DATA)

    # Override with real DB data if exists
    for ds in district_statuses:
        district_map[ds.district] = {
            'status': ds.status,
            'units' : ds.total_units,
        }

    # ── Blood Stock Summary ──
    blood_stocks = BloodStock.objects.all().order_by('blood_group')

    # If no blood stocks in DB — use defaults
    if not blood_stocks.exists():
        blood_stocks = None

    # ── Upcoming Blood Camps ──
    upcoming_camps = BloodCamp.objects.filter(
        date__gte=timezone.now().date(),
        is_active=True
    ).order_by('date')[:3]

    # ── Map summary counts ──
    good_count     = sum(1 for d in district_map.values() if d['status'] == 'good')
    medium_count   = sum(1 for d in district_map.values() if d['status'] == 'medium')
    critical_count = sum(1 for d in district_map.values() if d['status'] == 'critical')

    context = {
        # Stats
        'stats'          : stats,

        # Map
        'district_map'   : district_map,
        'good_count'     : good_count,
        'medium_count'   : medium_count,
        'critical_count' : critical_count,

        # Blood
        'blood_stocks'   : blood_stocks,
        'blood_groups'   : BLOOD_GROUPS,

        # Districts
        'kerala_districts': KERALA_DISTRICTS,

        # Camps
        'upcoming_camps' : upcoming_camps,

        # Time
        'today'          : timezone.now().date(),
        'site_url'       : request.build_absolute_uri('/'),
    }

    return render(request, 'home.html', context)

def about_view(request):
    from donor.models import DonorProfile
    from hospital.models import HospitalProfile
    total_donors    = DonorProfile.objects.count()
    total_hospitals = HospitalProfile.objects.count()
    context = {
        'total_donors'   : total_donors,
        'total_hospitals': total_hospitals,
        'tech_stack'     : [
            'Django', 'Python', 'Bootstrap 5',
            'JavaScript', 'PostgreSQL',
            'Leaflet.js', 'Chart.js'
        ],
    }
    return render(request, 'core/about.html', context)


logger = logging.getLogger('bloodlink.core')

def contact_view(request):
    if request.method == 'POST':
        token    = request.POST.get('g-recaptcha-response', '')
        response = requests.post('https://www.google.com/recaptcha/api/siteverify', data={
            'secret'  : settings.RECAPTCHA_PRIVATE_KEY,
            'response': token,
        })
        if not response.json().get('success'):
            messages.error(request, 'Captcha verification failed. Please try again.')
            return redirect('core:contact')

        contact_msg = ContactMessage.objects.create(
            name     = request.POST.get('name', ''),
            email    = request.POST.get('email', ''),
            phone    = request.POST.get('phone', ''),
            subject  = request.POST.get('subject', ''),
            district = request.POST.get('district', ''),
            message  = request.POST.get('message', ''),
        )

        # Best-effort admin notification — save already succeeded above,
        # so a mail failure here must never lose the submission or break the request.
        try:
            send_mail(
                subject=f'[BloodLink Contact] {contact_msg.subject} — {contact_msg.name}',
                message=(
                    f"From: {contact_msg.name} <{contact_msg.email}>\n"
                    f"Phone: {contact_msg.phone or 'N/A'}\n"
                    f"District: {contact_msg.district or 'N/A'}\n\n"
                    f"{contact_msg.message}"
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[settings.EMAIL_HOST_USER],
                fail_silently=False,
            )
        except Exception as e:
            logger.error(f'Contact notification email failed for message {contact_msg.id}: {e}')

        messages.success(request, 'Message sent! We will get back to you soon.')
        return redirect('core:contact')
    return render(request, 'core/contact.html')

def facilities_view(request):
    from hospital.models import HospitalProfile
    from bloodbank.models import BloodBankProfile, BloodUnit
    from django.db.models import Count

    district_filter = request.GET.get('district', '')

    db_hospitals = HospitalProfile.objects.all()
    if district_filter:
        db_hospitals = db_hospitals.filter(district=district_filter)
    db_hospitals = db_hospitals.order_by('hospital_name')

    bloodbanks = BloodBankProfile.objects.filter(status='active')
    if district_filter:
        bloodbanks = bloodbanks.filter(district=district_filter)
    bloodbanks = bloodbanks.order_by('bank_name')

    # ── Attach a live stock summary to each blood bank ──
    # One query for all available units, grouped by bank + blood group,
    # instead of a separate query per bank (which would be slow with many banks).
    stock_rows = (
        BloodUnit.objects
        .filter(status='available', blood_bank__in=bloodbanks)
        .values('blood_bank_id', 'blood_group')
        .annotate(count=Count('id'))
    )
    stock_by_bank = {}
    for row in stock_rows:
        stock_by_bank.setdefault(row['blood_bank_id'], []).append(
            {'blood_group': row['blood_group'], 'count': row['count']}
        )
    for bb in bloodbanks:
        bb.live_stock = sorted(
            stock_by_bank.get(bb.id, []),
            key=lambda x: -x['count']
        )
        bb.total_units = sum(s['count'] for s in bb.live_stock)

    kerala_districts = [
        'thiruvananthapuram', 'kollam', 'pathanamthitta', 'alappuzha',
        'kottayam', 'idukki', 'ernakulam', 'thrissur', 'palakkad',
        'malappuram', 'kozhikode', 'wayanad', 'kannur', 'kasaragod'
    ]

    context = {
        'db_hospitals': db_hospitals,
        'bloodbanks': bloodbanks,
        'district_filter': district_filter,
        'kerala_districts': kerala_districts,
    }
    return render(request, 'core/facilities.html', context)


# ── FACILITY DATA — served from OUR OWN DATABASE ─────────────────────────
# Data here is fetched in the BACKGROUND by `python manage.py
# fetch_live_facilities` (run manually or on a schedule), not live on every
# page view. A live per-request fetch to the free Overpass service proved
# too unreliable — frequent timeouts/overload. Reading from our own table
# is instant and never depends on that external service being up right now.
from django.http import JsonResponse
from core.models import ExternalFacility


def facilities_live_data(request):
    """
    Returns stored (background-fetched) hospital/blood bank data for ONE
    selected district as JSON. Instant — this is a plain database read,
    not a live external API call.
    """
    district = request.GET.get('district', '').strip().lower()
    if not district:
        return JsonResponse({'hospitals': [], 'bloodbanks': [], 'got_live': False, 'error': 'no_district'})

    qs = ExternalFacility.objects.filter(district=district)
    hospitals  = list(qs.filter(category='hospital').values(
        'name', 'address', 'phone', 'email', 'website', 'emergency', 'latitude', 'longitude'
    ))
    bloodbanks = list(qs.filter(category='bloodbank').values(
        'name', 'address', 'phone', 'email', 'website', 'emergency', 'latitude', 'longitude'
    ))

    last_fetched = None
    latest = qs.order_by('-fetched_at').first()
    if latest:
        last_fetched = latest.fetched_at.isoformat()

    return JsonResponse({
        'hospitals'    : hospitals,
        'bloodbanks'   : bloodbanks,
        'got_live'     : bool(hospitals or bloodbanks),
        'last_fetched' : last_fetched,
    })
