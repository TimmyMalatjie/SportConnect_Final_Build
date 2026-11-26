from .models import VerificationRequest


def submit_verification_request(user, kind):
    return VerificationRequest.objects.create(user=user, kind=kind)


def approve_request(request_obj, reviewer):
    """Approve a verification request (verified ticks are only set here)."""
    request_obj.approve(reviewer)
    if request_obj.kind == request_obj.Kind.COMPETITION_RESULT:
        from athletes.models import PersonalRecord

        chip_id = ""
        if isinstance(request_obj.timing_chip_data, dict):
            chip_id = str(
                request_obj.timing_chip_data.get("chip_id")
                or request_obj.timing_chip_data.get("timing_chip_id")
                or ""
            )
        records = PersonalRecord.objects.filter(profile__user=request_obj.user)
        if request_obj.official_result_url:
            records = records.filter(
                official_result_url=request_obj.official_result_url
            )
        elif chip_id:
            records = records.filter(timing_chip_id=chip_id)
        records.update(is_verified=True)
    from gamification.services import award_points
    from notifications.services import send_notification

    award_points(
        request_obj.user, 50, "Verification approved", source=request_obj
    )
    send_notification(
        request_obj.user,
        "achievement",
        "Verification approved",
        body="Your verification request was approved. +50 points.",
        content_object=request_obj,
    )
    return request_obj


def reject_request(request_obj, reviewer, note=""):
    request_obj.reject(reviewer, note=note)
    return request_obj
