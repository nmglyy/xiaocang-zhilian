# Generated manually: groupon writeoff → POS sale + stock sync fields

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0029_pos_groupon_deal_map'),
    ]

    operations = [
        migrations.AddField(
            model_name='posgrouponwriteoff',
            name='pos_order',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='groupon_writeoffs', to='core.posorder', verbose_name='POS order'),
        ),
        migrations.AddField(
            model_name='posgrouponwriteoff',
            name='stock_synced',
            field=models.BooleanField(default=False, verbose_name='Stock synced'),
        ),
        migrations.AlterField(
            model_name='pospayment',
            name='payment_method',
            field=models.CharField(choices=[('cash', '现金'), ('alipay', '支付宝'), ('wechat', '微信'), ('card', '银行卡'), ('credit', '信用额度'), ('member_balance', '会员余额'), ('groupon', '团购券'), ('other', '其他')], max_length=32, verbose_name='Payment method'),
        ),
    ]
