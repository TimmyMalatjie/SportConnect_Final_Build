from django.db import migrations
from django.utils import timezone


DOCUMENTS = [
    (
        "terms-of-service",
        "Terms of Service",
        "SportConnect is a sports community platform. By using the service you agree to these terms. "
        "You are responsible for the content you post, for keeping your account secure, and for "
        "complying with applicable law. We may suspend or terminate accounts that violate these terms "
        "or our community guidelines. Features may change over time; continued use constitutes "
        "acceptance of updates.",
    ),
    (
        "privacy-policy",
        "Privacy Policy",
        "SportConnect collects the information needed to run the platform: account details, content "
        "you post, and usage analytics. Personal data is processed in line with POPIA. You can "
        "request a copy of your data or ask for deletion through the privacy dashboard. We never "
        "sell your personal information. Data is retained only as long as needed for the purposes "
        "described here.",
    ),
    (
        "support",
        "Support",
        "Need help? Contact the SportConnect support team through the support channels listed on "
        "this page. For account or safety issues, use the Safety Center. For billing questions, "
        "refer to your payment history in your account.",
    ),
]


def seed_documents(apps, schema_editor):
    LegalDocument = apps.get_model("privacy", "LegalDocument")
    now = timezone.now()
    for slug, title, body in DOCUMENTS:
        LegalDocument.objects.get_or_create(
            slug=slug,
            defaults={
                "title": title,
                "version": "1.0",
                "body": body,
                "published_at": now,
            },
        )


def unseed_documents(apps, schema_editor):
    LegalDocument = apps.get_model("privacy", "LegalDocument")
    LegalDocument.objects.filter(slug__in=[d[0] for d in DOCUMENTS]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("privacy", "0003_privacysetting_content_visibility_categories_and_more"),
    ]

    operations = [
        migrations.RunPython(seed_documents, unseed_documents),
    ]
