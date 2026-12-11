# PM P1: purchase project fields, budget version & change log

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0069_pm_p0_fields'),
    ]

    operations = [
        migrations.AddField(
            model_name='businessproject',
            name='budget_version',
            field=models.PositiveIntegerField(default=1, verbose_name='预算版本号'),
        ),
        migrations.AddField(
            model_name='purchaseorder',
            name='project_id',
            field=models.CharField(blank=True, max_length=36, null=True, verbose_name='核算项目ID'),
        ),
        migrations.AddField(
            model_name='purchaseorder',
            name='project_name',
            field=models.CharField(blank=True, max_length=128, null=True, verbose_name='核算项目'),
        ),
        migrations.AddField(
            model_name='purchasein',
            name='dept',
            field=models.ForeignKey(
                blank=True,
                db_constraint=False,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='purchase_ins',
                to='core.dept',
                verbose_name='采购部门',
            ),
        ),
        migrations.AddField(
            model_name='purchasein',
            name='project_id',
            field=models.CharField(blank=True, max_length=36, null=True, verbose_name='核算项目ID'),
        ),
        migrations.AddField(
            model_name='purchasein',
            name='project_name',
            field=models.CharField(blank=True, max_length=128, null=True, verbose_name='核算项目'),
        ),
        migrations.AddField(
            model_name='purchasereturn',
            name='dept',
            field=models.ForeignKey(
                blank=True,
                db_constraint=False,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='purchase_returns',
                to='core.dept',
                verbose_name='采购部门',
            ),
        ),
        migrations.AddField(
            model_name='purchasereturn',
            name='project_id',
            field=models.CharField(blank=True, max_length=36, null=True, verbose_name='核算项目ID'),
        ),
        migrations.AddField(
            model_name='purchasereturn',
            name='project_name',
            field=models.CharField(blank=True, max_length=128, null=True, verbose_name='核算项目'),
        ),
        migrations.CreateModel(
            name='ProjectBudgetChangeLog',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('version', models.PositiveIntegerField(verbose_name='变更后版本号')),
                ('action', models.CharField(choices=[('create', '新增'), ('update', '修改'), ('delete', '删除')], max_length=16, verbose_name='动作')),
                ('line_id', models.CharField(blank=True, max_length=36, null=True, verbose_name='预算行ID')),
                ('summary', models.CharField(max_length=256, verbose_name='摘要')),
                ('before_amount', models.DecimalField(blank=True, decimal_places=2, default=0, max_digits=14, null=True, verbose_name='变更前金额')),
                ('after_amount', models.DecimalField(blank=True, decimal_places=2, default=0, max_digits=14, null=True, verbose_name='变更后金额')),
                ('project', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='budget_change_logs', to='core.businessproject', verbose_name='项目')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '项目预算变更日志',
                'verbose_name_plural': '项目预算变更日志',
                'db_table': 'erp_project_budget_change_log',
                'ordering': ('-version', '-sys_create_datetime'),
            },
        ),
    ]
