from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from .models import DonorProfile, DonationRecord, Appointment, BloodJourney
from datetime import date
import logging
import json as _json
from django.core.paginator import Paginator
from django.http import HttpResponse
import io
import qrcode

logger = logging.getLogger(__name__)

KERALA_DISTRICTS = [
    "thiruvananthapuram", "kollam", "pathanamthitta", "alappuzha", "kottayam",
    "idukki", "ernakulam", "thrissur", "palakkad", "malappuram",
    "kozhikode", "wayanad", "kannur", "kasaragod",
]


def get_or_create_donor_profile(user):
    profile, _ = DonorProfile.objects.get_or_create(user=user)
    return profile


# ── DASHBOARD ──────────────────────────────────────────────────────────────────
@login_required
def dashboard(request):
    profile, _ = DonorProfile.objects.get_or_create(user=request.user)

    recent_donations = DonationRecord.objects.filter(
        donor=profile
    ).order_by('-donation_date')[:5]

    upcoming_appointments = Appointment.objects.filter(
        donor=profile,
        appointment_date__gte=timezone.now().date(),
        status__in=['pending', 'confirmed']
    ).order_by('appointment_date')[:3]

    from notifications.models import Notification
    unread_count = Notification.objects.filter(
        recipient=request.user, is_read=False
    ).count()

    context = {
        'profile'              : profile,
        'recent_donations'     : recent_donations,
        'upcoming_appointments': upcoming_appointments,
        'can_donate'           : profile.can_donate,
        'unread_count'         : unread_count,
    }
    return render(request, 'donor/dashboard.html', context)


# ── PASSPORT ───────────────────────────────────────────────────────────────────
@login_required
def passport(request):
    profile = get_or_create_donor_profile(request.user)
    return render(request, 'donor/passport.html', {
        'profile': profile,
        'user'   : request.user,
    })


# ── PASSPORT QR CODE ────────────────────────────────────────────────────────────
@login_required
def passport_qr(request):
    """Generate a scannable QR code (PNG) encoding this donor's passport details."""
    profile = get_or_create_donor_profile(request.user)
    user = request.user

    qr_payload = (
        f"BloodLink Donor Passport\n"
        f"ID: {profile.donor_id}\n"
        f"Name: {user.get_full_name() or user.username}\n"
        f"Blood Group: {user.blood_group or '—'}\n"
        f"District: {user.district or '—'}\n"
        f"Status: {profile.get_availability_status_display()}"
    )

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(qr_payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="#0d1b2e", back_color="white")

    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)

    response = HttpResponse(buffer, content_type='image/png')
    response['Cache-Control'] = 'private, max-age=300'
    return response


# ── DONATION HISTORY ───────────────────────────────────────────────────────────
@login_required
def donation_history(request):
    profile   = get_or_create_donor_profile(request.user)
    donations = DonationRecord.objects.filter(donor=profile).order_by('-donation_date')
    return render(request, 'donor/history.html', {
        'profile'  : profile,
        'donations': donations,
    })


# ── APPOINTMENT ────────────────────────────────────────────────────────────────
@login_required
def appointment_view(request):
    profile, _ = DonorProfile.objects.get_or_create(user=request.user)
    can_donate = profile.can_donate
    form_data  = {}

    if request.method == 'POST':
        hospital_name     = request.POST.get('hospital_name', '').strip()
        district          = request.POST.get('district', '').strip()
        appointment_date  = request.POST.get('appointment_date', '').strip()
        appointment_time  = request.POST.get('appointment_time', '').strip()
        hospital_place_id = request.POST.get('hospital_place_id', '').strip()

        form_data = {
            'hospital_name'    : hospital_name,
            'district'         : district,
            'appointment_date' : appointment_date,
            'appointment_time' : appointment_time,
            'hospital_place_id': hospital_place_id,
        }

        errors = []
        if not hospital_name   : errors.append('Hospital name is required.')
        if not district        : errors.append('District is required.')
        if not appointment_date: errors.append('Date is required.')
        if not appointment_time: errors.append('Time is required.')
        if not can_donate      : errors.append('You are not eligible to donate yet.')

        if not errors:
            try:
                appt_date_obj = date.fromisoformat(appointment_date)
                if appt_date_obj < date.today():
                    errors.append('Appointment date cannot be in the past.')
            except ValueError:
                errors.append('Invalid date format.')

        if not errors:
            Appointment.objects.create(
                donor             = profile,
                hospital_name     = hospital_name,
                district          = district,
                appointment_date  = appointment_date,
                appointment_time  = appointment_time,
                hospital_place_id = hospital_place_id,
                status            = 'pending',
            )
            messages.success(request, '✅ Appointment booked successfully!')
            return redirect('donor:appointment')
        else:
            for err in errors:
                messages.error(request, err)

    upcoming = Appointment.objects.filter(
        donor=profile,
        appointment_date__gte=date.today(),
        status__in=['pending', 'confirmed'],
    ).order_by('appointment_date', 'appointment_time')

    from hospital.models import HospitalProfile
    from bloodbank.models import BloodBankProfile

    registered_places = []
    for h in HospitalProfile.objects.filter(status='active').values('id', 'hospital_name', 'district', 'address'):
        registered_places.append({
            'id': 'hospital_' + str(h['id']),
            'name': h['hospital_name'],
            'district': h['district'],
            'address': h['address'] or '',
            'type': 'hospital',
        })
    for b in BloodBankProfile.objects.filter(status='active').values('id', 'bank_name', 'district', 'address'):
        registered_places.append({
            'id': 'bloodbank_' + str(b['id']),
            'name': b['bank_name'],
            'district': b['district'],
            'address': b['address'] or '',
            'type': 'bloodbank',
        })

    return render(request, 'donor/appointment.html', {
        'profile'          : profile,
        'can_donate'       : can_donate,
        'kerala_districts' : KERALA_DISTRICTS,
        'today'            : date.today().isoformat(),
        'upcoming'         : upcoming,
        'form_data'        : form_data,
        'registered_places': _json.dumps(registered_places),
    })


