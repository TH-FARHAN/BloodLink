import logging
from datetime import timedelta
import time, requests

from django.contrib.auth import login, logout, get_user_model
from django.contrib import messages
from django.core.cache import cache
from django.core.mail import send_mail
from django.conf import settings
from django.shortcuts import render, redirect
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods
from .forms import BloodLinkLoginForm, BloodLinkRegisterForm
from .models import PasswordResetOTP
from django.views.decorators.cache import never_cache
from django.views.decorators.cache import cache_control
from django.contrib.auth.decorators import login_required
User = get_user_model()
logger = logging.getLogger('bloodlink.accounts')

BLOOD_GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']

# ─── Security constants ──────────────────────────────────────────────────────
MAX_FAILED_ATTEMPTS = 5        # lockout after this many failures
LOCKOUT_SECONDS     = 15 * 60  # 15-minute lockout window
CACHE_FAIL_PREFIX   = 'bl_login_fail:'
CACHE_LOCK_PREFIX   = 'bl_login_lock:'


def _get_client_ip(request):
    """Return the real client IP, respecting X-Forwarded-For from proxy."""
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    if xff:
        return xff.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR', '0.0.0.0')


def _cache_key_fail(identifier):
    return f"{CACHE_FAIL_PREFIX}{identifier}"


def _cache_key_lock(identifier):
    return f"{CACHE_LOCK_PREFIX}{identifier}"


def _is_locked(identifier):
    lock_until = cache.get(_cache_key_lock(identifier))
    if not lock_until:
        return False
    return time.time() < lock_until

def _record_failure(identifier):
    """Increment failure count; lock account after MAX_FAILED_ATTEMPTS."""
    key = _cache_key_fail(identifier)
    fails = cache.get(key, 0) + 1
    cache.set(key, fails, LOCKOUT_SECONDS)
    if fails >= MAX_FAILED_ATTEMPTS:
        lock_until = time.time() + LOCKOUT_SECONDS
        cache.set(_cache_key_lock(identifier), lock_until, LOCKOUT_SECONDS)
    return fails


def _clear_failures(identifier):
    cache.delete(_cache_key_fail(identifier))
    cache.delete(_cache_key_lock(identifier))


def _remaining_lockout(identifier):
    """Return remaining lockout seconds (approximate)."""
    lock_until = cache.get(_cache_key_lock(identifier))
    if not lock_until:
        return 0
    remaining = lock_until - time.time()
    return max(0, int(remaining))


# ─── Role-based redirect helpers ─────────────────────────────────────────────

