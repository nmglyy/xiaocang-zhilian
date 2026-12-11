# Generated manually for POS stored-value balance

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0008_pos_payment_idempotency'),
    ]

    operations = [
        migrations.AddField(
            model_name='poscustomer',
            name='balance',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=12, verbose_name='Stored balance'),
        ),
        migrations.AlterField(
            model_name='posorder',
            name='order_type',
            field=models.CharField(
                choices=[
                    ('retail', '零售'),
                    ('wholesale', '批发'),
                    ('vip', '会员'),
                    ('groupon', '团购'),
                    ('recharge', '储值充值'),
                ],
                default='retail',
                max_length=32,
                verbose_name='Order type',
            ),
        ),
        migrations.CreateModel(
            name='PosBalanceRecord',
            fields=[
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('id', models.CharField(default=uuid.uuid4, editable=False, max_length=36, primary_key=True, serialize=False)),
                ('change_type', models.CharField(choices=[('recharge', '充值'), ('consume', '消费'), ('refund', '退款退回'), ('adjust', '调整'), ('bonus', '充值赠送')], max_length=32, verbose_name='Change type')),
                ('change_amount', models.DecimalField(decimal_places=2, max_digits=12, verbose_name='Change amount')),
                ('balance_before', models.DecimalField(decimal_places=2, max_digits=12, verbose_name='Balance before')),
                ('balance_after', models.DecimalField(decimal_places=2, max_digits=12, verbose_name='Balance after')),
                ('reference_no', models.CharField(blank=True, max_length=64, null=True, verbose_name='Reference no')),
                ('remark', models.CharField(blank=True, max_length=512, null=True, verbose_name='Remark')),
                ('client', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='pos_balance_records', to='core.client', verbose_name='Client')),
                ('operator', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='pos_balance_records', to='core.user', verbose_name='Operator')),
                ('order', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='balance_records', to='core.posorder', verbose_name='POS order')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': 'POS Balance Record',
                'verbose_name_plural': 'POS Balance Record',
                'db_table': 'pos_balance_record',
                'ordering': ('-sys_create_datetime',),
            },
        ),
    ]
