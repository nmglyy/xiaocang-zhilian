# S47：待办趋势快照（手写，只含业务段，避免 autodetector 索引名漂移）
import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0124_s40_reconcile_snapshot'),
    ]

    operations = [
        migrations.CreateModel(
            name='TodoCenterSnapshot',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('snapshot_date', models.DateField(verbose_name='快照日期')),
                ('total_count', models.IntegerField(default=0, verbose_name='待办总数')),
                ('group_totals', models.JSONField(blank=True, default=dict, verbose_name='分组计数（库存/财务/PLM/对账）')),
                ('item_counts', models.JSONField(blank=True, default=dict, verbose_name='各待办项计数')),
                ('threshold', models.JSONField(blank=True, default=dict, verbose_name='阈值参数')),
                ('note', models.CharField(blank=True, max_length=255, null=True, verbose_name='备注')),
            ],
            options={
                'verbose_name': '待办趋势快照',
                'verbose_name_plural': '待办趋势快照',
                'db_table': 'erp_todo_center_snapshot',
                'ordering': ('-snapshot_date',),
            },
        ),
        migrations.AddField(
            model_name='todocentersnapshot',
            name='sys_creator',
            field=models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user'),
        ),
        migrations.AddField(
            model_name='todocentersnapshot',
            name='sys_modifier',
            field=models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user'),
        ),
        migrations.AlterUniqueTogether(
            name='todocentersnapshot',
            unique_together={('snapshot_date',)},
        ),
    ]
