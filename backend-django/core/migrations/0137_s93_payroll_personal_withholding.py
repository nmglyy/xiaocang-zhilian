# Generated manually for S93 个人代扣合计（发放按实发）
from decimal import Decimal

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0136_s92_payroll_social_housing'),
    ]

    operations = [
        migrations.AddField(
            model_name='payrollaccrual',
            name='total_social_personal',
            field=models.DecimalField(
                decimal_places=2, default=Decimal('0'), max_digits=16, verbose_name='个人社保合计'
            ),
        ),
        migrations.AddField(
            model_name='payrollaccrual',
            name='total_housing_personal',
            field=models.DecimalField(
                decimal_places=2, default=Decimal('0'), max_digits=16, verbose_name='个人公积金合计'
            ),
        ),
    ]
