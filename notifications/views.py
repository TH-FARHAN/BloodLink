from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.utils import timezone

from .models import Notification, DonationRequest, BloodRequestResponse
from hospital.models import BloodRequest, HospitalProfile
from bloodbank.models import BloodBankProfile
from donor.models import DonorProfile
from . import services
from django.contrib import messages
from django.db import transaction
import math




# ── NOTIFICATION BELL (AJAX) ────────────────────────────────────────────

@login_required
def api_unread_count(request):
    count = Notification.objects.filter(recipient=request.user, is_read=False).count()
    return JsonResponse({'count': count})


@login_required
def api_recent_notifications(request):
    notifs = Notification.objects.filter(recipient=request.user).order_by('-created_at')[:10]
    data = [{
        'id':       n.pk,
        'title':    n.title,
        'message':  n.message,
        'priority': n.priority,
        'is_read':  n.is_read,
        'url':      n.action_url,
        'time':     n.created_at.strftime('%d %b %H:%M'),
    } for n in notifs]
    return JsonResponse({'notifications': data})


@login_required
@require_POST
def api_mark_read(request, pk):
    n = get_object_or_404(Notification, pk=pk, recipient=request.user)
    n.mark_read()
    return JsonResponse({'success': True})


@login_required
@require_POST
def api_mark_all_read(request):
    Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
    return JsonResponse({'success': True})


# ── FULL NOTIFICATION PAGE ──────────────────────────────────────────────

@login_required
def notification_list(request):
    notifications = Notification.objects.filter(recipient=request.user)
    return render(request, 'notifications/notification_list.html', {
        'notifications': notifications,
        'unread_count': notifications.filter(is_read=False).count(),
    })


# ── DONOR → HOSPITAL/BLOODBANK DONATION REQUEST ─────────────────────────

@login_required
def donate_intent(request):
    hospitals  = HospitalProfile.objects.filter(status='active').order_by('hospital_name')
    bloodbanks = BloodBankProfile.objects.filter(status='active').order_by('bank_name')
    return render(request, 'notifications/donate_intent.html', {
        'hospitals':  hospitals,
        'bloodbanks': bloodbanks,
    })


@login_required
@require_POST
def create_donation_request(request):
    donor       = get_object_or_404(DonorProfile, user=request.user)
    target_type = request.POST.get('target_type')
    target_id   = request.POST.get('target_id')
    message     = request.POST.get('message', '')

    dr = DonationRequest(donor=donor, target_type=target_type, message=message)

    if target_type == 'hospital':
        dr.hospital = get_object_or_404(HospitalProfile, pk=target_id)
    elif target_type == 'bloodbank':
        dr.blood_bank = get_object_or_404(BloodBankProfile, pk=target_id)
    else:
        return JsonResponse({'error': 'Invalid target'}, status=400)

    dr.save()
    services.notify_donation_request_created(dr)

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({'success': True, 'id': dr.pk})
    return redirect('donor:dashboard')


# ── HOSPITAL / BLOOD BANK: MANAGE INCOMING DONATION REQUESTS ───────────

@login_required
def incoming_donation_requests(request):
    role          = getattr(request.user, 'role', '')
    donation_reqs = None

    if role == 'hospital':
        hospital      = get_object_or_404(HospitalProfile, user=request.user)
        donation_reqs = DonationRequest.objects.filter(hospital=hospital)
    elif role == 'blood_bank':  # FIX — correct role string
        bb            = get_object_or_404(BloodBankProfile, user=request.user)
        donation_reqs = DonationRequest.objects.filter(blood_bank=bb)

    return render(request, 'notifications/incoming_donation_requests.html', {
        'donation_requests': donation_reqs,
    })


