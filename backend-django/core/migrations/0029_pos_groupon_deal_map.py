# Generated manually for groupon deal → goods mapping

import django.db.models.deletion
import uuid
from decimal import Decimal
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0028_pos_groupon_writeoff'),
    ]

    operations = [
        migrations.AddField(
            model_name='posgrouponwriteoff',
            name='goods',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='groupon_writeoffs', to='core.goods', verbose_name='Mapped goods'),
        ),
        migrations.AddField(
            model_name='posgrouponwriteoff',
            name='goods_name',
            field=models.CharField(blank=True, max_length=128, null=True, verbose_name='Goods name snapshot'),
        ),
        migrations.AddField(
            model_name='posgrouponwriteoff',
            name='goods_qty',
            field=models.DecimalField(decimal_places=4, default=Decimal('1'), max_digits=14, verbose_name='Goods qty'),
        ),
        migrations.CreateModel(
            name='PosGrouponDealMap',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('channel', models.CharField(choices=[('meituan', '美团'), ('douyin', '抖音')], db_index=True, max_length=32, verbose_name='Channel')),
                ('deal_id', models.CharField(db_index=True, max_length=64, verbose_name='Platform deal/sku id')),
                ('deal_title', models.CharField(blank=True, max_length=256, null=True, verbose_name='Platform deal title')),
                ('quantity', models.DecimalField(decimal_places=4, default=Decimal('1'), max_digits=14, verbose_name='Quantity per coupon')),
                ('is_active', models.BooleanField(default=True, verbose_name='Active')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='Remark')),
                ('goods', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='groupon_deal_maps', to='core.goods', verbose_name='Goods')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': 'POS Groupon Deal Map',
                'verbose_name_plural': 'POS Groupon Deal Map',
                'db_table': 'pos_groupon_deal_map',
                'ordering': ('channel', 'deal_id'),
            },
        ),
        migrations.AddConstraint(
            model_name='posgroupondealmap',
            constraint=models.UniqueConstraint(fields=('channel', 'deal_id'), name='uniq_groupon_channel_deal'),
        ),
    ]
