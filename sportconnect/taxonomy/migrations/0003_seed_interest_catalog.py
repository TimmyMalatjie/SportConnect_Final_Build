from django.db import migrations
from django.utils.text import slugify


SPORTS = [
    "Running",
    "Trail Running",
    "Road Running",
    "Track and Field",
    "Cross Country",
    "Athletics",
    "Marathon",
    "Ultra Running",
    "Cycling",
    "Road Cycling",
    "Mountain Biking",
    "BMX",
    "Track Cycling",
    "Swimming",
    "Open Water Swimming",
    "Triathlon",
    "Duathlon",
    "Rowing",
    "Canoeing",
    "Kayaking",
    "Surfing",
    "Tennis",
    "Badminton",
    "Squash",
    "Basketball",
    "Football",
    "Rugby",
    "Cricket",
    "Volleyball",
    "Netball",
    "Hockey",
    "Golf",
    "Boxing",
    "Kickboxing",
    "Martial Arts",
    "Wrestling",
    "Weightlifting",
    "Powerlifting",
    "Bodybuilding",
    "CrossFit",
    "Functional Fitness",
    "Gymnastics",
    "Climbing",
    "Hiking",
    "Yoga",
    "Pilates",
    "Dance",
    "Skateboarding",
    "Obstacle Course Racing",
    "Adaptive Sports",
]


INTERESTS = {
    "sport": [
        "Running",
        "Cycling",
        "Swimming",
        "Athletics",
        "Triathlon",
        "Yoga",
        "Strength Training",
    ],
    "fitness_goal": [
        "Weight Loss",
        "Muscle Gain",
        "Endurance",
        "Speed",
        "Flexibility",
        "Mobility",
        "Injury Prevention",
        "General Fitness",
        "Competition Preparation",
    ],
    "training_method": [
        "HIIT",
        "Strength Training",
        "Zone 2 Training",
        "Interval Training",
        "Tempo Training",
        "Long-Distance Training",
        "Cross-Training",
        "Functional Training",
        "Calisthenics",
        "Periodization",
    ],
    "dietary_preference": [
        "Vegan Athlete",
        "Vegetarian Athlete",
        "Keto",
        "Carb Cycling",
        "Sports Nutrition",
        "Nutrition",
        "Plant-Based Diet",
        "Hydration",
    ],
    "special_interest": [
        "Trail Running",
        "Obstacle Racing",
        "Ultra-Endurance",
        "Marathon Training",
        "Recovery",
        "Race Preparation",
        "Adaptive Fitness",
        "Local Events",
    ],
}


def seed_catalog(apps, schema_editor):
    Sport = apps.get_model("taxonomy", "Sport")
    Interest = apps.get_model("taxonomy", "Interest")
    database = schema_editor.connection.alias

    for name in SPORTS:
        Sport.objects.using(database).update_or_create(
            name=name,
            defaults={"slug": slugify(name)},
        )

    for category, names in INTERESTS.items():
        for name in names:
            Interest.objects.using(database).update_or_create(
                name=name,
                defaults={"slug": slugify(name), "category": category},
            )


class Migration(migrations.Migration):
    dependencies = [
        ("taxonomy", "0002_remove_userinterest_uniq_userinterest_user_interest_sport_and_more"),
    ]

    operations = [
        migrations.RunPython(seed_catalog, migrations.RunPython.noop),
    ]
