import uuid

from django.db import migrations, models


def populate_public_ids(apps, schema_editor):
    verification_document = apps.get_model("verification", "VerificationDocument")
    for document in verification_document.objects.filter(public_id__isnull=True).iterator():
        document.public_id = uuid.uuid4()
        document.save(update_fields=["public_id"])


class Migration(migrations.Migration):

    dependencies = [
        ("verification", "0002_alter_verificationdocument_file"),
    ]

    operations = [
        migrations.AddField(
            model_name="verificationdocument",
            name="public_id",
            field=models.UUIDField(
                editable=False,
                null=True,
                unique=True,
            ),
        ),
        migrations.RunPython(populate_public_ids, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="verificationdocument",
            name="public_id",
            field=models.UUIDField(
                default=uuid.uuid4,
                editable=False,
                unique=True,
            ),
        ),
    ]
