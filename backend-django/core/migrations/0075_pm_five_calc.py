# 五算：budget_stage + ProjectBudgetSnapshot

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0074_pm_member'),
    ]

    operations = [
        migrations.AddField(
            model_name='businessproject',
            name='budget_stage',
            field=models.CharField(
                choices=[('estimate', '估算'), ('rough', '概算'), ('budget', '预算')],
                db_index=True,
                default='budget',
                max_length=16,
                verbose_name='预算编制阶段',
            ),
        ),
        migrations.CreateModel(
            name='ProjectBudgetSnapshot',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('stage', models.CharField(choices=[('estimate', '估算'), ('rough', '概算'), ('budget', '预算'), ('settlement', '决算')], max_length=16, verbose_name='五算阶段')),
                ('version', models.PositiveIntegerField(default=1, verbose_name='阶段内版本')),
                ('budget_income', models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name='收入预算合计')),
                ('budget_expenditure', models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name='支出预算合计')),
                ('actual_revenue', models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name='实际收入')),
                ('actual_cost', models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name='实际成本')),
                ('actual_expense', models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name='实际费用')),
                ('labor_cost', models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name='报工人工')),
                ('gross_margin', models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name='简易毛利')),
                ('lines_json', models.JSONField(blank=True, default=list, verbose_name='预算行快照')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('project', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='budget_snapshots', to='core.businessproject', verbose_name='项目')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '项目五算快照',
                'verbose_name_plural': '项目五算快照',
                'db_table': 'erp_project_budget_snapshot',
                'ordering': ('-sys_create_datetime',),
            },
        ),
        migrations.AddIndex(
            model_name='projectbudgetsnapshot',
            index=models.Index(fields=['project', 'stage'], name='erp_proj_snap_stage_idx'),
        ),
    ]
