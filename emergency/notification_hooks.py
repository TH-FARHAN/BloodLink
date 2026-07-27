from donor.models import DonorProfile
from notifications import services as notif


def on_sos_created(sos_request):
    """
    Call this after a new SOSRequest is saved.
    Notifies matching donors + all admins.
    """
    blood_group = sos_request.blood_group

    matching_donors = DonorProfile.objects.filter(
    user__blood_group=blood_group,
    availability_status='available',
    is_eligible=True,
    ).select_related('user')

    from accounts.models import User
    admin_users = list(User.objects.filter(is_staff=True))

    notif.notify_emergency_sos(sos_request, list(matching_donors), admin_users)

    return matching_donors.count()
