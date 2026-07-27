from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q
from django.utils import timezone

from accounts.models import User
from donor.models import DonorProfile, DonationRecord
from hospital.models import HospitalProfile, BloodRequest
from emergency.models import SOSRequest
from .models import SystemLog, SystemSettings
from core.models import ContactMessage

def admin_required(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('accounts:login')
        if not (request.user.is_staff or request.user.role == 'admin'):
            messages.error(request, 'Access denied. Admin only.')
            return redirect('core:home')
        return view_func(request, *args, **kwargs)
    wrapper.__name__ = view_func.__name__
    return wrapper


@admin_required
def admin_dashboard(request):
    total_users       = User.objects.count()
    total_donors      = DonorProfile.objects.count()
    total_hospitals   = HospitalProfile.objects.count()
    total_donations   = DonationRecord.objects.count()
    active_sos        = SOSRequest.objects.filter(status='active').count()
    # BUG-05 FIX — HospitalProfile uses 'status' not 'is_verified'
    pending_hospitals = HospitalProfile.objects.filter(status='pending').count()
    unverified_users  = User.objects.filter(is_active=False).count()

    recent_users = User.objects.order_by('-date_joined')[:5]
    recent_sos   = SOSRequest.objects.order_by('-created_at')[:5]
    recent_logs  = SystemLog.objects.order_by('-created_at')[:8]

    context = {
        'total_users'      : total_users,
        'total_donors'     : total_donors,
        'total_hospitals'  : total_hospitals,
        'total_donations'  : total_donations,
        'active_sos'       : active_sos,
        'pending_hospitals': pending_hospitals,
        'unverified_users' : unverified_users,
        'recent_users'     : recent_users,
        'recent_sos'       : recent_sos,
        'recent_logs'      : recent_logs,
    }
    return render(request, 'bl_admin/dashboard.html', context)


@admin_required
def all_users(request):
    search          = request.GET.get('search', '')
    role_filter     = request.GET.get('role', '')
    verified_filter = request.GET.get('verified', '')

    users = User.objects.all()

    # BUG-12 FIX — use Q objects instead of | on filtered querysets
    if search:
        users = users.filter(
            Q(username__icontains=search) |
            Q(email__icontains=search)    |
            Q(first_name__icontains=search)
        )
    if role_filter:
        users = users.filter(role=role_filter)
    if verified_filter == 'yes':
        users = users.filter(is_verified=True)
    elif verified_filter == 'no':
        users = users.filter(is_verified=False)

    users = users.order_by('-date_joined')

    context = {
        'users'          : users,
        'search'         : search,
        'role_filter'    : role_filter,
        'verified_filter': verified_filter,
        'total'          : users.count(),
    }
    return render(request, 'bl_admin/users.html', context)


@admin_required
def all_hospitals(request):
    search          = request.GET.get('search', '')
    status_filter   = request.GET.get('status', '')     # BUG-05 FIX — was 'verified'
    district_filter = request.GET.get('district', '')

    hospitals = HospitalProfile.objects.all()

    if search:
        hospitals = hospitals.filter(hospital_name__icontains=search)

    # BUG-05 FIX — filter by status field, not is_verified
    if status_filter:
        hospitals = hospitals.filter(status=status_filter)

    if district_filter:
        hospitals = hospitals.filter(district=district_filter)

    hospitals = hospitals.order_by('-created_at')

    kerala_districts = [
        'thiruvananthapuram', 'kollam', 'pathanamthitta', 'alappuzha',
        'kottayam', 'idukki', 'ernakulam', 'thrissur', 'palakkad',
        'malappuram', 'kozhikode', 'wayanad', 'kannur', 'kasaragod'
    ]

    context = {
        'hospitals'      : hospitals,
        'search'         : search,
        'status_filter'  : status_filter,
        'district_filter': district_filter,
        'kerala_districts': kerala_districts,
        'total'          : hospitals.count(),
    }
    return render(request, 'bl_admin/hospitals.html', context)


@admin_required
def user_detail(request, user_id):
    user             = get_object_or_404(User, id=user_id)
    donor_profile    = None
    hospital_profile = None

    try:
        donor_profile = user.donor_profile
    except Exception:
        pass

    try:
        hospital_profile = user.hospital_profile
    except Exception:
        pass

    context = {
        'profile_user'    : user,
        'donor_profile'   : donor_profile,
        'hospital_profile': hospital_profile,
    }
    return render(request, 'bl_admin/user_detail.html', context)


@admin_required
def approve_user(request, user_id):
    user = get_object_or_404(User, id=user_id)
    user.is_verified = True
    user.save()

    # BUG-05 FIX — HospitalProfile uses status='active', not is_verified
    try:
        user.hospital_profile.status = 'active'
        user.hospital_profile.save()
    except Exception:
        pass

    # Also activate blood bank if applicable
    try:
        user.bloodbank_profile.status = 'active'
        user.bloodbank_profile.save()
    except Exception:
        pass

    SystemLog.objects.create(
        action       = 'user_approved',
        performed_by = request.user,
        description  = f'Approved user: {user.username} ({user.role})'
    )
    messages.success(request, f'✅ {user.username} approved successfully!')
    return redirect('bl_admin:user_detail', user_id=user_id)


@admin_required
def reject_user(request, user_id):
    user = get_object_or_404(User, id=user_id)
    user.is_verified = False
    user.is_active   = False
    user.save()

    # Also suspend hospital/bloodbank if applicable
    try:
        user.hospital_profile.status = 'suspended'
        user.hospital_profile.save()
    except Exception:
        pass
    try:
        user.bloodbank_profile.status = 'suspended'
        user.bloodbank_profile.save()
    except Exception:
        pass

    SystemLog.objects.create(
        action       = 'user_rejected',
        performed_by = request.user,
        description  = f'Rejected user: {user.username} ({user.role})'
    )
    messages.error(request, f'❌ {user.username} rejected.')
    return redirect('bl_admin:users')


@admin_required
def system_settings(request):
    config = SystemSettings.load()

    if request.method == 'POST':
        config.platform_name     = request.POST.get('platform_name', config.platform_name).strip()
        config.emergency_hotline = request.POST.get('emergency_hotline', '').strip()
        config.platform_tagline  = request.POST.get('platform_tagline', '').strip()

        config.smtp_host  = request.POST.get('smtp_host', '').strip()
        smtp_port_raw      = request.POST.get('smtp_port', '').strip()
        config.smtp_port   = int(smtp_port_raw) if smtp_port_raw.isdigit() else None
        config.from_email  = request.POST.get('from_email', '').strip()
        # Email password intentionally NOT read/saved — secrets stay out of the DB.

        config.notify_sos_email             = bool(request.POST.get('notify_sos_email'))
        config.notify_critical_sms          = bool(request.POST.get('notify_critical_sms'))
        config.notify_donor_eligibility     = bool(request.POST.get('notify_donor_eligibility'))
        config.notify_hospital_verification = bool(request.POST.get('notify_hospital_verification'))

        config.save()

        SystemLog.objects.create(
            action='system',
            performed_by=request.user,
            description=f'System settings updated by {request.user.username}.',
        )

        messages.success(request, 'Settings saved successfully!')
        return redirect('bl_admin:settings')

    context = {
        'config'              : config,
        'total_users'         : User.objects.count(),
        'total_logs'          : SystemLog.objects.count(),
        'notification_labels' : [
            'Email notifications for SOS',
            'SMS alerts for critical requests',
            'Donor eligibility reminders',
            'Hospital verification alerts',
        ]
    }
    return render(request, 'bl_admin/settings.html', context)


@admin_required
def contact_messages(request):
    status_filter = request.GET.get('status', '')

    msgs = ContactMessage.objects.all()
    if status_filter:
        msgs = msgs.filter(status=status_filter)

    context = {
        'messages_list': msgs,
        'status_filter': status_filter,
        'new_count'    : ContactMessage.objects.filter(status='new').count(),
        'total'        : ContactMessage.objects.count(),
    }
    return render(request, 'bl_admin/contact_messages.html', context)


@admin_required
def update_message_status(request, message_id):
    msg = get_object_or_404(ContactMessage, id=message_id)
    new_status = request.POST.get('status')

    if new_status in dict(ContactMessage.STATUS_CHOICES):
        msg.status = new_status
        msg.save(update_fields=['status'])
        SystemLog.objects.create(
            action='system',
            performed_by=request.user,
            description=f'Contact message #{msg.id} marked as {new_status} by {request.user.username}.',
        )
        messages.success(request, 'Message status updated.')

    return redirect('bl_admin:contact_messages')