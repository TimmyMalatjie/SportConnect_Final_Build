import logging

from django.contrib.contenttypes.models import ContentType

from .models import AuditLogEntry

logger = logging.getLogger("sportconnect.privacy")


def record_audit_event(actor, action, target=None, metadata=None):
    """Write an AuditLogEntry. Used for health access and admin overrides."""
    content_type = None
    object_id = None
    if target is not None:
        content_type = ContentType.objects.get_for_model(target)
        object_id = target.pk
    entry = AuditLogEntry.objects.create(
        actor=actor,
        action=action,
        content_type=content_type,
        object_id=object_id,
        metadata=metadata or {},
    )
    logger.info("audit: %s by %s on %s", action, actor, target)
    return entry


def notify_user(user, kind, title, body="", actor=None, url="", content_object=None):
    """Call the notifications app's send_notification."""
    from notifications.services import send_notification

    return send_notification(
        user,
        kind,
        title,
        body=body,
        actor=actor,
        url=url,
        content_object=content_object,
    )


def cleanup_privacy_data(audit_days=365):
    """Expire ready data exports past expiry and purge old audit log entries."""
    from datetime import timedelta

    from django.utils import timezone

    from .models import AuditLogEntry, DataExportRequest

    now = timezone.now()
    expired = DataExportRequest.objects.filter(
        status=DataExportRequest.Status.READY,
        expires_at__lt=now,
    ).select_related("file")

    expired_count = 0
    for export_request in expired:
        asset = export_request.file
        export_request.status = DataExportRequest.Status.EXPIRED
        export_request.file = None
        export_request.save(update_fields=["status", "file", "updated_at"])
        if asset is not None:
            try:
                asset.file.delete(save=False)
            except Exception:
                pass
            asset.delete()
        expired_count += 1

    audit_cutoff = now - timedelta(days=audit_days)
    audit_deleted, _ = AuditLogEntry.objects.filter(
        created_at__lt=audit_cutoff
    ).delete()

    logger.info(
        "privacy cleanup: %s exports expired, %s audit entries deleted",
        expired_count,
        audit_deleted,
    )
    return {"exports_expired": expired_count, "audit_deleted": audit_deleted}
