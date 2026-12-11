# Link project revenue confirmations to their source contract.

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('core', '0106_oee_record_audit_fields'),
    ]

    operations = [
        migrations.AddField(
            model_name='projectrevenueconfirm',
            name='contract',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='revenue_confirms',
                to='core.projectsalescontract',
                verbose_name='收入确认合同',
            ),
        ),
    ]
