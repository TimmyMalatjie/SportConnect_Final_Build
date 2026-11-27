# SportConnect_Final_Build

SportConnect is a Django-based platform connecting athletes, coaches, teams, and sports organisations. It includes user accounts, athlete profiles, bookings, coaching, challenges, events, payments, media, notifications, wearables, and more.

## Getting Started

### Prerequisites
- Python 3.10+
- pip & virtualenv (or venv)

### Installation

```bash
# Clone the repository
git clone https://github.com/TimmyMalatjie/SportConnect_Final_Build.git
cd SportConnect_Final_Build

# Create and activate a virtual environment
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Copy the environment template and fill in your values
cp sportconnect/.env.example sportconnect/.env
# Edit sportconnect/.env with your SECRET_KEY, database, and third-party keys

# Apply migrations
cd sportconnect
python manage.py migrate

# Create a superuser
python manage.py createsuperuser

# Run the development server
python manage.py runserver
```

## Project Structure

```
SportConnect_Final_Build/
├── sportconnect/          # Django project source
│   ├── accounts/          # Authentication & social login
│   ├── athletes/          # Athlete profiles, goals, performance metrics
│   ├── api/               # API layer & JWT
│   ├── bookings/          # Facility/session bookings
│   ├── challenges/        # Fitness challenges & participation
│   ├── coaching/          # Coach assignments & plans
│   ├── communities/       # Sports communities & clubs
│   ├── connections/       # Social connections between users
│   ├── core/              # Core settings & constants
│   ├── discovery/         # Discovery & search
│   ├── education/         # Learning resources
│   ├── events/            # Sports events & fixtures
│   ├── gamification/      # Badges, points, leaderboards
│   ├── health/            # Medical profiles, injuries, medications
│   ├── jobs/              # Job listings
│   ├── locations/         # Venues & weather snapshots
│   ├── marketing/         # Campaigns & promos
│   ├── media/             # Media processing & streams
│   ├── moderation/        # Content moderation & reports
│   ├── music/             # Playlists & moods
│   ├── notifications/     # Push, email & FCM notifications
│   ├── organizations/     # Sports organisations
│   ├── payments/          & Payment methods & transactions
│   ├── posts/             # Social posts
│   ├── privacy/           # Privacy settings & consent
│   ├── profiles/          # User profiles
│   ├── recruitment/       # Team recruitment
│   ├── releases/          # Release management
│   ├── reputation/        # Ratings & reviews
│   ├── shop/              # Merchandise store
│   ├── taxonomy/          # Categories & tags
│   ├── teams/             # Teams & team documents
│   ├── training/          # Workouts, exercises, sessions
│   ├── verification/      # Identity & document verification
│   ├── videos/            # Livestreams & video assets
│   ├── wearables/         # Wearable device metrics
│   ├── manage.py
│   └── .env.example       # Copy to .env and configure
├── .github/               # CI/CD & issue templates
├── .vscode/               # Editor settings
├── .devin/
├── README.md
├── LICENSE
└── .gitignore
```

## Environment Variables

Copy `sportconnect/.env.example` to `sportconnect/.env` and populate the required values. The `.env` file is **never committed** to version control.

Key variables:
- `SPORTCONNECT_SECRET_KEY` — Django secret key
- `SPORTCONNECT_DEBUG` — Debug mode (1/0)
- `DATABASE_URL` — Database connection string
- `SPORTCONNECT_S3_BUCKET` / `AWS_*` — S3 media storage
- `SPORTCONNECT_PUSH_PROVIDER` — Push notification provider

## Deployment

See [`sportconnect/DEPLOYMENT.md`](sportconnect/DEPLOYMENT.md) for production deployment instructions (S3 backend, read replicas, private media).

## License

This project is licensed under the [MIT License](LICENSE).

## Contributing

Contributions are welcome! Please open an issue or pull request on GitHub.
