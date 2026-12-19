from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("spaces", "0008_space_rejection_reason")]

    # Keep all physical tables and foreign keys for the payments app.
    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.DeleteModel(name="RefundRequest"),
                migrations.DeleteModel(name="PaymentAttempt"),
                migrations.DeleteModel(name="Payment"),
            ],
        ),
    ]
