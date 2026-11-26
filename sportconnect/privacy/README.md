Owns privacy settings, consent, legal acceptance, POPIA data requests and the
audit trail: PrivacySetting, ConsentRecord, ParentalConsent, LegalDocument,
LegalAcceptance, DataExportRequest, DataDeletionRequest and AuditLogEntry.
Reads from accounts.User and media.MediaAsset. Other apps must call
services.record_audit_event for health access and admin overrides, and
services.notify_user for privacy-related notifications.
