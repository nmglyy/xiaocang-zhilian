# Generated manually for S96 绩效结果薄做
import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0139_s95_hr_recruitment'),
    ]

    operations = [
        migrations.CreateModel(
            name='PerformanceResult',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('number', models.CharField(max_length=32, verbose_name='结果单号')),
                ('period_year', models.PositiveSmallIntegerField(verbose_name='年度')),
                ('period_type', models.CharField(choices=[('year', '年度'), ('half', '半年度'), ('quarter', '季度'), ('month', '月度')], default='year', max_length=16, verbose_name='周期类型')),
                ('period_index', models.PositiveSmallIntegerField(default=0, help_text='年=0；半年1-2；季1-4；月1-12', verbose_name='周期序号')),
                ('grade', models.CharField(max_length=32, verbose_name='等级')),
                ('score', models.DecimalField(blank=True, decimal_places=2, default=None, max_digits=8, null=True, verbose_name='分数')),
                ('status', models.CharField(choices=[('effective', '生效'), ('void', '作废')], db_index=True, default='effective', max_length=16, verbose_name='状态')),
                ('remark', models.CharField(blank=True, max_length=512, null=True, verbose_name='备注')),
                ('employee', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='performance_results', to='core.employee', verbose_name='员工')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '绩效结果',
                'verbose_name_plural': '绩效结果',
                'db_table': 'hr_performance_result',
                'ordering': ('-period_year', 'period_type', '-period_index', '-sys_create_datetime'),
            },
        ),
        migrations.AddConstraint(
            model_name='performanceresult',
            constraint=models.UniqueConstraint(
                condition=models.Q(('is_deleted', False), models.Q(('status', 'void'), _negated=True)),
                fields=('employee', 'period_year', 'period_type', 'period_index'),
                name='uniq_hr_perf_emp_period_active',
            ),
        ),
        migrations.AddIndex(
            model_name='performanceresult',
            index=models.Index(fields=['employee', 'period_year'], name='hr_perf_emp_year_idx'),
        ),
    ]
