# Generated manually for S92 社保/公积金挂计提批次
from decimal import Decimal
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0135_s90_hr_cadre_appointment'),
    ]

    operations = [
        migrations.AddField(
            model_name='payrollaccrual',
            name='total_social_company',
            field=models.DecimalField(
                decimal_places=2, default=Decimal('0'), max_digits=16, verbose_name='单位社保合计'
            ),
        ),
        migrations.AddField(
            model_name='payrollaccrual',
            name='total_housing_company',
            field=models.DecimalField(
                decimal_places=2, default=Decimal('0'), max_digits=16, verbose_name='单位公积金合计'
            ),
        ),
        migrations.AddField(
            model_name='payrollaccrualline',
            name='social_personal',
            field=models.DecimalField(
                decimal_places=2, default=Decimal('0'), max_digits=14, verbose_name='个人社保'
            ),
        ),
        migrations.AddField(
            model_name='payrollaccrualline',
            name='social_company',
            field=models.DecimalField(
                decimal_places=2, default=Decimal('0'), max_digits=14, verbose_name='单位社保'
            ),
        ),
        migrations.AddField(
            model_name='payrollaccrualline',
            name='housing_personal',
            field=models.DecimalField(
                decimal_places=2, default=Decimal('0'), max_digits=14, verbose_name='个人公积金'
            ),
        ),
        migrations.AddField(
            model_name='payrollaccrualline',
            name='housing_company',
            field=models.DecimalField(
                decimal_places=2, default=Decimal('0'), max_digits=14, verbose_name='单位公积金'
            ),
        ),
    ]
