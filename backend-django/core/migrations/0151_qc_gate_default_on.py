# -*- coding: utf-8 -*-
"""S122/审计#02：质检三门禁默认开启。

- AlterField：default True
- RunPython：存量单行配置升级为 True（行为变严；后台可手动关闭回退）
"""
from django.db import migrations, models


def forwards(apps, schema_editor):
    QcGateConfig = apps.get_model('core', 'QcGateConfig')
    QcGateConfig.objects.filter(is_deleted=False).update(
        block_complete_on_fail=True,
        require_ipqc_before_report=True,
        require_fqc_before_complete=True,
    )


def backwards(apps, schema_editor):
    QcGateConfig = apps.get_model('core', 'QcGateConfig')
    QcGateConfig.objects.filter(is_deleted=False).update(
        block_complete_on_fail=False,
        require_ipqc_before_report=False,
        require_fqc_before_complete=False,
    )


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0150_bookmember'),
    ]

    operations = [
        migrations.AlterField(
            model_name='qcgateconfig',
            name='block_complete_on_fail',
            field=models.BooleanField(default=True, verbose_name='FQC不合格阻断缴库'),
        ),
        migrations.AlterField(
            model_name='qcgateconfig',
            name='require_ipqc_before_report',
            field=models.BooleanField(default=True, verbose_name='工序报工前须IPQC合格'),
        ),
        migrations.AlterField(
            model_name='qcgateconfig',
            name='require_fqc_before_complete',
            field=models.BooleanField(default=True, verbose_name='完工前须FQC判定'),
        ),
        migrations.RunPython(forwards, backwards),
    ]
