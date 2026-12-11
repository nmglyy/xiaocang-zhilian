# -*- coding: utf-8 -*-
"""S32：拆单（SalesOrder.parent_order）+ 事件总线 EventLog"""
import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0118_plm_doc_library'),
    ]

    operations = [
        migrations.CreateModel(
            name='EventLog',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('event_type', models.CharField(db_index=True, max_length=64, verbose_name='事件类型')),
                ('payload', models.JSONField(default=dict, verbose_name='事件载荷')),
                ('status', models.CharField(choices=[('pending', '待处理'), ('done', '已完成'), ('failed', '失败')], db_index=True, default='pending', max_length=16, verbose_name='状态')),
                ('handlers_result', models.JSONField(default=list, verbose_name='处理器执行结果')),
                ('error', models.CharField(blank=True, max_length=512, null=True, verbose_name='失败原因')),
                ('replay_count', models.PositiveIntegerField(default=0, verbose_name='重放次数')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '业务事件日志',
                'verbose_name_plural': '业务事件日志',
                'db_table': 'erp_event_log',
                'ordering': ('-sys_create_datetime',),
            },
        ),
        migrations.AddField(
            model_name='salesorder',
            name='parent_order',
            field=models.ForeignKey(blank=True, help_text='S32：拆单产生的子单指向原单；原单减量继续履约', null=True, on_delete=django.db.models.deletion.PROTECT, related_name='child_orders', to='core.salesorder', verbose_name='母单'),
        ),
        migrations.AddIndex(
            model_name='eventlog',
            index=models.Index(fields=['event_type', 'status'], name='erp_event_type_st_idx'),
        ),
    ]
