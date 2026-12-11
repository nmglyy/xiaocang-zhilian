# -*- coding: utf-8 -*-
import django.db.models.deletion
from django.db import migrations, models
import uuid


class Migration(migrations.Migration):
    dependencies = [('core', '0111_backfill_advance_order_attribution')]

    operations = [
        migrations.AddField(
            model_name='workorder',
            name='mes_claimed_at',
            field=models.DateTimeField(blank=True, null=True, verbose_name='MES认领时间'),
        ),
        migrations.AddField(
            model_name='workorder',
            name='mes_claimed_by',
            field=models.CharField(blank=True, max_length=64, null=True, verbose_name='MES认领人'),
        ),
        migrations.CreateModel(
            name='DrawingDoc',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True)),
                ('is_deleted', models.BooleanField(default=False, db_index=True)),
                ('sort', models.IntegerField(default=0, db_index=True)),
                ('doc_no', models.CharField(max_length=64, verbose_name='图号/文档号')),
                ('title', models.CharField(max_length=128, verbose_name='标题')),
                ('version', models.CharField(default='1.0', max_length=32, verbose_name='版本')),
                ('file_id', models.CharField(blank=True, help_text='关联 FileManager.id', max_length=36, null=True, verbose_name='文件ID')),
                ('file_name', models.CharField(blank=True, max_length=256, null=True, verbose_name='文件名')),
                ('status', models.CharField(choices=[('draft', '草稿'), ('released', '已发布'), ('obsolete', '已作废')], db_index=True, default='draft', max_length=16, verbose_name='状态')),
                ('remark', models.CharField(blank=True, max_length=512, null=True, verbose_name='备注')),
                ('bom', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='drawing_docs', to='core.bom', verbose_name='关联 BOM')),
                ('product', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='drawing_docs', to='core.goods', verbose_name='产成品')),
                ('routing', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='drawing_docs', to='core.routing', verbose_name='关联工艺')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '图纸文档',
                'verbose_name_plural': '图纸文档',
                'db_table': 'erp_drawing_doc',
                'ordering': ('-sys_create_datetime',),
            },
        ),
        migrations.AddConstraint(
            model_name='drawingdoc',
            constraint=models.UniqueConstraint(fields=('product', 'doc_no', 'version'), name='uniq_erp_drawing_product_doc_ver'),
        ),
        migrations.AddIndex(
            model_name='drawingdoc',
            index=models.Index(fields=['product', 'status'], name='erp_drawing_prod_st_idx'),
        ),
    ]
