# ProjectRisk register

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0076_pm_alert_cockpit'),
    ]

    operations = [
        migrations.CreateModel(
            name='ProjectRisk',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('title', models.CharField(max_length=128, verbose_name='风险标题')),
                ('description', models.CharField(blank=True, max_length=512, null=True, verbose_name='描述')),
                ('level', models.CharField(choices=[('low', '低'), ('medium', '中'), ('high', '高'), ('critical', '重大')], default='medium', max_length=16, verbose_name='风险等级')),
                ('probability', models.DecimalField(decimal_places=2, default=50, max_digits=5, verbose_name='发生概率%')),
                ('impact', models.DecimalField(decimal_places=2, default=50, max_digits=5, verbose_name='影响程度%')),
                ('owner_name', models.CharField(blank=True, max_length=64, null=True, verbose_name='责任人')),
                ('mitigation', models.CharField(blank=True, max_length=512, null=True, verbose_name='应对措施')),
                ('status', models.CharField(choices=[('open', '开放'), ('mitigating', '应对中'), ('closed', '已闭环'), ('accepted', '已接受')], default='open', max_length=16, verbose_name='状态')),
                ('due_date', models.DateField(blank=True, null=True, verbose_name='计划闭环日')),
                ('closed_at', models.DateField(blank=True, null=True, verbose_name='实际闭环日')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('project', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='risks', to='core.businessproject', verbose_name='项目')),
                ('wbs', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='risks', to='core.projectwbs', verbose_name='关联WBS')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '项目风险',
                'verbose_name_plural': '项目风险',
                'db_table': 'erp_project_risk',
                'ordering': ('-sys_create_datetime',),
            },
        ),
        migrations.AddIndex(
            model_name='projectrisk',
            index=models.Index(fields=['project', 'status', 'level'], name='erp_proj_risk_st_idx'),
        ),
    ]
