from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from .models import HospitalProfile, BloodRequest, RequestTracking
from donor.models import DonorProfile
from notifications import services as notif


# ── HOSPITAL REGISTRATION ──
# Profile is auto-created at account signup. This view skips to dashboard
# if the profile already has a name. Only shows the form for old accounts.
@login_required
def hospital_register(request):
    existing = HospitalProfile.objects.filter(user=request.user).first()
    if existing and existing.hospital_name:
        return redirect('hospital:dashboard')

    hospital, _ = HospitalProfile.objects.get_or_create(
        user=request.user,
        defaults={'status': 'active'},
    )

    if request.method == 'POST':
        hospital.hospital_name       = request.POST.get('hospital_name', '').strip()
        hospital.registration_number = request.POST.get('registration_number', '').strip()
        hospital.district            = request.POST.get('district', '').strip()
        hospital.phone               = request.POST.get('phone', '').strip()
        hospital.email               = request.POST.get('email', '').strip()
        hospital.address             = request.POST.get('address', '').strip()
        lat_val                      = request.POST.get('latitude')
        lng_val                      = request.POST.get('longitude')
        
        if not lat_val or not lng_val:
            messages.error(request, 'Please set your hospital location before submitting.')
            return render(request, 'hospital/register.html', {'hospital': hospital})
        hospital.latitude  = lat_val
        hospital.longitude = lng_val
        
        hospital.status              = 'active'
        hospital.save()
        messages.success(request, 'Hospital profile saved!')
        return redirect('hospital:dashboard')

    return render(request, 'hospital/register.html', {'hospital': hospital})

# ── HOSPITAL DASHBOARD ──
@login_required
def hospital_dashboard(request):
    try:
        hospital = HospitalProfile.objects.get(user=request.user)
    except HospitalProfile.DoesNotExist:
        messages.warning(request, 'No hospital profile found. Please register your hospital first.')
        return redirect('hospital:register')

    from notifications.models import DonationRequest
    total_requests     = BloodRequest.objects.filter(hospital=hospital).count()
    pending_requests   = BloodRequest.objects.filter(hospital=hospital, status='pending').count()
    fulfilled_requests = BloodRequest.objects.filter(hospital=hospital, status='fulfilled').count()
    emergency_requests = BloodRequest.objects.filter(hospital=hospital, priority='emergency').count()
    recent_requests    = BloodRequest.objects.filter(hospital=hospital).order_by('-created_at')[:5]
    incoming_pending   = DonationRequest.objects.filter(hospital=hospital, status='pending').count()

    context = {
        'hospital'          : hospital,
        'total_requests'    : total_requests,
        'pending_requests'  : pending_requests,
        'fulfilled_requests': fulfilled_requests,
        'emergency_requests': emergency_requests,
        'recent_requests'   : recent_requests,
        'incoming_pending'  : incoming_pending,
    }
    return render(request, 'hospital/dashboard.html', context)


# ── CREATE BLOOD REQUEST ──
@login_required
def create_request(request):
    try:
        hospital = HospitalProfile.objects.get(user=request.user)
    except HospitalProfile.DoesNotExist:
        messages.warning(request, 'Please register your hospital first.')
        return redirect('hospital:register')

    if request.method == 'POST':
        blood_group   = request.POST.get('blood_group')
        blood_request = BloodRequest.objects.create(
            hospital       = hospital,
            blood_group    = blood_group,
            units_required = request.POST.get('units_required'),
            priority       = request.POST.get('priority'),
            patient_name   = request.POST.get('patient_name', ''),
            reason         = request.POST.get('reason', ''),
            notes          = request.POST.get('notes', ''),
            required_by    = request.POST.get('required_by') or None,
        )
        hospital.total_requests += 1
        hospital.save()

        matching_donors = DonorProfile.objects.filter(
            user__blood_group=blood_group,
            availability_status='available',
            is_eligible=True,
        ).select_related('user')
        notif.notify_blood_request_to_donors(blood_request, matching_donors)

        if blood_request.priority == 'emergency':
            from accounts.models import User
            admins = User.objects.filter(is_staff=True)
            for admin in admins:
                notif._notify(
                    admin,
                    'emergency_alert',
                    f'🚨 Emergency Blood Request — {blood_group}',
                    f'{hospital.hospital_name} created an emergency request for {blood_group}.',
                    priority='emergency',
                    url='/bl-admin/dashboard/',
                    obj_id=blood_request.pk,
                )

        messages.success(request, f'Blood request {blood_request.request_id} created. {matching_donors.count()} donors notified.')
        return redirect('hospital:request_management')

    context = {
        'hospital'    : hospital,
        'blood_groups': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'],
        'priorities'  : ['normal', 'urgent', 'emergency'],
    }
    return render(request, 'hospital/create_request.html', context)


