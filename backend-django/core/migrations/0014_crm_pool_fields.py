# Generated manually for CRM public pool fields (C-09)

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0013_crm_p0_models"),
    ]

    operations = [
        migrations.AddField(
            model_name="crmaccountprofile",
            name="pool_entered_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="进入公海时间"),
        ),
        migrations.AddField(
            model_name="crmaccountprofile",
            name="pool_protected_until",
            field=models.DateTimeField(blank=True, null=True, verbose_name="保护期截止"),
        ),
        migrations.AddField(
            model_name="crmaccountprofile",
            name="last_claimed_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="最近领取时间"),
        ),
        migrations.AddIndex(
            model_name="crmaccountprofile",
            index=models.Index(fields=["pool_status", "pool_entered_at"], name="crm_acct_pool_entered_idx"),
        ),
    ]
