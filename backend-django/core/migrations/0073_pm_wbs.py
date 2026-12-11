# Project WBS tree + milestone.wbs

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0072_pm_invoice_project'),
    ]

    operations = [
        migrations.CreateModel(
            name='ProjectWbs',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('code', models.CharField(max_length=64, verbose_name='WBS编码')),
                ('name', models.CharField(max_length=128, verbose_name='名称')),
                ('owner_name', models.CharField(blank=True, max_length=64, null=True, verbose_name='责任人')),
                ('plan_start', models.DateField(blank=True, null=True, verbose_name='计划开始')),
                ('plan_end', models.DateField(blank=True, null=True, verbose_name='计划结束')),
                ('progress_pct', models.DecimalField(decimal_places=2, default=0, max_digits=5, verbose_name='完成百分比')),
                ('status', models.CharField(choices=[('pending', '未开始'), ('doing', '进行中'), ('done', '已完成'), ('cancelled', '已取消')], default='pending', max_length=16, verbose_name='状态')),
                ('sort', models.PositiveSmallIntegerField(default=1, verbose_name='排序')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('parent', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='children', to='core.projectwbs', verbose_name='父节点')),
                ('project', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='wbs_nodes', to='core.businessproject', verbose_name='项目')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '项目WBS',
                'verbose_name_plural': '项目WBS',
                'db_table': 'erp_project_wbs',
                'ordering': ('sort', 'code', 'sys_create_datetime'),
            },
        ),
        migrations.AddField(
            model_name='projectmilestone',
            name='wbs',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='milestones', to='core.projectwbs', verbose_name='所属WBS'),
        ),
        migrations.AddIndex(
            model_name='projectwbs',
            index=models.Index(fields=['project', 'code'], name='erp_project_wbs_proj_code_idx'),
        ),
    ]
