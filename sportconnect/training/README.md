Owns the exercise library, training plans and logged workouts:
Exercise, TrainingPlan, TrainingPhase, PlannedSession, WorkoutSession,
WorkoutEntry and WorkoutPartner. Reads from profiles.Profile, taxonomy.Sport,
media.MediaAsset and accounts.User. A "session" here is only ever a training
occurrence; bookings are a different concept owned by bookings.
