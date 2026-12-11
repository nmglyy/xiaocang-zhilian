# 凭证附件表 + 科目余额辅助维字段
import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0063_remove_crmwecomtransferlog_remark_baddebtprovision'),
    ]

    operations = [
        migrations.CreateModel(
            name='VoucherAttachment',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('file', models.CharField(help_text='关联 FileManager.id', max_length=36, verbose_name='文件ID')),
                ('name', models.CharField(max_length=256, verbose_name='文件名称')),
                ('file_ext', models.CharField(blank=True, max_length=32, null=True, verbose_name='扩展名')),
                ('mime_type', models.CharField(blank=True, max_length=128, null=True, verbose_name='MIME')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
                ('voucher', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='attachments', to='core.voucher', verbose_name='凭证')),
            ],
            options={
                'verbose_name': '凭证附件',
                'verbose_name_plural': '凭证附件',
                'db_table': 'erp_voucher_attachment',
                'ordering': ('sort', 'sys_create_datetime'),
            },
        ),
        migrations.AddField(
            model_name='subjectbalance',
            name='aux_dept_id',
            field=models.CharField(blank=True, max_length=36, null=True),
        ),
        migrations.AddField(
            model_name='subjectbalance',
            name='aux_employee_id',
            field=models.CharField(blank=True, max_length=36, null=True),
        ),
        migrations.AddField(
            model_name='subjectbalance',
            name='aux_inventory_id',
            field=models.CharField(blank=True, max_length=36, null=True),
        ),
        migrations.AddField(
            model_name='subjectbalance',
            name='aux_project_id',
            field=models.CharField(blank=True, max_length=36, null=True),
        ),
    ]
