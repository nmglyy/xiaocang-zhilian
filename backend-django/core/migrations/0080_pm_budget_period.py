# 预算行年度/阶段

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0079_pm_wbs_dependency'),
    ]

    operations = [
        migrations.AddField(
            model_name='projectbudgetline',
            name='budget_year',
            field=models.PositiveIntegerField(
                blank=True, db_index=True, null=True, verbose_name='预算年度'
            ),
        ),
        migrations.AddField(
            model_name='projectbudgetline',
            name='phase',
            field=models.CharField(
                blank=True,
                db_index=True,
                help_text='如 Q1/一期/设计阶段，空=全项目',
                max_length=32,
                null=True,
                verbose_name='预算阶段',
            ),
        ),
    ]