@login_required
@require_POST
def respond_donation_request(request, pk):
    dr     = get_object_or_404(DonationRequest, pk=pk)
    action = request.POST.get('action')
    note   = request.POST.get('note', '')

    role = getattr(request.user, 'role', '')
    if role == 'hospital' and dr.hospital and dr.hospital.user != request.user:
        return JsonResponse({'error': 'Forbidden'}, status=403)
    if role == 'blood_bank' and dr.blood_bank and dr.blood_bank.user != request.user:
        return JsonResponse({'error': 'Forbidden'}, status=403)

    dr.response_note = note

    if action == 'accept':
        dr.status = 'accepted'
        dr.save()
        services.notify_donation_request_accepted(dr)

    elif action == 'reject':
        dr.status = 'rejected'
        dr.save()
        services.notify_donation_request_rejected(dr)

    elif action == 'info':
        dr.status = 'info_needed'
        dr.save()
        services.notify_donation_request_info(dr)

    elif action == 'schedule':
        dr.status         = 'scheduled'
        dr.scheduled_date = request.POST.get('scheduled_date')
        dr.scheduled_time = request.POST.get('scheduled_time')
        dr.save()
        services.notify_appointment_scheduled(dr)

    elif action == 'complete':
        from donor.models import DonationRecord, DonorProfile
        from django.utils import timezone
        from django.db.models import F

        dr.status = 'completed'
        dr.save()
        services.notify_donation_completed(dr)

        # Auto-create donation record
        DonationRecord.objects.get_or_create(
            donor=dr.donor,
            donation_date=timezone.now().date(),
            defaults={
                'blood_group'  : dr.donor.user.blood_group,
                'units'        : 1.0,
                'hospital_name': dr.target_name,
                'district'     : dr.donor.user.district,
                'status'       : 'completed',
            }
        )

        # Update donor profile stats
        DonorProfile.objects.filter(pk=dr.donor.pk).update(
            total_donations=F('total_donations') + 1,
            last_donation_date=timezone.now().date(),
        )

    elif action == 'cancel':
        dr.status = 'cancelled'
        dr.save()
        from .models import Notification
        Notification.objects.create(
            recipient         = dr.donor.user,
            notification_type = 'donation_request_cancelled',
            title             = '❌ Donation Request Cancelled',
            message           = f'Your donation request to {dr.target_name} was cancelled. '
                                f'Reason: {dr.response_note or "Not specified"}',
            action_url        = '/donor/dashboard/',
            related_object_id = dr.pk,
        )

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({'success': True, 'status': dr.status})
    return redirect('notifications:incoming_donation_requests')

# ── INCOMING TRANSFERS (Hospital view) ───────────────────────────────
@login_required
def incoming_transfers(request):
    from bloodbank.models import BloodTransfer
    from hospital.models import HospitalProfile

    role = getattr(request.user, 'role', '')
    if role != 'hospital':
        messages.error(request, 'This page is only available to hospitals.')
        return redirect('core:home')

    hospital  = get_object_or_404(HospitalProfile, user=request.user)
    transfers = BloodTransfer.objects.filter(to_hospital=hospital).order_by('-created_at')

    return render(request, 'notifications/incoming_transfers.html', {
        'transfers': transfers,
    })


# ── RESPOND TO TRANSFER (Accept/Reject) ──────────────────────────────
@login_required
@require_POST
def respond_transfer(request, pk):
    from bloodbank.models import BloodTransfer
    from notifications import services as notif

    transfer = get_object_or_404(BloodTransfer, pk=pk)

    if transfer.to_hospital and transfer.to_hospital.user != request.user:
        return JsonResponse({'error': 'Forbidden'}, status=403)

    action = request.POST.get('action')
    if action == 'accept':
        transfer.status = 'approved'
        transfer.save(update_fields=['status', 'updated_at'])
    elif action == 'reject':
        transfer.mark_rejected()
    elif action == 'complete':
        transfer.mark_completed()
    else:
        return JsonResponse({'error': 'Invalid action'}, status=400)

    notif.notify_transfer_responded(transfer)

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({'success': True, 'status': transfer.status})
    return redirect('notifications:incoming_transfers')

# ── DONOR RESPONDS TO BLOOD REQUEST ────────────────────────────────────


