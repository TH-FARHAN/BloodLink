from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from datetime import timedelta
from .models import BloodBankProfile, BloodUnit, BloodTransfer, UNIT_STATUS
from django.views.decorators.http import require_POST
from django.core.exceptions import ValidationError

# ── HELPER ──
def get_bloodbank(request):
    try:
        return BloodBankProfile.objects.get(user=request.user)
    except BloodBankProfile.DoesNotExist:
        return None


# ── REGISTRATION ──
@login_required
def bloodbank_register(request):
    if request.method == 'POST':
        user = request.user
        if BloodBankProfile.objects.filter(user=user).exists():
            messages.error(request, 'Blood bank profile already exists.')
            return redirect('bloodbank:dashboard')

        BloodBankProfile.objects.create(
            user           = user,
            bank_name      = request.POST.get('bank_name'),
            license_number = request.POST.get('license_number'),
            district       = request.POST.get('district'),
            address        = request.POST.get('address'),
            phone          = request.POST.get('phone'),
            email          = request.POST.get('email'),
            latitude       = request.POST.get('latitude') or None,
            longitude      = request.POST.get('longitude') or None,
            status         = 'active',
        )
        messages.success(request, 'Blood Bank registered! Awaiting admin approval.')
        return redirect('bloodbank:dashboard')

    return render(request, 'bloodbank/register.html')


# ── DASHBOARD ──
@login_required
def bloodbank_dashboard(request):
    bank = get_bloodbank(request)
    from .inventory_alerts import auto_expire_units
    auto_expire_units(bank)
    if not bank:
        messages.warning(request, 'Please register your blood bank first.')
        return redirect('bloodbank:register')

    today        = timezone.now().date()
    total_units  = BloodUnit.objects.filter(blood_bank=bank, status='available').count()

    expiring_soon = BloodUnit.objects.filter(
        blood_bank=bank,
        status='available',
        expiry_date__lte=today + timedelta(days=7),
        expiry_date__gte=today,
    ).count()

    # FIX #7 — expired units should NOT be status='available';
    # query units whose expiry_date has passed regardless of current status,
    # so the dashboard shows the real number needing attention.
    expired_units = BloodUnit.objects.filter(
        blood_bank=bank,
        expiry_date__lt=today,
        status__in=['available', 'reserved'],  # units still active but now expired
    ).count()

    total_transfers = BloodTransfer.objects.filter(from_bank=bank).count()

    blood_groups  = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']
    stock_summary = []
    for bg in blood_groups:
        count = BloodUnit.objects.filter(
            blood_bank=bank,
            blood_group=bg,
            status='available'
        ).count()
        stock_summary.append({'group': bg, 'count': count})

    recent_transfers = BloodTransfer.objects.filter(
        from_bank=bank
    ).order_by('-created_at')[:5]

    context = {
        'bank'            : bank,
        'total_units'     : total_units,
        'expiring_soon'   : expiring_soon,
        'expired_units'   : expired_units,
        'total_transfers' : total_transfers,
        'stock_summary'   : stock_summary,
        'recent_transfers': recent_transfers,
    }
    return render(request, 'bloodbank/dashboard.html', context)


# ── INVENTORY ──
@login_required
def inventory(request):
    bank = get_bloodbank(request)
    from .inventory_alerts import auto_expire_units
    auto_expire_units(bank)
    if not bank:
        messages.warning(request, 'Please register your blood bank first.')
        return redirect('bloodbank:register')

    blood_group_filter = request.GET.get('blood_group', 'all')
    status_filter      = request.GET.get('status', 'available')

    units = BloodUnit.objects.filter(blood_bank=bank)

    if blood_group_filter != 'all':
        units = units.filter(blood_group=blood_group_filter)
    if status_filter != 'all':
        units = units.filter(status=status_filter)

    context = {
        'bank'              : bank,
        'units'             : units.order_by('expiry_date'),
        'blood_group_filter': blood_group_filter,
        'status_filter'     : status_filter,
        'blood_groups'      : ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'],
        'total_available'   : BloodUnit.objects.filter(blood_bank=bank, status='available').count(),
    }
    return render(request, 'bloodbank/inventory.html', context)


