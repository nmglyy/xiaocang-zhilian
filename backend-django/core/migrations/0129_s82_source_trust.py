# Generated manually for S82 F1 来源可信
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0128_s69_supplier_portal'),
    ]

    operations = [
        migrations.AddField(
            model_name='salesreturn',
            name='orphan_allowed',
            field=models.BooleanField(default=False, verbose_name='允许无来源退货'),
        ),
        migrations.AddField(
            model_name='salesreturn',
            name='orphan_reason',
            field=models.CharField(blank=True, max_length=512, null=True, verbose_name='无来源例外原因'),
        ),
        migrations.AddField(
            model_name='salesreturnitem',
            name='sales_out_item',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='sales_return_items',
                to='core.salesoutitem',
                verbose_name='来源出库明细',
            ),
        ),
        migrations.AddField(
            model_name='purchasereturn',
            name='orphan_allowed',
            field=models.BooleanField(default=False, verbose_name='允许无来源退货'),
        ),
        migrations.AddField(
            model_name='purchasereturn',
            name='orphan_reason',
            field=models.CharField(blank=True, max_length=512, null=True, verbose_name='无来源例外原因'),
        ),
        migrations.AddField(
            model_name='purchasereturnitem',
            name='purchase_in_item',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='purchase_return_items',
                to='core.purchaseinitem',
                verbose_name='来源入库明细',
            ),
        ),
        migrations.AddField(
            model_name='taxinvoice',
            name='is_red',
            field=models.BooleanField(default=False, verbose_name='是否红字发票'),
        ),
        migrations.AddField(
            model_name='taxinvoice',
            name='identity_key',
            field=models.CharField(blank=True, db_index=True, max_length=256, null=True, verbose_name='税票防重键'),
        ),
        migrations.AddField(
            model_name='taxinvoice',
            name='original_invoice',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='red_invoices',
                to='core.taxinvoice',
                verbose_name='原蓝字发票',
            ),
        ),
        migrations.AddField(
            model_name='taxinvoice',
            name='sales_return',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='tax_invoices',
                to='core.salesreturn',
                verbose_name='关联销售退货',
            ),
        ),
        migrations.AddField(
            model_name='taxinvoice',
            name='purchase_return',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='tax_invoices',
                to='core.purchasereturn',
                verbose_name='关联采购退货',
            ),
        ),
        migrations.AlterField(
            model_name='taxinvoice',
            name='status',
            field=models.CharField(
                choices=[
                    ('draft', '草稿'),
                    ('registered', '已登记'),
                    ('issued', '已开具/已收票'),
                    ('matched', '已勾稽'),
                    ('certified', '已认证'),
                    ('red', '红字发票'),
                    ('void', '已作废'),
                ],
                default='draft',
                max_length=16,
                verbose_name='状态',
            ),
        ),
        migrations.AddConstraint(
            model_name='taxinvoice',
            constraint=models.UniqueConstraint(
                condition=(
                    models.Q(is_deleted=False)
                    & ~models.Q(identity_key='')
                    & models.Q(identity_key__isnull=False)
                ),
                fields=('identity_key',),
                name='uniq_tax_invoice_identity_key_active',
            ),
        ),
    ]
