# 财务域 P0 整改迁移
#
# FIN-P0-06  fixedasset.depr_expense_code      折旧费用科目（支持按资产显式指定入账科目）
# FIN-P0-07  财务金额字段精度统一 max_digits=16（原 10/12 混用，付款单上限仅 1 亿）
# FIN-P0-08  taxinvoice.verify_*               税局查验结果回写
#
# 本迁移只包含上述财务整改内容，仓库中其它尚未建迁移的模型漂移不在本次范围内。
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0057_voucher_template_bank_asset_change'),
    ]

    operations = [
        # ---------- FIN-P0-06 固定资产折旧费用科目 ----------
        migrations.AddField(
            model_name='fixedasset',
            name='depr_expense_code',
            field=models.CharField(
                blank=True, default='', max_length=32, verbose_name='折旧费用科目编码'
            ),
        ),

        # ---------- FIN-P0-08 税局查验结果 ----------
        migrations.AddField(
            model_name='taxinvoice',
            name='verify_status',
            field=models.CharField(
                choices=[
                    ('none', '未查验'),
                    ('verified', '查验通过'),
                    ('mismatch', '查验不符'),
                    ('not_found', '查无此票'),
                    ('void', '已作废'),
                    ('red', '已红冲'),
                ],
                default='none',
                max_length=16,
                verbose_name='查验状态',
            ),
        ),
        migrations.AddField(
            model_name='taxinvoice',
            name='verify_message',
            field=models.CharField(
                blank=True, max_length=512, null=True, verbose_name='查验说明'
            ),
        ),
        migrations.AddField(
            model_name='taxinvoice',
            name='verified_at',
            field=models.DateTimeField(blank=True, null=True, verbose_name='查验时间'),
        ),

        # ---------- FIN-P0-07 金额精度统一 ----------
        migrations.AlterField(
            model_name='payment',
            name='total_amount',
            field=models.DecimalField(
                decimal_places=2, default=0, max_digits=16, verbose_name='付款总额'
            ),
        ),
        migrations.AlterField(
            model_name='payment',
            name='paid_amount',
            field=models.DecimalField(
                decimal_places=2, default=0, max_digits=16, verbose_name='已付金额'
            ),
        ),
        migrations.AlterField(
            model_name='paymentitem',
            name='amount',
            field=models.DecimalField(
                decimal_places=2, max_digits=16, verbose_name='付款金额'
            ),
        ),
        migrations.AlterField(
            model_name='receipt',
            name='total_amount',
            field=models.DecimalField(
                decimal_places=2, default=0, max_digits=16, verbose_name='收款总额'
            ),
        ),
        migrations.AlterField(
            model_name='receipt',
            name='received_amount',
            field=models.DecimalField(
                decimal_places=2, default=0, max_digits=16, verbose_name='已收金额'
            ),
        ),
        migrations.AlterField(
            model_name='receiptitem',
            name='amount',
            field=models.DecimalField(
                decimal_places=2, max_digits=16, verbose_name='收款金额'
            ),
        ),
        migrations.AlterField(
            model_name='charge',
            name='amount',
            field=models.DecimalField(decimal_places=2, max_digits=16, verbose_name='金额'),
        ),
        migrations.AlterField(
            model_name='accounttransfer',
            name='transfer_amount',
            field=models.DecimalField(
                decimal_places=2, max_digits=16, verbose_name='转账金额'
            ),
        ),
        migrations.AlterField(
            model_name='accounttransfer',
            name='service_charge',
            field=models.DecimalField(
                decimal_places=2, default=0, max_digits=16, verbose_name='手续费'
            ),
        ),
        migrations.AlterField(
            model_name='account',
            name='balance_amount',
            field=models.DecimalField(
                decimal_places=2, default=0, max_digits=16, verbose_name='余额'
            ),
        ),
        migrations.AlterField(
            model_name='account',
            name='initial_balance_amount',
            field=models.DecimalField(
                decimal_places=2, default=0, max_digits=16, verbose_name='初期余额'
            ),
        ),
        migrations.AlterField(
            model_name='client',
            name='arrears_amount',
            field=models.DecimalField(
                decimal_places=2, default=0, max_digits=16, verbose_name='欠款金额'
            ),
        ),
        migrations.AlterField(
            model_name='client',
            name='initial_arrears_amount',
            field=models.DecimalField(
                decimal_places=2, default=0, max_digits=16, verbose_name='初期欠款金额'
            ),
        ),
        migrations.AlterField(
            model_name='client',
            name='credit_limit',
            field=models.DecimalField(
                decimal_places=2,
                default=0,
                help_text='0 表示不限制',
                max_digits=16,
                verbose_name='信用额度',
            ),
        ),
        migrations.AlterField(
            model_name='supplier',
            name='arrears_amount',
            field=models.DecimalField(
                decimal_places=2, default=0, max_digits=16, verbose_name='欠款金额'
            ),
        ),
        migrations.AlterField(
            model_name='supplier',
            name='initial_arrears_amount',
            field=models.DecimalField(
                decimal_places=2, default=0, max_digits=16, verbose_name='初期欠款金额'
            ),
        ),
        migrations.AlterField(
            model_name='supplier',
            name='credit_limit',
            field=models.DecimalField(
                decimal_places=2,
                default=0,
                help_text='0 表示不限制',
                max_digits=16,
                verbose_name='信用额度',
            ),
        ),
    ]
