Owns group challenges and team competitions: Challenge, ChallengeTeam,
ChallengeParticipation, ChallengeEntry and ChallengeFundraiser. Challenge
standings are computed from ChallengeParticipation/ChallengeEntry - there is
no second leaderboard table (gamification.Leaderboard is the only ranking
owner). Reads from accounts.User, teams.Team and organizations.Organization.
