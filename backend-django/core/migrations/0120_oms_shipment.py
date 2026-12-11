# -*- coding: utf-8 -*-
"""S33：物流轨迹（手工录入先行）+ 客户回传 —— 运单与轨迹表"""
import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0119_oms_split_events'),
    ]

    operations = [
        migrations.CreateModel(
            name='Shipment',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('number', models.CharField(max_length=64, verbose_name='运单编号')),
                ('carrier', models.CharField(max_length=64, verbose_name='承运商')),
                ('tracking_no', models.CharField(db_index=True, max_length=64, verbose_name='物流单号')),
                ('ship_date', models.DateField(verbose_name='发货日期')),
                ('receiver', models.CharField(blank=True, max_length=64, null=True, verbose_name='收货人')),
                ('receiver_phone', models.CharField(blank=True, max_length=32, null=True, verbose_name='收货电话')),
                ('status', models.CharField(choices=[('created', '已录入'), ('in_transit', '运输中'), ('delivered', '已签收'), ('cancelled', '已取消')], db_index=True, default='created', max_length=16, verbose_name='状态')),
                ('notified_at', models.DateTimeField(blank=True, null=True, verbose_name='客户通知时间')),
                ('notify_result', models.JSONField(default=dict, verbose_name='通知结果')),
                ('customer_confirmed_at', models.DateTimeField(blank=True, null=True, verbose_name='客户确认时间')),
                ('customer_confirmed_by', models.CharField(blank=True, max_length=64, null=True, verbose_name='客户确认人')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('sales_out', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='shipments', to='core.salesout', verbose_name='出库单')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '运单',
                'verbose_name_plural': '运单',
                'db_table': 'erp_shipment',
                'ordering': ('-sys_create_datetime',),
            },
        ),
        migrations.CreateModel(
            name='ShipmentTrace',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('happened_at', models.DateTimeField(verbose_name='发生时间')),
                ('node', models.CharField(help_text='揽收/运输中/到达/签收等', max_length=32, verbose_name='节点')),
                ('detail', models.CharField(blank=True, max_length=256, null=True, verbose_name='详情')),
                ('operator', models.CharField(blank=True, max_length=64, null=True, verbose_name='录入人')),
                ('shipment', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='traces', to='core.shipment', verbose_name='运单')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '运单轨迹',
                'verbose_name_plural': '运单轨迹',
                'db_table': 'erp_shipment_trace',
                'ordering': ('happened_at',),
            },
        ),
        migrations.AddIndex(
            model_name='shipment',
            index=models.Index(fields=['sales_out', 'status'], name='erp_ship_out_st_idx'),
        ),
        migrations.AddIndex(
            model_name='shipmenttrace',
            index=models.Index(fields=['shipment', 'happened_at'], name='erp_ship_tr_sh_at_idx'),
        ),
    ]
