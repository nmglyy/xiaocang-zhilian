# S40：库存对账快照（手写，只含业务段，避免 autodetector 索引名漂移）
import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0123_s37_ecn_exec'),
    ]

    operations = [
        migrations.CreateModel(
            name='InventoryReconcileSnapshot',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('scope', models.CharField(choices=[('location', '库位对账'), ('batch', '批次对账')], db_index=True, max_length=16, verbose_name='对账口径')),
                ('total_rows', models.IntegerField(default=0, verbose_name='核对行数')),
                ('diff_rows', models.IntegerField(default=0, verbose_name='差异行数')),
                ('positive_total', models.DecimalField(decimal_places=4, default=0, max_digits=18, verbose_name='正向差异合计')),
                ('negative_total', models.DecimalField(decimal_places=4, default=0, max_digits=18, verbose_name='负向差异合计')),
                ('negative_location_count', models.IntegerField(default=0, verbose_name='负库存库位数')),
                ('metrics', models.JSONField(blank=True, default=dict, verbose_name='指标快照')),
                ('note', models.CharField(blank=True, max_length=255, null=True, verbose_name='备注')),
            ],
            options={
                'verbose_name': '库存对账快照',
                'verbose_name_plural': '库存对账快照',
                'db_table': 'erp_inventory_reconcile_snapshot',
                'ordering': ('-sys_create_datetime',),
            },
        ),
        migrations.AddField(
            model_name='inventoryreconcilesnapshot',
            name='sys_creator',
            field=models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user'),
        ),
        migrations.AddField(
            model_name='inventoryreconcilesnapshot',
            name='sys_modifier',
            field=models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user'),
        ),
        migrations.AddField(
            model_name='inventoryreconcilesnapshot',
            name='warehouse',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='reconcile_snapshots', to='core.warehouse', verbose_name='仓库'),
        ),
        migrations.AddIndex(
            model_name='inventoryreconcilesnapshot',
            index=models.Index(fields=['scope', 'warehouse'], name='erp_recon_scope_wh_idx'),
        ),
    ]
