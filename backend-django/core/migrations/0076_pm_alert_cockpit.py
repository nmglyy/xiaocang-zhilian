# ProjectAlert for P3 warning center

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0075_pm_five_calc'),
    ]

    operations = [
        migrations.CreateModel(
            name='ProjectAlert',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('alert_type', models.CharField(choices=[('over_budget', '超预算'), ('receipt_overdue', '收款逾期'), ('milestone_overdue', '里程碑延期'), ('no_settlement', '缺决算')], max_length=32, verbose_name='预警类型')),
                ('severity', models.CharField(choices=[('info', '提示'), ('warning', '警告'), ('critical', '严重')], default='warning', max_length=16, verbose_name='级别')),
                ('title', models.CharField(max_length=128, verbose_name='标题')),
                ('message', models.CharField(blank=True, max_length=512, null=True, verbose_name='说明')),
                ('status', models.CharField(choices=[('open', '未处理'), ('acked', '已确认'), ('closed', '已关闭')], default='open', max_length=16, verbose_name='状态')),
                ('fingerprint', models.CharField(db_index=True, max_length=64, verbose_name='去重指纹')),
                ('metric_value', models.DecimalField(blank=True, decimal_places=2, default=0, max_digits=14, null=True, verbose_name='指标值')),
                ('project', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='alerts', to='core.businessproject', verbose_name='项目')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '项目预警',
                'verbose_name_plural': '项目预警',
                'db_table': 'erp_project_alert',
                'ordering': ('-sys_create_datetime',),
            },
        ),
        migrations.AddIndex(
            model_name='projectalert',
            index=models.Index(fields=['project', 'status', 'alert_type'], name='erp_proj_alert_st_idx'),
        ),
    ]