@login_required
def blood_request_respond(request, pk):
    donor = get_object_or_404(DonorProfile, user=request.user)

    if request.method == 'POST':
        response_val = request.POST.get('response')
        note         = request.POST.get('note', '')

        with transaction.atomic():
            # Lock the BloodRequest row so no other donor's accept can
            # race past this check at the same time.
            blood_request = BloodRequest.objects.select_for_update().get(pk=pk)

            existing = BloodRequestResponse.objects.filter(
                blood_request=blood_request, donor=donor
            ).first()

            # 1) Ineligible donor → force reject
            if response_val == 'accepted' and not donor.can_donate:
                response_val = 'rejected'
                if donor.next_eligible_date:
                    note = (
                        f"Auto-declined: donor not eligible until "
                        f"{donor.next_eligible_date.strftime('%b %d, %Y')}."
                    )
                else:
                    note = "Auto-declined: donor is currently marked ineligible."

            # 2) Request already fully matched/fulfilled → force reject
            elif response_val == 'accepted' and blood_request.status in ('matched', 'fulfilled', 'cancelled'):
                response_val = 'rejected'
                note = "Auto-declined: this request has already been fulfilled by another donor."

            # 3) All good → actually reserve this donor for the request
            elif response_val == 'accepted':
                blood_request.matched_donor   = donor
                blood_request.units_fulfilled = min(
                    blood_request.units_required,
                    blood_request.units_fulfilled + 1.0
                )
                if blood_request.units_fulfilled >= blood_request.units_required:
                    blood_request.status = 'matched'
                blood_request.save(update_fields=['matched_donor', 'units_fulfilled', 'status', 'updated_at'])

            if existing:
                existing.response = response_val
                existing.note     = note
                existing.save()
                resp_obj = existing
            else:
                resp_obj = BloodRequestResponse.objects.create(
                    blood_request=blood_request,
                    donor=donor,
                    response=response_val,
                    note=note,
                )

        services.notify_hospital_donor_responded(blood_request, resp_obj)

        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({
                'success': True,
                'actual_response': response_val,
            })

        if response_val == 'rejected' and request.POST.get('response') == 'accepted':
            messages.warning(
                request,
                "This request could not be accepted — it may already be fulfilled or you're currently ineligible to donate."
            )

        return redirect('notifications:donor_incoming_requests')

    blood_request = get_object_or_404(BloodRequest, pk=pk)
    existing = BloodRequestResponse.objects.filter(
        blood_request=blood_request, donor=donor
    ).first()
    return render(request, 'notifications/blood_request_respond.html', {
        'blood_request': blood_request,
        'existing':      existing,
    })
# ── DONOR: SEE BLOOD REQUESTS SENT TO THEM ─────────────────────────────

@login_required
def donor_incoming_requests(request):
    donor = get_object_or_404(DonorProfile, user=request.user)

    from hospital.models import BloodRequest as BR

    # NOTE: confirm whether blood_group lives on request.user or on donor.
    # If it's on DonorProfile instead of the User model, change this line to:
    #     blood_group=donor.blood_group
    blood_group = getattr(request.user, 'blood_group', None)

    blood_requests = BR.objects.filter(status__in=['pending', 'matched'])
    if blood_group:
        blood_requests = blood_requests.filter(blood_group=blood_group)
    blood_requests = blood_requests.select_related('hospital').order_by('-created_at')

    # Map donor's existing responses by blood_request_id for O(1) lookup
    responses_by_request = {
        r.blood_request_id: r.response
        for r in BloodRequestResponse.objects.filter(donor=donor)
    }

    # Attach computed/related fields onto each request object so the
    # template (donor/incoming_requests.html) can read them directly
    # in the {% for req in requests %} loop.
    requests_list = list(blood_requests)
    for req in requests_list:
        req.donor_response = responses_by_request.get(req.pk)
        req.hospital_name = req.hospital.hospital_name
        req.district = getattr(req.hospital, 'district', '')

    pending_count = sum(1 for r in requests_list if r.donor_response is None)

    return render(request, 'donor/incoming_requests.html', {
        'requests':           requests_list,
        'pending_count':      pending_count,
        'can_donate':         donor.can_donate,           # DonorProfile @property
        'next_eligible_date': donor.next_eligible_date,    # DonorProfile @property
        'availability':       donor.availability_status,   # confirmed field name
        'donor':              donor,
    })


@login_required
@require_POST
def update_donor_location(request):
    donor = get_object_or_404(DonorProfile, user=request.user)
    try:
        lat = float(request.POST.get('lat'))
        lng = float(request.POST.get('lng'))
    except (TypeError, ValueError):
        return JsonResponse({'success': False, 'error': 'Invalid coordinates'}, status=400)

    # Update location for every request this donor is currently matched to
    matched_requests = BloodRequest.objects.filter(
        matched_donor=donor,
        status__in=['matched', 'in_transit']
    )

    from hospital.models import RequestTracking  # avoid top-level circular import

    updated = []
    for blood_request in matched_requests:
        tracking, _ = RequestTracking.objects.get_or_create(request=blood_request)
        tracking.donor_lat = lat
        tracking.donor_lng = lng

        hospital = blood_request.hospital
        if hospital.latitude is not None and hospital.longitude is not None:
            distance_km = haversine_distance(lat, lng, hospital.latitude, hospital.longitude)
            tracking.distance_km = round(distance_km, 2)
            # crude ETA: assume ~30 km/h average local travel speed
            tracking.eta_minutes = max(1, round((distance_km / 30) * 60))

        tracking.save()
        updated.append(blood_request.request_id)

    return JsonResponse({'success': True, 'updated_requests': updated})


def haversine_distance(lat1, lon1, lat2, lon2):
    """Straight-line distance in km between two GPS points."""
    R = 6371  # Earth's radius in km
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))