# Archive + budget.wbs

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0077_pm_risk'),
    ]

    operations = [
        migrations.AddField(
            model_name='businessproject',
            name='is_archived',
            field=models.BooleanField(db_index=True, default=False, verbose_name='已归档'),
        ),
        migrations.AddField(
            model_name='businessproject',
            name='archived_at',
            field=models.DateTimeField(blank=True, null=True, verbose_name='归档时间'),
        ),
        migrations.AddField(
            model_name='projectbudgetline',
            name='wbs',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='budget_lines',
                to='core.projectwbs',
                verbose_name='所属WBS',
            ),
        ),
    ]