# ── ADD BLOOD UNITS ──
@login_required
def add_units(request):
    bank = get_bloodbank(request)
    if not bank:
        messages.warning(request, 'Please register your blood bank first.')
        return redirect('bloodbank:register')

    if request.method == 'POST':
        BloodUnit.objects.create(
            blood_bank     = bank,
            blood_group    = request.POST.get('blood_group'),
            donor_name     = request.POST.get('donor_name', ''),
            donor_id       = request.POST.get('donor_id', ''),
            collected_date = request.POST.get('collected_date'),
            expiry_date    = request.POST.get('expiry_date'),
            notes          = request.POST.get('notes', ''),
        )
        bank.total_units += 1
        bank.save()
        messages.success(request, 'Blood unit added successfully.')
        return redirect('bloodbank:inventory')

    context = {
        'bank'        : bank,
        'blood_groups': ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'],
        'today'       : timezone.now().date(),
    }
    return render(request, 'bloodbank/add_units.html', context)


# ── EXPIRY MONITORING ──
@login_required
def expiry_monitoring(request):
    bank = get_bloodbank(request)
    if not bank:
        messages.warning(request, 'Please register your blood bank first.')
        return redirect('bloodbank:register')

    today          = timezone.now().date()
    expiring_3days = BloodUnit.objects.filter(
        blood_bank=bank, status='available',
        expiry_date__lte=today + timedelta(days=3),
        expiry_date__gte=today
    )
    expiring_7days = BloodUnit.objects.filter(
        blood_bank=bank, status='available',
        expiry_date__lte=today + timedelta(days=7),
        expiry_date__gt=today + timedelta(days=3)
    )
    # FIX #7 — show truly expired units (no longer just status='available')
    already_expired = BloodUnit.objects.filter(
        blood_bank=bank,
        expiry_date__lt=today,
        status__in=['available', 'reserved'],
    )

    context = {
        'bank'           : bank,
        'expiring_3days' : expiring_3days,
        'expiring_7days' : expiring_7days,
        'already_expired': already_expired,
        'today'          : today,
    }
    return render(request, 'bloodbank/expiry.html', context)


# ── BLOOD TRANSFER ──
@login_required
def blood_transfer(request):
    from hospital.models import HospitalProfile
    from notifications import services as notif
    bank = get_bloodbank(request)
    if not bank:
        messages.warning(request, 'Please register your blood bank first.')
        return redirect('bloodbank:register')

    if request.method == 'POST':
        hospital_id = request.POST.get('to_hospital')
        hospital    = get_object_or_404(HospitalProfile, pk=hospital_id)
        blood_group = request.POST.get('blood_group')

        try:
            units = int(request.POST.get('units'))
            if units <= 0:
                raise ValueError
        except (TypeError, ValueError):
            messages.error(request, 'Please enter a valid number of units.')
            return redirect('bloodbank:transfer')

        # check stock BEFORE creating the transfer
        available_count = BloodUnit.objects.filter(
            blood_bank=bank,
            blood_group=blood_group,
            status='available'
        ).count()

        if units > available_count:
            messages.error(
                request,
                f'Only {available_count} unit(s) of {blood_group} available. '
                f'You requested {units}.'
            )
            return redirect('bloodbank:transfer')

        transfer = BloodTransfer.objects.create(
            from_bank        = bank,
            to_hospital      = hospital,
            to_hospital_name = hospital.hospital_name,
            blood_group      = blood_group,
            units            = units,
            transfer_date    = request.POST.get('transfer_date') or None,
            notes            = request.POST.get('notes', ''),
        )
        try:
            transfer.reserve_units()
        except ValidationError as e:
            transfer.delete()
            messages.error(request, str(e))
            return redirect('bloodbank:transfer')

        notif.notify_transfer_created(transfer)
        messages.success(request, 'Transfer request created successfully.')
        return redirect('bloodbank:dashboard')

    transfers = BloodTransfer.objects.filter(from_bank=bank).order_by('-created_at')
    registered_hospitals = HospitalProfile.objects.filter(
        status='active'
    ).order_by('hospital_name')
    context = {
        'bank'                 : bank,
        'transfers'            : transfers,
        'blood_groups'         : ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'],
        'today'                : timezone.now().date(),
        'registered_hospitals' : registered_hospitals,
    }
    return render(request, 'bloodbank/transfer.html', context)