# ── AVAILABILITY ───────────────────────────────────────────────────────────────
@login_required
def availability(request):
    profile = get_or_create_donor_profile(request.user)

    if request.method == 'POST':
        status = request.POST.get('status')
        if status in ['available', 'busy', 'unavailable']:
            profile.availability_status = status
            profile.save()
            messages.success(request, f'Status updated to {status.title()}!')
            return redirect('donor:availability')

    return render(request, 'donor/availability.html', {'profile': profile})


# ── BLOOD JOURNEY ──────────────────────────────────────────────────────────────
@login_required
def blood_journey(request):
    profile         = get_or_create_donor_profile(request.user)
    latest_donation = DonationRecord.objects.filter(
        donor=profile,
        status='completed'
    ).order_by('-donation_date').first()

    journey = None
    if latest_donation:
        journey, _ = BloodJourney.objects.get_or_create(
            donation=latest_donation,
            defaults={
                'collected_at'  : timezone.now(),
                'current_status': 'collected',
            }
        )

    return render(request, 'donor/journey.html', {
        'profile'        : profile,
        'journey'        : journey,
        'latest_donation': latest_donation,
    })


# ── COMPLETE DONATION (confirmation page) ──────────────────────────────────────
@login_required
def complete_donation(request, donation_id=None):
    profile  = get_or_create_donor_profile(request.user)
    donation = None

    if donation_id:
        donation = get_object_or_404(DonationRecord, pk=donation_id, donor=profile)
    else:
        donation = DonationRecord.objects.filter(
            donor=profile, status='completed'
        ).order_by('-donation_date').first()

    return render(request, 'donor/complete_donation.html', {
        'profile' : profile,
        'donation': donation,
    })


# ── INCOMING BLOOD REQUESTS (hospital → matching donors) ────────────────────
@login_required
def incoming_requests(request):
    try:
        donor = request.user.donor_profile
    except DonorProfile.DoesNotExist:
        donor = None

    from hospital.models import BloodRequest
    
    if donor:
        # Get donor's blood group from their donation records, or user profile
        donor_blood_group = getattr(request.user, 'blood_group', None)
        
        qs = BloodRequest.objects.filter(
            blood_group=donor_blood_group,
            status='pending',                    # ← was 'open', correct value is 'pending'
        ).exclude(
            donor_responses__donor=donor         # ← exclude already responded
        ).order_by('-created_at')
    else:
        qs = BloodRequest.objects.none()

    paginator = Paginator(qs, 10)
    page = request.GET.get('page', 1)
    requests_page = paginator.get_page(page)

    context = {
        'requests': requests_page,
        'pending_count': qs.count(),
        'can_donate': donor.can_donate if donor else False,
        'next_eligible_date': donor.next_eligible_date if donor else None,
        'availability': donor.availability_status if donor else 'unknown',
    }
    return render(request, 'donor/incoming_requests.html', context)

# ── RESPOND TO A BLOOD REQUEST ───────────────────────────────────────────────
@login_required
def respond_request(request, req_id):
    """
    Donor accepts / rejects / marks unavailable for a hospital's BloodRequest.
    """
    from hospital.models import BloodRequest
    from notifications.models import BloodRequestResponse
    from notifications import services as notif

    profile       = get_or_create_donor_profile(request.user)
    blood_request = get_object_or_404(BloodRequest, id=req_id)

    if request.method == 'POST':
        response_value = request.POST.get('response')
        note            = request.POST.get('note', '')

        if response_value not in ['accepted', 'rejected', 'not_available']:
            messages.error(request, 'Invalid response.')
            return redirect('donor:incoming_requests')

        response_obj, created = BloodRequestResponse.objects.update_or_create(
            blood_request=blood_request,
            donor=profile,
            defaults={'response': response_value, 'note': note},
        )

        if response_value == 'accepted':
            blood_request.matched_donor = profile
            blood_request.status        = 'matched'
            blood_request.save(update_fields=['matched_donor', 'status', 'updated_at'])

        notif.notify_hospital_donor_responded(blood_request, response_obj)

        messages.success(request, f'Your response has been recorded as "{response_obj.get_response_display()}".')
        return redirect('donor:incoming_requests')

    return redirect('donor:incoming_requests')


# ── NOTIFICATIONS PAGE ───────────────────────────────────────────────────────
@login_required
def notifications_page(request):
    """Full list of this donor's notifications."""
    from notifications.models import Notification

    all_notifications = Notification.objects.filter(
        recipient=request.user
    ).order_by('-created_at')

    unread_count = all_notifications.filter(is_read=False).count()

    context = {
        'notifications': all_notifications,
        'unread_count' : unread_count,
    }
    return render(request, 'donor/notifications.html', context)


# ── MARK ALL NOTIFICATIONS AS READ ───────────────────────────────────────────
@login_required
def mark_all_read(request):
    """Marks every unread notification for this user as read."""
    from notifications.models import Notification

    if request.method == 'POST':
        updated = Notification.objects.filter(
            recipient=request.user, is_read=False
        ).update(is_read=True)
        messages.success(request, f'Marked {updated} notification(s) as read.')

    return redirect('donor:notifications')

