# 结项申请（可接工作流）

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0081_pm_budget_adj_contract'),
    ]

    operations = [
        migrations.CreateModel(
            name='ProjectCloseRequest',
            fields=[
                (
                    'id',
                    models.CharField(
                        default=uuid.uuid4,
                        editable=False,
                        help_text='主键ID',
                        max_length=36,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    'sys_create_datetime',
                    models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间'),
                ),
                (
                    'sys_update_datetime',
                    models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间'),
                ),
                (
                    'is_deleted',
                    models.BooleanField(
                        db_index=True, default=False, help_text='是否删除（软删除标识）'
                    ),
                ),
                (
                    'sort',
                    models.IntegerField(
                        db_index=True, default=0, help_text='排序（数字越大越靠前）'
                    ),
                ),
                (
                    'reason',
                    models.CharField(blank=True, max_length=512, null=True, verbose_name='结项说明'),
                ),
                (
                    'force_close',
                    models.BooleanField(default=False, verbose_name='强制关闭（忽略阻断项）'),
                ),
                (
                    'status',
                    models.CharField(
                        choices=[
                            ('draft', '草稿'),
                            ('pending', '待审'),
                            ('approved', '已通过'),
                            ('rejected', '已驳回'),
                        ],
                        db_index=True,
                        default='draft',
                        max_length=16,
                        verbose_name='状态',
                    ),
                ),
                ('approved_at', models.DateTimeField(blank=True, null=True, verbose_name='审批时间')),
                (
                    'approver_name',
                    models.CharField(blank=True, max_length=64, null=True, verbose_name='审批人'),
                ),
                (
                    'remark',
                    models.CharField(blank=True, max_length=256, null=True, verbose_name='备注'),
                ),
                (
                    'project',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name='close_requests',
                        to='core.businessproject',
                        verbose_name='项目',
                    ),
                ),
                (
                    'sys_creator',
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text='创建人',
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='%(app_label)s_%(class)s_created',
                        to='core.user',
                    ),
                ),
                (
                    'sys_modifier',
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text='修改人',
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='%(app_label)s_%(class)s_modified',
                        to='core.user',
                    ),
                ),
            ],
            options={
                'verbose_name': '项目结项申请',
                'verbose_name_plural': '项目结项申请',
                'db_table': 'erp_project_close_request',
                'ordering': ('-sys_create_datetime',),
            },
        ),
    ]