# ── FULFILL HOSPITAL REQUEST ──
@login_required
def fulfill_request(request, pk):
    from hospital.models import BloodRequest
    from notifications import services as notif

    bank = get_bloodbank(request)
    if not bank:
        messages.warning(request, 'Please register your blood bank first.')
        return redirect('bloodbank:register')

    blood_request = get_object_or_404(BloodRequest, pk=pk)

    if request.method == 'POST':
        unit_ids = request.POST.getlist('unit_ids')
        if not unit_ids:
            messages.error(request, 'Please select at least one unit to fulfill.')
            return redirect('bloodbank:fulfill_request', pk=pk)

        units = BloodUnit.objects.filter(
            id__in=unit_ids,
            blood_bank=bank,
            blood_group=blood_request.blood_group,
            status='available',
        )
        fulfilled_count = units.count()
        if fulfilled_count == 0:
            messages.error(request, 'Selected units are no longer available.')
            return redirect('bloodbank:fulfill_request', pk=pk)

        units.update(status='reserved')

        blood_request.units_fulfilled += fulfilled_count
        blood_request.status = (
            'in_transit' if blood_request.units_fulfilled >= blood_request.units_required
            else 'matched'
        )
        blood_request.save(update_fields=['units_fulfilled', 'status', 'updated_at'])

        transfer = BloodTransfer.objects.create(
            from_bank        = bank,
            to_hospital      = blood_request.hospital,
            to_hospital_name = blood_request.hospital.hospital_name,
            blood_group      = blood_request.blood_group,
            units            = fulfilled_count,
            notes            = f'Auto-created from fulfillment of {blood_request.request_id}',
        )
        notif.notify_transfer_created(transfer)

        messages.success(request, f'{fulfilled_count} unit(s) marked for {blood_request.hospital.hospital_name}.')
        return redirect('bloodbank:dashboard')

    available_units = BloodUnit.objects.filter(
        blood_bank=bank,
        blood_group=blood_request.blood_group,
        status='available',
    ).order_by('expiry_date')

    context = {
        'bank'           : bank,
        'blood_request'  : blood_request,
        'available_units': available_units,
    }
    return render(request, 'bloodbank/fulfill_request.html', context)

# ── UPDATE UNIT STATUS (AJAX) ──
def update_unit_status(request, unit_id):
    if request.method == 'POST':
        unit       = get_object_or_404(BloodUnit, unit_id=unit_id)
        new_status = request.POST.get('status')
        if new_status in ['available', 'reserved', 'used', 'expired', 'discarded']:
            unit.status = new_status
            unit.save()

            from .inventory_alerts import check_inventory_levels
            check_inventory_levels(unit.blood_bank)

            return JsonResponse({'success': True, 'status': new_status})
    return JsonResponse({'success': False})


@login_required
@require_POST
def update_unit_status(request, unit_id):
    bank = get_bloodbank(request)
    unit = get_object_or_404(BloodUnit, unit_id=unit_id, blood_bank=bank)
    new_status = request.POST.get('status')

    if new_status not in dict(UNIT_STATUS):
        return JsonResponse({'success': False, 'error': 'Invalid status'}, status=400)

    unit.status = new_status
    unit.save(update_fields=['status'])
    return JsonResponse({'success': True, 'status': unit.get_status_display()})