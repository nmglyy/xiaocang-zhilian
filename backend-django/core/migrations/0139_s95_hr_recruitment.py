# Generated manually for S95 招聘薄做
import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0138_s94_hr_social_remittance'),
    ]

    operations = [
        migrations.CreateModel(
            name='JobRequisition',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('number', models.CharField(max_length=32, verbose_name='需求单号')),
                ('title', models.CharField(max_length=128, verbose_name='职位名称')),
                ('headcount', models.PositiveIntegerField(default=1, verbose_name='计划人数')),
                ('status', models.CharField(choices=[('open', '招聘中'), ('closed', '已关闭'), ('void', '已作废')], db_index=True, default='open', max_length=16, verbose_name='状态')),
                ('remark', models.CharField(blank=True, max_length=512, null=True, verbose_name='备注')),
                ('dept', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='hr_job_requisitions', to='core.dept', verbose_name='部门')),
                ('post', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='hr_job_requisitions', to='core.post', verbose_name='岗位')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '招聘需求',
                'verbose_name_plural': '招聘需求',
                'db_table': 'hr_job_requisition',
                'ordering': ('-sys_create_datetime',),
            },
        ),
        migrations.CreateModel(
            name='Candidate',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('number', models.CharField(max_length=32, verbose_name='候选人编号')),
                ('name', models.CharField(db_index=True, max_length=64, verbose_name='姓名')),
                ('mobile', models.CharField(blank=True, default='', max_length=32, verbose_name='手机')),
                ('status', models.CharField(choices=[('applied', '已投递'), ('interview', '面试中'), ('offer', '已发 Offer'), ('hired', '已入职'), ('rejected', '已淘汰'), ('withdrawn', '已放弃')], db_index=True, default='applied', max_length=16, verbose_name='状态')),
                ('hire_date', models.DateField(blank=True, null=True, verbose_name='入职日期')),
                ('remark', models.CharField(blank=True, max_length=512, null=True, verbose_name='备注')),
                ('employee', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='from_candidates', to='core.employee', verbose_name='入职员工')),
                ('requisition', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='candidates', to='core.jobrequisition', verbose_name='招聘需求')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '候选人',
                'verbose_name_plural': '候选人',
                'db_table': 'hr_candidate',
                'ordering': ('-sys_create_datetime',),
            },
        ),
        migrations.AddIndex(
            model_name='candidate',
            index=models.Index(fields=['requisition', 'status'], name='hr_cand_req_status_idx'),
        ),
    ]
