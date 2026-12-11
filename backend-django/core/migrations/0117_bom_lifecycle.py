# -*- coding: utf-8 -*-
"""S30：BOM 版本生命周期（发布状态 + 生效期）

存量行由字段默认值 released 覆盖，等价于旧行为「is_active=True 即可用」。
"""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0116_srm_supplier_score'),
    ]

    operations = [
        migrations.AddField(
            model_name='bom',
            name='approval_status',
            field=models.CharField(
                choices=[('draft', '草稿'), ('released', '已发布'), ('obsolete', '已停用')],
                db_index=True,
                default='released',
                help_text='存量与新建默认 released，保持与旧行为等价；新建可显式传 draft',
                max_length=16,
                verbose_name='发布状态',
            ),
        ),
        migrations.AddField(
            model_name='bom',
            name='effective_date',
            field=models.DateField(
                blank=True, db_index=True, help_text='空表示不限', null=True, verbose_name='生效日期'
            ),
        ),
        migrations.AddField(
            model_name='bom',
            name='expiry_date',
            field=models.DateField(
                blank=True, help_text='空表示不限', null=True, verbose_name='失效日期'
            ),
        ),
        migrations.AddField(
            model_name='bom',
            name='released_at',
            field=models.DateTimeField(blank=True, null=True, verbose_name='发布时间'),
        ),
    ]
