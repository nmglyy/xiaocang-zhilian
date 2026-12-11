# TaxInvoice 项目号 + 索引

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0071_pm_timesheet_revenue'),
    ]

    operations = [
        migrations.AddField(
            model_name='taxinvoice',
            name='project_id',
            field=models.CharField(blank=True, max_length=36, null=True, verbose_name='核算项目ID'),
        ),
        migrations.AddField(
            model_name='taxinvoice',
            name='project_name',
            field=models.CharField(blank=True, max_length=128, null=True, verbose_name='核算项目'),
        ),
        migrations.AddIndex(
            model_name='taxinvoice',
            index=models.Index(fields=['project_id'], name='erp_tax_inv_project_idx'),
        ),
    ]
