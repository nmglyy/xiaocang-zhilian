# -*- coding: utf-8 -*-
"""S34 二期：盘点单明细加库位字段（盘盈亏经 create_flow 同步库位存量）"""
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0121_wms_location'),
    ]

    operations = [
        migrations.AddField(
            model_name='stockcheckorderitem',
            name='location',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='stock_check_items', to='core.storagelocation', verbose_name='库位'),
        ),
    ]
