from .models import Notification

def _notify(recipient, ntype, title, message, priority='normal', url='', obj_id=None):
    if recipient is None:
        return
    Notification.objects.create(
        recipient=recipient,
        notification_type=ntype,
        title=title,
        message=message,
        priority=priority,
        action_url=url,
        related_object_id=obj_id,
    )


# ── DONOR → HOSPITAL / BLOOD BANK ──────────────────────────────────────

def notify_donation_request_created(donation_request):
    """Notify target hospital/blood bank that a donor wants to donate."""
    target_user = donation_request.target_user
    donor_name  = donation_request.donor.user.get_full_name() or donation_request.donor.user.username
    _notify(
        target_user,
        'donation_request_created',
        '🩸 New Donation Request',
        f'{donor_name} wants to donate blood at your facility.',
        url='/notifications/donation-requests/',
        obj_id=donation_request.pk,
    )


def notify_donation_request_accepted(donation_request):
    donor_user = donation_request.donor.user
    _notify(
        donor_user,
        'donation_request_accepted',
        '✅ Donation Request Accepted',
        f'Your donation request to {donation_request.target_name} has been accepted!',
        url='/donor/dashboard/',
        obj_id=donation_request.pk,
    )


def notify_donation_request_rejected(donation_request):
    donor_user = donation_request.donor.user
    _notify(
        donor_user,
        'donation_request_rejected',
        '❌ Donation Request Rejected',
        f'Your donation request to {donation_request.target_name} was rejected. '
        f'Reason: {donation_request.response_note or "Not specified"}',
        url='/donor/dashboard/',
        obj_id=donation_request.pk,
    )


def notify_donation_request_info(donation_request):
    donor_user = donation_request.donor.user
    _notify(
        donor_user,
        'donation_request_info',
        '📋 More Information Needed',
        f'{donation_request.target_name} needs more information: {donation_request.response_note}',
        url='/donor/dashboard/',
        obj_id=donation_request.pk,
    )


def notify_appointment_scheduled(donation_request):
    donor_user = donation_request.donor.user
    _notify(
        donor_user,
        'appointment_scheduled',
        '📅 Appointment Scheduled',
        f'Your appointment at {donation_request.target_name} is scheduled for '
        f'{donation_request.scheduled_date} at {donation_request.scheduled_time}.',
        url='/donor/appointment/',
        obj_id=donation_request.pk,
    )


def notify_donation_completed(donation_request):
    donor_user = donation_request.donor.user
    _notify(
        donor_user,
        'donation_completed',
        '🎉 Donation Completed!',
        f'Thank you! Your donation at {donation_request.target_name} is complete. '
        f'You are a lifesaver!',
        url='/donor/journey/',
        obj_id=donation_request.pk,
    )


# ── HOSPITAL / BLOOD BANK → DONORS ─────────────────────────────────────
def notify_blood_request_to_donors(blood_request, matching_donors):
    """Notify matching donors about a new blood request."""
    hospital_name = blood_request.hospital.hospital_name
    priority_map  = {'normal': 'normal', 'urgent': 'high', 'emergency': 'emergency'}
    priority      = priority_map.get(blood_request.priority, 'normal')

    for donor in matching_donors:
        _notify(
            donor.user,
            'blood_request_created',
            f'🩸 Blood Needed — {blood_request.blood_group}',
            f'{hospital_name} urgently needs {blood_request.blood_group} blood '
            f'({blood_request.units_required} units). Can you help?',
            priority=priority,
            url=f'/notifications/blood-requests/{blood_request.pk}/respond/',
            obj_id=blood_request.pk,
        )


def notify_hospital_donor_responded(blood_request, donor_response):
    """Notify hospital when a donor responds to their blood request."""
    hospital_user  = blood_request.hospital.user
    donor_name     = donor_response.donor.user.get_full_name() or donor_response.donor.user.username
    response_label = donor_response.get_response_display()

    _notify(
        hospital_user,
        'blood_request_responded',
        f'👤 Donor Responded — {response_label}',
        f'{donor_name} has {response_label.lower()} your blood request '
        f'(REQ-{blood_request.request_id}).',
        url='/hospital/request/manage/',
        obj_id=blood_request.pk,
    )
    
# ── BLOOD BANK → HOSPITAL (TRANSFERS) ───────────────────────────────────

def notify_transfer_created(transfer):
    """Notify the receiving hospital that a blood bank has initiated a transfer."""
    if not transfer.to_hospital:
        return  # legacy transfer with no linked hospital account — nothing to notify

    hospital_user = transfer.to_hospital.user
    bank_name     = transfer.from_bank.bank_name

    _notify(
        hospital_user,
        'inventory_available',
        '📦 Incoming Blood Transfer',
        f'{bank_name} wants to send you {transfer.units} unit(s) of {transfer.blood_group}.',
        url='/notifications/transfers/',
        obj_id=transfer.pk,
    )


def notify_transfer_responded(transfer):
    """Notify the blood bank when a hospital accepts/rejects/completes a transfer."""
    bank_user      = transfer.from_bank.user
    hospital_name  = transfer.to_hospital_name
    status_label   = transfer.get_status_display()

    _notify(
        bank_user,
        'inventory_available',
        f'📦 Transfer {status_label}',
        f'{hospital_name} has marked your transfer of {transfer.units} unit(s) '
        f'({transfer.blood_group}) as {status_label.lower()}.',
        url='/bloodbank/transfer/',
        obj_id=transfer.pk,
    )


# ── EMERGENCY ───────────────────────────────────────────────────────────
def notify_emergency_sos(sos_request, matching_donors, admin_users):
    """High-priority emergency notifications to donors + admins."""
    donor_list = list(matching_donors)  # evaluate queryset once
    donor_count = len(donor_list)

    for donor in donor_list:
        _notify(
            donor.user,
            'emergency_alert',
            f'🚨 EMERGENCY — {sos_request.blood_group} Needed!',
            f'URGENT: {sos_request.patient_name or "A patient"} needs {sos_request.blood_group} '
            f'blood immediately at {sos_request.hospital_name}.',
            priority='emergency',
            url=f'/emergency/detail/{sos_request.sos_id}/',
            obj_id=sos_request.pk,
        )

    for admin in admin_users:
        _notify(
            admin,
            'admin_alert',
            '🚨 Emergency SOS Created',
            f'New emergency SOS: {sos_request.blood_group} at {sos_request.hospital_name}. '
            f'Notified {donor_count} donors.',
            priority='emergency',
            url='/bl-admin/dashboard/',
            obj_id=sos_request.pk,
        )


# ── INVENTORY ───────────────────────────────────────────────────────────
def notify_inventory_low(bloodbank_profile, blood_group, units_left):
    _notify(
        bloodbank_profile.user,
        'inventory_low',
        f'⚠️ Low Stock — {blood_group}',
        f'Your {blood_group} inventory is critically low ({units_left} units remaining).',
        priority='high',
        url='/bloodbank/inventory/',
    )