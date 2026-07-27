from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from .models import SOSRequest, DonorMatch
from donor.models import DonorProfile


BLOOD_GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']
DISTRICTS = [
    ('thiruvananthapuram', 'Thiruvananthapuram'),
    ('kollam', 'Kollam'),
    ('pathanamthitta', 'Pathanamthitta'),
    ('alappuzha', 'Alappuzha'),
    ('kottayam', 'Kottayam'),
    ('idukki', 'Idukki'),
    ('ernakulam', 'Ernakulam'),
    ('thrissur', 'Thrissur'),
    ('palakkad', 'Palakkad'),
    ('malappuram', 'Malappuram'),
    ('kozhikode', 'Kozhikode'),
    ('wayanad', 'Wayanad'),
    ('kannur', 'Kannur'),
    ('kasaragod', 'Kasaragod'),
]
PRIORITIES = ['critical', 'high', 'medium']


# ── AI MATCHING SCORE ──
def calculate_match_score(donor, sos):
    score = 0

    # Blood group match — highest weight
    if donor.user.blood_group == sos.blood_group:
        score += 50

    # Availability
    if donor.availability_status == 'available':
        score += 25

    # Eligibility
    if donor.can_donate:
        score += 15

    # District match
    if donor.user.district == sos.district:
        score += 10

    return score


# ── SOS REQUEST ──
@login_required
def sos_request(request):
    if request.method == 'POST':
        sos = SOSRequest.objects.create(
            requested_by     = request.user,
            blood_group      = request.POST.get('blood_group'),
            units_required   = request.POST.get('units_required') or 1,
            patient_name     = request.POST.get('patient_name', ''),
            hospital_name    = request.POST.get('hospital_name'),
            district         = request.POST.get('district'),
            contact_number   = request.POST.get('contact_number'),
            priority         = request.POST.get('priority', 'critical'),
            additional_notes = request.POST.get('additional_notes', ''),
        )

        # AI Matching — find best donors
        donors = DonorProfile.objects.filter(
            availability_status='available',
            is_eligible=True
        )

        matches = []
        for donor in donors:
            score = calculate_match_score(donor, sos)
            if score >= 50:
                matches.append((score, donor))

        # Sort by score descending
        matches.sort(key=lambda x: x[0], reverse=True)

        # Save top 5 matches
        for score, donor in matches[:5]:
            DonorMatch.objects.create(
                sos_request = sos,
                donor       = donor,
                match_score = score,
            )

        sos.ai_match_score = matches[0][0] if matches else 0
        sos.save()

        # FIX #9 — trigger emergency notifications to donors + admins
        from emergency.notification_hooks import on_sos_created
        on_sos_created(sos)

        messages.success(request, f'SOS Request {sos.sos_id} created! {len(matches[:5])} donors matched.')
        return redirect('emergency:detail', sos_id=sos.sos_id)

    context = {
        'blood_groups': BLOOD_GROUPS,
        'districts'   : DISTRICTS,
        'priorities'  : PRIORITIES,
    }
    return render(request, 'emergency/sos.html', context)


# ── ACTIVE REQUESTS ──
@login_required
def active_requests(request):
    sos_list = SOSRequest.objects.filter(
        status='active'
    ).order_by('-created_at')

    # FIX #10 — filters were never read from the querystring or applied
    blood_filter    = request.GET.get('blood_group', '')
    district_filter = request.GET.get('district', '')
    priority_filter = request.GET.get('priority', '')

    if blood_filter:
        sos_list = sos_list.filter(blood_group=blood_filter)
    if district_filter:
        sos_list = sos_list.filter(district=district_filter)
    if priority_filter:
        sos_list = sos_list.filter(priority=priority_filter)

    context = {
        'sos_list'        : sos_list,
        'total_active'    : sos_list.count(),
        # FIX #10 — template expects `total_critical`, view was sending `critical`
        'total_critical'  : sos_list.filter(priority='critical').count(),
        'high'            : sos_list.filter(priority='high').count(),
        # FIX #10 — filter dropdowns had no options at all
        'blood_groups'    : BLOOD_GROUPS,
        'districts'       : DISTRICTS,
        'priorities'      : PRIORITIES,
        'blood_filter'    : blood_filter,
        'district_filter' : district_filter,
        'priority_filter' : priority_filter,
    }
    return render(request, 'emergency/active_requests.html', context)


