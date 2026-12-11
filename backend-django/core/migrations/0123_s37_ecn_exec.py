# S37：ECN 执行清单（手写业务段，剔除 autodetector 带来的索引名漂移）
import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0122_s34_check_location'),
    ]

    operations = [
        migrations.CreateModel(
            name='EcnExecItem',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('category', models.CharField(choices=[('wo', '在制工单'), ('material', '旧料库存'), ('product', '产成品库存'), ('doc', '图纸文档'), ('manual', '手工确认')], db_index=True, default='manual', max_length=16, verbose_name='类别')),
                ('ref_id', models.CharField(blank=True, max_length=64, null=True, verbose_name='关联对象ID')),
                ('ref_number', models.CharField(blank=True, max_length=64, null=True, verbose_name='关联单号')),
                ('title', models.CharField(max_length=256, verbose_name='事项')),
                ('detail', models.CharField(blank=True, max_length=512, null=True, verbose_name='说明')),
                ('qty', models.DecimalField(blank=True, decimal_places=4, max_digits=14, null=True, verbose_name='涉及数量')),
                ('status', models.CharField(choices=[('pending', '待处理'), ('done', '已完成'), ('na', '不适用')], db_index=True, default='pending', max_length=16, verbose_name='状态')),
                ('handler', models.CharField(blank=True, max_length=64, null=True, verbose_name='处理人')),
                ('done_at', models.DateTimeField(blank=True, null=True, verbose_name='完成时间')),
                ('remark', models.CharField(blank=True, max_length=512, null=True, verbose_name='备注')),
            ],
            options={
                'verbose_name': 'ECN 执行清单项',
                'verbose_name_plural': 'ECN 执行清单项',
                'db_table': 'erp_ecn_exec_item',
                'ordering': ('category', '-sys_create_datetime'),
            },
        ),
        migrations.AddField(
            model_name='ecnexecitem',
            name='ecn',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='exec_items', to='core.ecnorder', verbose_name='变更单'),
        ),
        migrations.AddField(
            model_name='ecnexecitem',
            name='sys_creator',
            field=models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user'),
        ),
        migrations.AddField(
            model_name='ecnexecitem',
            name='sys_modifier',
            field=models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user'),
        ),
        migrations.AddIndex(
            model_name='ecnexecitem',
            index=models.Index(fields=['ecn', 'status'], name='erp_ecn_exe_ecn_id_61c418_idx'),
        ),
    ]
