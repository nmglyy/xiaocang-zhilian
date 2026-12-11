# Generated manually for S99 社保公积金方案/员工基数薄做
import django.db.models.deletion
import uuid
from decimal import Decimal
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0141_s98_hr_employee_transfer'),
    ]

    operations = [
        migrations.CreateModel(
            name='SocialContributionScheme',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('code', models.CharField(db_index=True, max_length=32, verbose_name='方案编码')),
                ('name', models.CharField(max_length=64, verbose_name='方案名称')),
                ('social_personal_rate', models.DecimalField(decimal_places=4, default=Decimal('0'), max_digits=8, verbose_name='个人社保比例%')),
                ('social_company_rate', models.DecimalField(decimal_places=4, default=Decimal('0'), max_digits=8, verbose_name='单位社保比例%')),
                ('housing_personal_rate', models.DecimalField(decimal_places=4, default=Decimal('0'), max_digits=8, verbose_name='个人公积金比例%')),
                ('housing_company_rate', models.DecimalField(decimal_places=4, default=Decimal('0'), max_digits=8, verbose_name='单位公积金比例%')),
                ('is_active', models.BooleanField(db_index=True, default=True, verbose_name='启用')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '社保公积金方案',
                'verbose_name_plural': '社保公积金方案',
                'db_table': 'hr_social_scheme',
                'ordering': ('code',),
            },
        ),
        migrations.CreateModel(
            name='EmployeeSocialProfile',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('social_base', models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=14, verbose_name='社保基数')),
                ('housing_base', models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=14, verbose_name='公积金基数')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('employee', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='social_profile', to='core.employee', verbose_name='员工')),
                ('scheme', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='employee_profiles', to='core.socialcontributionscheme', verbose_name='费率方案')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '员工参保档案',
                'verbose_name_plural': '员工参保档案',
                'db_table': 'hr_employee_social_profile',
                'ordering': ('employee_id',),
            },
        ),
        migrations.AddConstraint(
            model_name='socialcontributionscheme',
            constraint=models.UniqueConstraint(
                condition=models.Q(('is_deleted', False)),
                fields=('code',),
                name='uniq_hr_social_scheme_code',
            ),
        ),
    ]
