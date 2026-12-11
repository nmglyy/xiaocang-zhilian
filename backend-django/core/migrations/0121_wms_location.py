# -*- coding: utf-8 -*-
"""S34：WMS 库位档案 + 库位库存维度 —— 库位/库位存量/流水与单据行的库位字段"""
import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0120_oms_shipment'),
    ]

    operations = [
        migrations.CreateModel(
            name='StorageLocation',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('code', models.CharField(help_text='仓内唯一，如 A-01-01', max_length=64, verbose_name='库位编码')),
                ('name', models.CharField(blank=True, max_length=64, null=True, verbose_name='库位名称')),
                ('location_type', models.CharField(choices=[('storage', '存储位'), ('picking', '拣货位'), ('staging', '暂存位'), ('defective', '不良品位')], default='storage', max_length=16, verbose_name='库位类型')),
                ('is_active', models.BooleanField(default=True, verbose_name='启用')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('warehouse', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='locations', to='core.warehouse', verbose_name='仓库')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '库位',
                'verbose_name_plural': '库位',
                'db_table': 'erp_storage_location',
                'ordering': ('warehouse', 'code'),
            },
        ),
        migrations.CreateModel(
            name='StockLocationQty',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('quantity', models.DecimalField(decimal_places=4, default=0, max_digits=14, verbose_name='库位数量')),
                ('goods', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='location_qtys', to='core.goods', verbose_name='商品')),
                ('location', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='qtys', to='core.storagelocation', verbose_name='库位')),
                ('warehouse', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='location_qtys', to='core.warehouse', verbose_name='仓库')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '库位库存',
                'verbose_name_plural': '库位库存',
                'db_table': 'erp_stock_location_qty',
                'ordering': ('warehouse', 'location', 'goods'),
            },
        ),
        migrations.AddField(
            model_name='stockflow',
            name='location',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='stock_flows', to='core.storagelocation', verbose_name='库位'),
        ),
        migrations.AddField(
            model_name='otherinitem',
            name='location',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='other_in_items', to='core.storagelocation', verbose_name='库位'),
        ),
        migrations.AddField(
            model_name='otheroutitem',
            name='location',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='other_out_items', to='core.storagelocation', verbose_name='库位'),
        ),
        migrations.AddField(
            model_name='transferorderitem',
            name='from_location',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='transfer_from_items', to='core.storagelocation', verbose_name='调出库位'),
        ),
        migrations.AddField(
            model_name='transferorderitem',
            name='to_location',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='transfer_to_items', to='core.storagelocation', verbose_name='调入库位'),
        ),
        migrations.AlterUniqueTogether(
            name='storagelocation',
            unique_together={('warehouse', 'code')},
        ),
        migrations.AlterUniqueTogether(
            name='stocklocationqty',
            unique_together={('warehouse', 'goods', 'location')},
        ),
        migrations.AddIndex(
            model_name='stocklocationqty',
            index=models.Index(fields=['warehouse', 'goods'], name='erp_slq_wh_goods_idx'),
        ),
    ]