# ── REQUEST MANAGEMENT ──
@login_required
def request_management(request):
    try:
        hospital = HospitalProfile.objects.get(user=request.user)
    except HospitalProfile.DoesNotExist:
        messages.warning(request, 'Please register your hospital first.')
        return redirect('hospital:register')

    from notifications.models import BloodRequestResponse, DonationRequest

    # FIX — treat 'all' same as no filter; template needs '' not 'all'
    status_filter = request.GET.get('status', '')
    if status_filter == 'all':
        status_filter = ''

    # FIX — pass queryset as 'requests' to match what the template loops over
    requests_qs = BloodRequest.objects.filter(hospital=hospital)
    if status_filter:
        requests_qs = requests_qs.filter(status=status_filter)
    requests_qs = requests_qs.order_by('-created_at')

    # Still build responses dict for any template sections that need it
    requests_with_responses = []
    for req in requests_qs:
        responses = BloodRequestResponse.objects.filter(blood_request=req).select_related('donor__user')
        requests_with_responses.append({'request': req, 'responses': responses})

    incoming_donation_reqs = DonationRequest.objects.filter(
        hospital=hospital
    ).order_by('-created_at')

    tabs = [
        {'value': 'all',        'label': 'All'},
        {'value': 'pending',    'label': 'Pending'},
        {'value': 'matched',    'label': 'Matched'},
        {'value': 'in_transit', 'label': 'In Transit'},
        {'value': 'fulfilled',  'label': 'Fulfilled'},
        {'value': 'cancelled',  'label': 'Cancelled'},
    ]

    context = {
        'hospital'               : hospital,
        # FIX — 'requests' matches the template's {% for req in requests %}
        'requests'               : requests_qs,
        'requests_with_responses': requests_with_responses,
        'status_filter'          : status_filter,
        'total'    : BloodRequest.objects.filter(hospital=hospital).count(),
        'pending'  : BloodRequest.objects.filter(hospital=hospital, status='pending').count(),
        'fulfilled': BloodRequest.objects.filter(hospital=hospital, status='fulfilled').count(),
        'tabs'     : tabs,
        'incoming_donation_reqs' : incoming_donation_reqs,
    }
    return render(request, 'hospital/request_management.html', context)


# ── UPDATE REQUEST STATUS (AJAX) ──
@login_required
def update_request_status(request, request_id):
    if request.method == 'POST':
        hospital      = get_object_or_404(HospitalProfile, user=request.user)
        blood_request = get_object_or_404(BloodRequest, request_id=request_id, hospital=hospital)
        new_status    = request.POST.get('status')

        if new_status in ['pending', 'matched', 'in_transit', 'fulfilled', 'cancelled']:
            blood_request.status = new_status

            if new_status == 'fulfilled':
                blood_request.units_fulfilled = blood_request.units_required
                hospital = blood_request.hospital
                hospital.fulfilled_requests += 1
                hospital.save()

            blood_request.save()
            return JsonResponse({'success': True, 'status': new_status})

    return JsonResponse({'success': False})


# ── TRACK DONOR ──
@login_required
def track_donor(request, request_id):
    hospital      = get_object_or_404(HospitalProfile, user=request.user)
    blood_request = get_object_or_404(BloodRequest, request_id=request_id, hospital=hospital)
    tracking      = RequestTracking.objects.filter(request=blood_request).first()

    context = {
        'hospital'     : hospital,
        'blood_request': blood_request,
        'tracking'     : tracking,
    }
    return render(request, 'hospital/track_donor.html', context)

@login_required
def request_tracking_json(request, request_id):
    hospital      = get_object_or_404(HospitalProfile, user=request.user)
    blood_request = get_object_or_404(BloodRequest, request_id=request_id, hospital=hospital)
    tracking      = RequestTracking.objects.filter(request=blood_request).first()

    if not tracking:
        return JsonResponse({
            'donor_lat': None, 'donor_lng': None,
            'distance_km': None, 'eta_minutes': None,
            'status': blood_request.status, 'last_updated': None,
        })

    return JsonResponse({
        'donor_lat':    tracking.donor_lat,
        'donor_lng':    tracking.donor_lng,
        'distance_km':  tracking.distance_km,
        'eta_minutes':  tracking.eta_minutes,
        'status':       blood_request.status,
        'last_updated': timezone.localtime(tracking.last_updated).strftime('%I:%M %p'),
    })

@login_required
def track_donor_status(request, request_id):
    hospital      = get_object_or_404(HospitalProfile, user=request.user)
    blood_request = get_object_or_404(BloodRequest, request_id=request_id, hospital=hospital)
    tracking      = RequestTracking.objects.filter(request=blood_request).first()

    if not tracking:
        return JsonResponse({'distance_km': None, 'eta_minutes': None, 'donor_lat': None, 'donor_lng': None})

    return JsonResponse({
        'distance_km': tracking.distance_km,
        'eta_minutes': tracking.eta_minutes,
        'donor_lat':   tracking.donor_lat,
        'donor_lng':   tracking.donor_lng,
        'status':      blood_request.status,
    })
