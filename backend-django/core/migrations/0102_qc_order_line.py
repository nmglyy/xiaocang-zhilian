# Generated manually for G4: QcOrder 检验项明细

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0101_goods_supply_type_s21'),
    ]

    operations = [
        migrations.CreateModel(
            name='QcOrderLine',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('seq', models.PositiveIntegerField(default=1, verbose_name='序号')),
                ('item_name', models.CharField(max_length=64, verbose_name='检验项')),
                ('standard_value', models.CharField(blank=True, max_length=128, null=True, verbose_name='标准值')),
                ('actual_value', models.CharField(blank=True, max_length=128, null=True, verbose_name='实测值')),
                ('result', models.CharField(choices=[('pass', '合格'), ('fail', '不合格'), ('na', '不适用')], default='pass', max_length=8, verbose_name='单项结论')),
                ('defect_qty', models.DecimalField(decimal_places=4, default=0, max_digits=14, verbose_name='不良数量')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('qc_order', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='lines', to='core.qcorder', verbose_name='检验单')),
            ],
            options={
                'verbose_name': '检验项明细',
                'verbose_name_plural': '检验项明细',
                'db_table': 'erp_qc_order_line',
                'ordering': ('seq', 'sys_create_datetime'),
            },
        ),
        migrations.AddField(
            model_name='qcorderline',
            name='sys_creator',
            field=models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user'),
        ),
        migrations.AddField(
            model_name='qcorderline',
            name='sys_modifier',
            field=models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user'),
        ),
    ]
