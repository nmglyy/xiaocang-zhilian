# Generated manually for Meituan groupon write-off

import django.db.models.deletion
import uuid
from decimal import Decimal
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0027_goods_type'),
    ]

    operations = [
        migrations.CreateModel(
            name='PosGrouponWriteOff',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('channel', models.CharField(choices=[('meituan', '美团'), ('douyin', '抖音'), ('internal', '系统订单')], default='meituan', max_length=32, verbose_name='Channel')),
                ('status', models.CharField(choices=[('prepared', '已验券准备'), ('success', '已核销'), ('failed', '失败'), ('cancelled', '已撤销')], default='prepared', max_length=32, verbose_name='Status')),
                ('coupon_code', models.CharField(db_index=True, max_length=64, verbose_name='Coupon code')),
                ('deal_id', models.CharField(blank=True, max_length=64, null=True, verbose_name='Deal id')),
                ('deal_title', models.CharField(blank=True, max_length=256, null=True, verbose_name='Deal title')),
                ('deal_value', models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=12, verbose_name='Deal value')),
                ('buy_price', models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=12, verbose_name='Buy price')),
                ('consume_num', models.IntegerField(default=1, verbose_name='Consume num')),
                ('idempotent', models.CharField(blank=True, max_length=64, null=True, unique=True, verbose_name='Idempotent key')),
                ('poi_id', models.CharField(blank=True, max_length=64, null=True, verbose_name='Poi id')),
                ('sandbox', models.BooleanField(default=False, verbose_name='Sandbox')),
                ('raw_prepare', models.JSONField(blank=True, default=dict, verbose_name='Prepare raw')),
                ('raw_consume', models.JSONField(blank=True, default=dict, verbose_name='Consume raw')),
                ('remark', models.CharField(blank=True, max_length=512, null=True, verbose_name='Remark')),
                ('verified_at', models.DateTimeField(blank=True, null=True, verbose_name='Verified at')),
                ('operator', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='pos_groupon_writeoffs', to='core.user', verbose_name='Operator')),
                ('store', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='groupon_writeoffs', to='core.posstore', verbose_name='Store')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': 'POS Groupon WriteOff',
                'verbose_name_plural': 'POS Groupon WriteOff',
                'db_table': 'pos_groupon_writeoff',
                'ordering': ('-sys_create_datetime',),
            },
        ),
        migrations.AddIndex(
            model_name='posgrouponwriteoff',
            index=models.Index(fields=['channel', 'status'], name='pos_grp_ch_st_idx'),
        ),
        migrations.AddIndex(
            model_name='posgrouponwriteoff',
            index=models.Index(fields=['coupon_code', 'channel'], name='pos_grp_code_ch_idx'),
        ),
    ]
