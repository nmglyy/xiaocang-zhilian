# Generated manually for S69–S72 supplier portal
import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0127_s66_index_drift'),
    ]

    operations = [
        migrations.AddField(
            model_name='purchaseorder',
            name='supplier_ack_status',
            field=models.CharField(
                choices=[('none', '待确认'), ('confirmed', '已确认'), ('rejected', '已拒绝')],
                default='none',
                max_length=16,
                verbose_name='供应商确认状态',
            ),
        ),
        migrations.AddField(
            model_name='purchaseorder',
            name='supplier_ack_at',
            field=models.DateTimeField(blank=True, null=True, verbose_name='供应商确认时间'),
        ),
        migrations.AddField(
            model_name='purchaseorder',
            name='supplier_ack_remark',
            field=models.CharField(blank=True, max_length=512, null=True, verbose_name='供应商确认备注'),
        ),
        migrations.CreateModel(
            name='SupplierPortalUser',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('is_active', models.BooleanField(default=True, verbose_name='启用')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('supplier', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='portal_users', to='core.supplier', verbose_name='供应商')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
                ('user', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='supplier_portal', to='core.user', verbose_name='门户用户')),
            ],
            options={
                'verbose_name': '供应商门户账号',
                'verbose_name_plural': '供应商门户账号',
                'db_table': 'erp_supplier_portal_user',
            },
        ),
        migrations.AddIndex(
            model_name='supplierportaluser',
            index=models.Index(fields=['supplier', 'is_active'], name='erp_supplie_supplie_7a1b2c_idx'),
        ),
        migrations.CreateModel(
            name='SupplierAsn',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('number', models.CharField(max_length=64, verbose_name='预报单号')),
                ('expected_date', models.DateField(blank=True, null=True, verbose_name='预计到货日')),
                ('status', models.CharField(choices=[('draft', '草稿'), ('submitted', '已提交'), ('accepted', '已接受'), ('rejected', '已拒绝'), ('void', '已作废')], default='draft', max_length=16, verbose_name='状态')),
                ('reject_reason', models.CharField(blank=True, max_length=512, null=True, verbose_name='拒绝原因')),
                ('remark', models.CharField(blank=True, max_length=512, null=True, verbose_name='备注')),
                ('purchase_in', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='source_asns', to='core.purchasein', verbose_name='生成的入库草稿')),
                ('purchase_order', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='asns', to='core.purchaseorder', verbose_name='采购订单')),
                ('supplier', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='asns', to='core.supplier', verbose_name='供应商')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
                ('warehouse', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='asns', to='core.warehouse', verbose_name='入库仓库')),
            ],
            options={
                'verbose_name': '供应商到货预报',
                'verbose_name_plural': '供应商到货预报',
                'db_table': 'erp_supplier_asn',
                'ordering': ('-sys_create_datetime',),
            },
        ),
        migrations.AddIndex(
            model_name='supplierasn',
            index=models.Index(fields=['supplier', 'status'], name='erp_supplie_supplie_asn1_idx'),
        ),
        migrations.AddIndex(
            model_name='supplierasn',
            index=models.Index(fields=['purchase_order', 'status'], name='erp_supplie_po_asn2_idx'),
        ),
        migrations.CreateModel(
            name='SupplierAsnLine',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('quantity', models.DecimalField(decimal_places=4, max_digits=14, verbose_name='预报数量')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('asn', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='lines', to='core.supplierasn', verbose_name='预报单')),
                ('goods', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='asn_lines', to='core.goods', verbose_name='物料')),
                ('purchase_order_item', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='asn_lines', to='core.purchaseorderitem', verbose_name='采购订单行')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
                ('unit', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='asn_lines', to='core.goodsunit', verbose_name='单位')),
            ],
            options={
                'verbose_name': '到货预报行',
                'verbose_name_plural': '到货预报行',
                'db_table': 'erp_supplier_asn_line',
                'ordering': ('id',),
            },
        ),
    ]