def _safe_next(request):
    """
    Returns the ?next=/next= redirect target if present and safe (points to
    our own site, not some other domain — avoids open-redirect exploits).
    Checked on both GET (query string) and POST (hidden form field), since
    a GET ?next= is lost once the form is submitted unless the template
    also carries it as a hidden input.
    """
    next_url = request.POST.get('next') or request.GET.get('next')
    if next_url and url_has_allowed_host_and_scheme(
        url=next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return next_url
    return None


def redirect_by_role(user):
    """
    ADMIN REDIRECT LOGIC:
    If the user is a superuser or has is_staff=True they are sent
    directly to the Django /admin/ panel.  All other roles land on
    their own dashboards.
    """
    if user.is_superuser or user.is_staff:
        return '/admin/'                         # ← Django admin panel
    role = getattr(user, 'role', None)
    if role == 'donor':
        return 'donor:dashboard'
    elif role == 'hospital':
        return 'hospital:dashboard'
    elif role == 'blood_bank':
        return 'bloodbank:dashboard'
    return 'core:home'


def _do_redirect(user):
    """Return an HttpResponseRedirect for the user's role.
    redirect() already handles both an absolute path ('/admin/') and a
    named URL ('core:home') on its own — no need to branch on it."""
    return redirect(redirect_by_role(user))


def redirect_after_register(user):
    role = getattr(user, 'role', None)
    if role == 'donor':
        return redirect('donor:dashboard')
    elif role == 'hospital':
        return redirect('hospital:dashboard')
    elif role == 'blood_bank':
        return redirect('bloodbank:dashboard')
    return redirect('core:home')


# ─── LOGIN ────────────────────────────────────────────────────────────────────

@require_http_methods(['GET', 'POST'])
@never_cache
@cache_control(no_cache=True, must_revalidate=True, no_store=True)
def login_view(request):
    # Already authenticated? Send them home (or back to where they came from).
    if request.user.is_authenticated:
        next_url = _safe_next(request)
        if next_url:
            return redirect(next_url)
        return _do_redirect(request.user)
    client_ip = _get_client_ip(request)
    context   = {'form': BloodLinkLoginForm(), 'next': request.GET.get('next', '')}
    if request.method == 'POST':
        username = request.POST.get('username', '').strip().lower()
        # ── Lockout check (by username + IP) ──
        if _is_locked(username) or _is_locked(client_ip):
            remaining = max(
                _remaining_lockout(username),
                _remaining_lockout(client_ip)
            )
            mins = max(1, remaining // 60)
            context['locked']    = True
            context['lock_mins'] = mins
            return render(request, 'accounts/login.html', context)
        form = BloodLinkLoginForm(request, data=request.POST)
        context['form'] = form
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            
            _clear_failures(username)
            _clear_failures(client_ip)
            logger.info(
                'LOGIN_SUCCESS user=%s ip=%s staff=%s superuser=%s',
                user.username, client_ip, user.is_staff, user.is_superuser
            )
            messages.success(
                request,
                f'Welcome back, {user.first_name or user.username}! 👋'
            )
            # ── Respect a safe ?next= first (e.g. returning to Facilities
            #    after clicking Directions/Call as a guest) — takes priority
            #    over the default role/admin redirect. ──
            next_url = _safe_next(request)
            if next_url:
                return redirect(next_url)
            # ── ADMIN REDIRECT ──
            if user.is_superuser or user.is_staff:
                messages.info(request, '🔑 Redirecting to Admin Panel…')
                return redirect('/admin/')
            return _do_redirect(user)
        else:
            # Record failure for both username and IP
            fail_count = _record_failure(username)
            _record_failure(client_ip)
            remaining_attempts = MAX_FAILED_ATTEMPTS - fail_count
            logger.warning(
                'LOGIN_FAIL user=%s ip=%s attempts=%s',
                username, client_ip, fail_count
            )
            if remaining_attempts > 0:
                context['remaining'] = remaining_attempts
            else:
                remaining_lockout_secs = max(
                    _remaining_lockout(username),
                    _remaining_lockout(client_ip)
                )
                context['locked']    = True
                context['lock_mins'] = max(1, remaining_lockout_secs // 60)
    return render(request, 'accounts/login.html', context)
# ─── REGISTER ─────────────────────────────────────────────────────────────────

def register_view(request):
    if request.user.is_authenticated:
        next_url = _safe_next(request)
        if next_url:
            return redirect(next_url)
        return _do_redirect(request.user)
    form = BloodLinkRegisterForm(request.POST or None)
    next_value = request.POST.get('next', '') if request.method == 'POST' else request.GET.get('next', '')
    if request.method == 'POST':
        # ── Verify reCAPTCHA ──
        token    = request.POST.get('g-recaptcha-response', '')
        response = requests.post('https://www.google.com/recaptcha/api/siteverify', data={
            'secret'  : settings.RECAPTCHA_PRIVATE_KEY,
            'response': token,
        })
        if not response.json().get('success'):
            messages.error(request, 'Captcha verification failed. Please try again.')
            selected_role = request.POST.get('role', 'donor')
            return render(request, 'accounts/register.html', {
                'form'         : form,
                'blood_groups' : BLOOD_GROUPS,
                'selected_role': selected_role,
                'next'         : next_value,
            })
        if form.is_valid():
            user = form.save()

            # ── Auto-create HospitalProfile so hospital users NEVER see the
            #    register form again — all data was already collected at signup ──
            if user.role == 'hospital':
                from hospital.models import HospitalProfile
                HospitalProfile.objects.get_or_create(
                    user=user,
                    defaults={
                        'hospital_name'      : request.POST.get('organisation_name', '').strip(),
                        'registration_number': request.POST.get('license_number', '').strip(),
                        'district'           : request.POST.get('district', '').strip(),
                        'phone'              : request.POST.get('phone', user.phone).strip(),
                        'email'              : user.email,
                        'status'             : 'active',
                    }
                )

            # ── Auto-create BloodBankProfile same way ──
            elif user.role == 'blood_bank':
                from bloodbank.models import BloodBankProfile
                BloodBankProfile.objects.get_or_create(
                    user=user,
                    defaults={
                        'bank_name'    : request.POST.get('organisation_name', '').strip(),
                        'license_number': request.POST.get('license_number', '').strip(),
                        'district'     : request.POST.get('district', '').strip(),
                        'phone'        : request.POST.get('phone', user.phone).strip(),
                        'email'        : user.email,
                        'status'       : 'active',
                    }
                )

            login(request, user)
            logger.info('REGISTER_SUCCESS user=%s role=%s', user.username, user.role)
            messages.success(
                request,
                f'Welcome to BloodLink, {user.first_name or user.username}! 🩸'
            )
            # ── Respect a safe ?next= first (e.g. a guest who registered
            #    from the Facilities "New here? Register" prompt) ──
            next_url = _safe_next(request)
            if next_url:
                return redirect(next_url)
            return redirect_after_register(user)
        else:
            messages.error(request, 'Please fix the errors below.')

    # FIX — preserve the selected role so the tab doesn't reset to donor on error
    selected_role = request.POST.get('role', 'donor') if request.method == 'POST' else 'donor'

    return render(request, 'accounts/register.html', {
        'form'         : form,
        'blood_groups' : BLOOD_GROUPS,
        'selected_role': selected_role,
        'next'         : next_value,
    })


# ─── LOGOUT ───────────────────────────────────────────────────────────────────

def logout_view(request):
    username = request.user.username if request.user.is_authenticated else 'anonymous'
    logout(request)
    logger.info('LOGOUT user=%s', username)
    messages.info(request, 'You have been logged out. See you soon! 👋')
    return redirect('core:home')


# ─── FORGOT PASSWORD (Step 1 — Email) ────────────────────────────────────────

def forgot_password_view(request):
    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()

        if not email:
            messages.error(request, 'Please enter your email address.')
            return render(request, 'accounts/forgot_password.html')

        # Always show same message — prevents email enumeration attacks
        success_msg = 'If this email is registered, an OTP has been sent.'

        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            messages.success(request, success_msg)
            return render(request, 'accounts/forgot_password.html')

        # Invalidate previous OTPs
        PasswordResetOTP.objects.filter(user=user, is_used=False).update(is_used=True)

        otp_code = PasswordResetOTP.generate_otp()
        PasswordResetOTP.objects.create(user=user, otp=otp_code)

        try:
            _send_otp_email(user, otp_code)
        except Exception as e:
            logger.error(f'OTP email failed to send for user={user.username}: {e}')
            messages.error(
                request,
                'We could not send the OTP email right now. Please try again in a moment.'
            )
            return render(request, 'accounts/forgot_password.html')

        request.session['reset_email'] = user.email
        messages.success(request, success_msg)
        return redirect('accounts:verify_otp')

    return render(request, 'accounts/forgot_password.html')


# ─── VERIFY OTP (Step 2) ──────────────────────────────────────────────────────

def verify_otp_view(request):
    email = request.session.get('reset_email')
    if not email:
        messages.error(request, 'Session expired. Please start again.')
        return redirect('accounts:forgot_password')

    if request.method == 'POST':
        action = request.POST.get('action')

        if action == 'resend':
            try:
                user = User.objects.get(email__iexact=email)
                PasswordResetOTP.objects.filter(user=user, is_used=False).update(is_used=True)
                otp_code = PasswordResetOTP.generate_otp()
                PasswordResetOTP.objects.create(user=user, otp=otp_code)
                _send_otp_email(user, otp_code)
                messages.success(request, 'New OTP sent to your email!')
            except User.DoesNotExist:
                pass
            except Exception as e:
                logger.error(f'Resend OTP email failed for email={email}: {e}')
                messages.error(request, 'Could not resend the OTP right now. Please try again shortly.')
            return redirect('accounts:verify_otp')

        entered_otp = request.POST.get('otp', '').strip()

        if not entered_otp or len(entered_otp) != 6:
            messages.error(request, 'Please enter a valid 6-digit OTP.')
            return render(request, 'accounts/verify_otp.html', {'email': email})

        try:
            user = User.objects.get(email__iexact=email)
        except User.DoesNotExist:
            messages.error(request, 'Something went wrong. Please try again.')
            return redirect('accounts:forgot_password')

        otp_obj = PasswordResetOTP.objects.filter(
            user=user, otp=entered_otp, is_used=False
        ).order_by('-created_at').first()

        if not otp_obj:
            messages.error(request, 'Invalid OTP. Please check and try again.')
            return render(request, 'accounts/verify_otp.html', {'email': email})

        if not otp_obj.is_valid():
            messages.error(request, 'OTP has expired. Please request a new one.')
            return render(request, 'accounts/verify_otp.html', {'email': email})

        otp_obj.is_used = True
        otp_obj.save()
        request.session['reset_verified'] = True
        request.session['reset_user_id']  = user.id
        return redirect('accounts:reset_password')

    return render(request, 'accounts/verify_otp.html', {'email': email})


# ─── RESET PASSWORD (Step 3) ──────────────────────────────────────────────────

def reset_password_view(request):
    if not request.session.get('reset_verified'):
        messages.error(request, 'Please verify your OTP first.')
        return redirect('accounts:forgot_password')

    user_id = request.session.get('reset_user_id')

    if request.method == 'POST':
        password1 = request.POST.get('password1', '')
        password2 = request.POST.get('password2', '')

        if len(password1) < 8:
            messages.error(request, 'Password must be at least 8 characters.')
            return render(request, 'accounts/reset_password.html')

        if password1 != password2:
            messages.error(request, 'Passwords do not match.')
            return render(request, 'accounts/reset_password.html')

        try:
            user = User.objects.get(id=user_id)
            user.set_password(password1)
            user.save()

            # Clean session
            for key in ('reset_verified', 'reset_user_id', 'reset_email'):
                request.session.pop(key, None)

            logger.info('PASSWORD_RESET_SUCCESS user=%s', user.username)
            messages.success(request, '✅ Password changed successfully! Please login.')
            return redirect('accounts:reset_done')

        except User.DoesNotExist:
            messages.error(request, 'Something went wrong. Please try again.')
            return redirect('accounts:forgot_password')

    return render(request, 'accounts/reset_password.html')


# ─── RESET DONE (Step 4) ──────────────────────────────────────────────────────

def reset_done_view(request):
    return render(request, 'accounts/reset_done.html')



# ─── PROFILE ─────────────────────────────────────────────────────────────────

@login_required
def profile_view(request):
    """Render the profile page — read-only view, forms POST to update_profile and change_password."""
    DISTRICTS   = [d[0] for d in [
        ('thiruvananthapuram',), ('kollam',), ('pathanamthitta',), ('alappuzha',),
        ('kottayam',), ('idukki',), ('ernakulam',), ('thrissur',), ('palakkad',),
        ('malappuram',), ('kozhikode',), ('wayanad',), ('kannur',), ('kasaragod',),
    ]]
    BLOOD_GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']
    return render(request, 'accounts/profile.html', {
        'districts'   : DISTRICTS,
        'blood_groups': BLOOD_GROUPS,
    })


@login_required
@require_http_methods(['POST'])
def update_profile_view(request):
    """Handle the 'Personal Information' form on the profile page."""
    user = request.user

    first_name  = request.POST.get('first_name', '').strip()
    last_name   = request.POST.get('last_name',  '').strip()
    email       = request.POST.get('email',      '').strip().lower()
    phone       = request.POST.get('phone',      '').strip()
    district    = request.POST.get('district',   '').strip()
    blood_group = request.POST.get('blood_group','').strip()

    # Basic validation
    if not email:
        messages.error(request, 'Email is required.')
        return redirect('accounts:profile')

    # Block email change if another account already uses it
    if User.objects.filter(email__iexact=email).exclude(pk=user.pk).exists():
        messages.error(request, 'That email address is already in use by another account.')
        return redirect('accounts:profile')

    user.first_name = first_name
    user.last_name  = last_name
    user.email      = email
    user.phone      = phone
    user.district   = district

    # Only update blood_group for donor accounts
    if user.role == 'donor' and blood_group:
        user.blood_group = blood_group

    user.save()

    logger.info('PROFILE_UPDATE user=%s', user.username)
    messages.success(request, 'Profile updated successfully! ✅')
    return redirect('accounts:profile')


@login_required
@require_http_methods(['POST'])
def change_password_view(request):
    """Handle the 'Change Password' form on the profile page."""
    user         = request.user
    old_password = request.POST.get('old_password',  '')
    new_password1 = request.POST.get('new_password1', '')
    new_password2 = request.POST.get('new_password2', '')

    if not user.check_password(old_password):
        messages.error(request, 'Current password is incorrect.')
        return redirect('accounts:profile')

    if len(new_password1) < 8:
        messages.error(request, 'New password must be at least 8 characters.')
        return redirect('accounts:profile')

    if new_password1 != new_password2:
        messages.error(request, 'New passwords do not match.')
        return redirect('accounts:profile')

    user.set_password(new_password1)
    user.save()

    # Keep the user logged in after password change
    from django.contrib.auth import update_session_auth_hash
    update_session_auth_hash(request, user)

    logger.info('PASSWORD_CHANGE user=%s', user.username)
    messages.success(request, 'Password changed successfully! 🔒')
    return redirect('accounts:profile')


# ─── EMAIL HELPER ─────────────────────────────────────────────────────────────

def _send_otp_email(user, otp_code):
    subject = 'BloodLink — Your Password Reset OTP'
    plain   = (
        f"Hi {user.first_name or user.username},\n\n"
        f"Your OTP is: {otp_code}\n\n"
        f"Valid for 10 minutes. Do not share it.\n\n— BloodLink Team"
    )
    html = f"""<!DOCTYPE html>
<html>
<head><meta charset="UTF-8">
<style>
  body{{font-family:'Segoe UI',sans-serif;background:#0a0f18;margin:0;padding:0}}
  .wrap{{max-width:480px;margin:40px auto;background:#111827;border-radius:20px;
         overflow:hidden;border:1px solid rgba(229,57,53,0.2)}}
  .hdr{{background:linear-gradient(135deg,#c62828,#E53935);padding:32px 40px;text-align:center}}
  .hdr h1{{color:#fff;margin:0;font-size:24px;letter-spacing:-.5px}}
  .hdr p{{color:rgba(255,255,255,0.8);margin:6px 0 0;font-size:13px}}
  .body{{padding:36px 40px}}
  .body p{{color:rgba(255,255,255,0.65);font-size:14px;line-height:1.7;margin:0 0 20px}}
  .otp-box{{background:rgba(229,57,53,0.1);border:2px dashed rgba(229,57,53,0.4);
            border-radius:16px;padding:28px;text-align:center;margin:24px 0}}
  .otp-code{{font-size:44px;font-weight:900;color:#E53935;
             letter-spacing:12px;font-family:'Courier New',monospace}}
  .otp-note{{font-size:12px;color:rgba(255,255,255,0.35);margin-top:10px}}
  .foot{{background:rgba(0,0,0,0.3);padding:20px 40px;text-align:center;
         font-size:11px;color:rgba(255,255,255,0.2)}}
</style></head>
<body>
  <div class="wrap">
    <div class="hdr">
      <h1>Blood<span style="color:#fff">Link</span></h1>
      <p>Password Reset Request</p>
    </div>
    <div class="body">
      <p>Hi <strong style="color:#fff">{user.first_name or user.username}</strong>,</p>
      <p>Use the OTP below to reset your BloodLink password.</p>
      <div class="otp-box">
        <div class="otp-code">{otp_code}</div>
        <div class="otp-note">⏱ Valid for 10 minutes &nbsp;|&nbsp; Do not share this code</div>
      </div>
      <p>If you didn't request this, ignore this email.</p>
    </div>
    <div class="foot">© BloodLink · Kerala's Blood Network</div>
  </div>
</body></html>"""

    send_mail(
        subject=subject,
        message=plain,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        html_message=html,
        fail_silently=False,
    )