# ── SOS DETAIL ──  (FIX #1 — single clean definition, lookup by sos_id string)
@login_required
def sos_detail(request, sos_id):
    sos     = get_object_or_404(SOSRequest, sos_id=sos_id)
    matches = DonorMatch.objects.filter(
        sos_request=sos
    ).order_by('-match_score')

    context = {
    'sos'        : sos,
    'matches'    : matches,
    'can_manage' : sos.requested_by_id == request.user.id or request.user.is_staff,
    }
    return render(request, 'emergency/sos_detail.html', context)


# ── CANCEL SOS ──  (FIX #1 — single clean definition with login + ownership check)
# Requester can always cancel their own SOS. Staff can force-cancel any SOS
# (e.g. an abandoned/fake request the original poster never resolved).
@login_required
def cancel_sos(request, sos_id):
    if request.method == 'POST':
        sos = get_object_or_404(SOSRequest, sos_id=sos_id)
        if sos.requested_by_id != request.user.id and not request.user.is_staff:
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'error': 'Not authorized to cancel this SOS.'}, status=403)
            messages.error(request, 'You are not authorized to cancel this SOS request.')
            return redirect('emergency:active')

        sos.status = 'cancelled'
        sos.save()
        # FIX #12 — was returning raw JSON even for normal (non-AJAX) form posts
        if request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'success': True})
        messages.success(request, f'SOS {sos.sos_id} cancelled.')
        return redirect('emergency:active')
    return JsonResponse({'success': False})


# ── RESOLVE SOS (mark as fulfilled) ──
# Same ownership-or-staff rule as cancel_sos.
@login_required
def resolve_sos(request, sos_id):
    if request.method == 'POST':
        sos = get_object_or_404(SOSRequest, sos_id=sos_id)
        if sos.requested_by_id != request.user.id and not request.user.is_staff:
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'error': 'Not authorized to resolve this SOS.'}, status=403)
            messages.error(request, 'You are not authorized to resolve this SOS request.')
            return redirect('emergency:active')

        sos.status = 'fulfilled'
        sos.save()
        messages.success(request, f'SOS {sos.sos_id} marked as fulfilled. Thank you! 🩸')
        return redirect('emergency:active')
    return JsonResponse({'success': False})


# ── ACCEPT SOS (AJAX) ──  (FIX #1 — merged accept_match + accept_sos, uses M2M correctly)
# Only donor-role accounts can accept a match — an admin/hospital account
# accidentally holding a stray DonorProfile shouldn't be able to "accept" a donation.
@login_required
def accept_sos(request, sos_id):
    if request.method == 'POST':
        if getattr(request.user, 'role', None) != 'donor':
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'error': 'Only donor accounts can accept a match.'}, status=403)
            messages.error(request, 'Only donor accounts can accept an SOS match.')
            return redirect('emergency:active')

        sos = get_object_or_404(SOSRequest, sos_id=sos_id)
        try:
            donor = DonorProfile.objects.get(user=request.user)
            match = DonorMatch.objects.get(sos_request=sos, donor=donor)
            match.is_accepted = True
            match.save()
            sos.status = 'matched'
            sos.save()
            messages.success(
                request,
                f'You accepted the SOS for {sos.blood_group}. Please contact {sos.contact_number}.'
            )
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'success': True})
            return redirect('emergency:detail', sos_id=sos.sos_id)
        except (DonorProfile.DoesNotExist, DonorMatch.DoesNotExist):
            if request.headers.get('x-requested-with') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'error': 'Match not found'})
            messages.error(request, 'You are not matched to this SOS request.')
            return redirect('emergency:active')
    return JsonResponse({'success': False})
