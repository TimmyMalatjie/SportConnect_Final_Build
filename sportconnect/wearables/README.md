Owns wearable device connections and imported data: WearableConnection,
WearableSyncRun, WearableWebhookEvent, ImportedActivity, DailyActivitySummary,
SleepRecord, RecoveryMetric and NutritionLogEntry. External services use the
provider/external_id/last_synced_at trio; providers live in providers/ as
BaseWearableClient subclasses configured via SPORTCONNECT_<PROVIDER>_*
settings. Reads from accounts.User.