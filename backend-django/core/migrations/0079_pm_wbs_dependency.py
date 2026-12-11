# WBS 前置依赖

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0078_pm_archive_wbs_budget'),
    ]

    operations = [
        migrations.CreateModel(
            name='ProjectWbsDependency',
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
                    'dep_type',
                    models.CharField(
                        choices=[('FS', '完成-开始')],
                        default='FS',
                        max_length=8,
                        verbose_name='依赖类型',
                    ),
                ),
                ('lag_days', models.IntegerField(default=0, verbose_name='滞后天数')),
                (
                    'remark',
                    models.CharField(blank=True, max_length=256, null=True, verbose_name='备注'),
                ),
                (
                    'predecessor',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name='successor_links',
                        to='core.projectwbs',
                        verbose_name='前置WBS',
                    ),
                ),
                (
                    'project',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name='wbs_dependencies',
                        to='core.businessproject',
                        verbose_name='项目',
                    ),
                ),
                (
                    'successor',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name='predecessor_links',
                        to='core.projectwbs',
                        verbose_name='后续WBS',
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
                'verbose_name': 'WBS前置依赖',
                'verbose_name_plural': 'WBS前置依赖',
                'db_table': 'erp_project_wbs_dependency',
                'ordering': ('sys_create_datetime',),
            },
        ),
        migrations.AddConstraint(
            model_name='projectwbsdependency',
            constraint=models.UniqueConstraint(
                fields=('predecessor', 'successor'),
                name='uniq_erp_project_wbs_dep_pair',
            ),
        ),
    ]
