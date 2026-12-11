# -*- coding: utf-8 -*-
"""S29：供应商绩效月快照表"""
import django.db.models.deletion
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0115_rfq_inquiry'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='SupplierScoreCard',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('period_start', models.DateField(verbose_name='周期起')),
                ('period_end', models.DateField(verbose_name='周期止')),
                ('receipt_count', models.PositiveIntegerField(default=0, verbose_name='入库单数')),
                ('on_time_count', models.PositiveIntegerField(default=0, verbose_name='准时单数')),
                ('on_time_rate', models.DecimalField(decimal_places=2, default=0, max_digits=6, verbose_name='准时率(%)')),
                ('iqc_qty', models.DecimalField(decimal_places=4, default=0, max_digits=16, verbose_name='来料检验数量')),
                ('iqc_pass_qty', models.DecimalField(decimal_places=4, default=0, max_digits=16, verbose_name='来料合格数量')),
                ('qualified_rate', models.DecimalField(decimal_places=2, default=0, max_digits=6, verbose_name='来料合格率(%)')),
                ('receive_qty', models.DecimalField(decimal_places=4, default=0, max_digits=16, verbose_name='入库数量')),
                ('return_qty', models.DecimalField(decimal_places=4, default=0, max_digits=16, verbose_name='退货数量')),
                ('return_rate', models.DecimalField(decimal_places=2, default=0, max_digits=6, verbose_name='退货率(%)')),
                ('score', models.DecimalField(db_index=True, decimal_places=2, default=0, max_digits=6, verbose_name='综合得分')),
                ('suggested_grade', models.CharField(blank=True, choices=[('A', 'A 级'), ('B', 'B 级'), ('C', 'C 级'), ('D', 'D 级')], max_length=8, null=True, verbose_name='建议等级')),
                ('detail', models.JSONField(blank=True, default=dict, help_text='可追溯单据号：{late_receipts, reject_iqc, returns}', verbose_name='明细单据')),
                ('computed_at', models.DateTimeField(blank=True, null=True, verbose_name='计算时间')),
                ('supplier', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='score_cards', to='core.supplier', verbose_name='供应商')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to=settings.AUTH_USER_MODEL)),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to=settings.AUTH_USER_MODEL)),
            ],
            options={
                'verbose_name': '供应商绩效',
                'verbose_name_plural': '供应商绩效',
                'db_table': 'erp_supplier_score_card',
                'ordering': ('-period_start', '-score'),
                'indexes': [
                    models.Index(fields=['supplier', 'period_start'], name='erp_supplie_supplie_dc7651_idx'),
                    models.Index(fields=['period_start', 'score'], name='erp_supplie_period__e70633_idx'),
                ],
            },
        ),
    ]
