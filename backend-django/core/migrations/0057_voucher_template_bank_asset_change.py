# -*- coding: utf-8 -*-
"""凭证模板、银行对账单、固定资产变动。"""

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0056_account_book_backfill'),
    ]

    operations = [
        migrations.CreateModel(
            name='VoucherTemplate',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('name', models.CharField(max_length=128, verbose_name='模板名称')),
                ('voucher_word', models.CharField(default='记', max_length=8, verbose_name='凭证字')),
                ('summary', models.CharField(blank=True, default='', max_length=256, verbose_name='默认摘要')),
                ('entries', models.JSONField(blank=True, default=list, verbose_name='分录模板')),
                ('is_enabled', models.BooleanField(default=True)),
                ('book', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='voucher_templates', to='core.accountbook')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '凭证模板',
                'verbose_name_plural': '凭证模板',
                'db_table': 'erp_voucher_template',
                'ordering': ('name',),
            },
        ),
        migrations.CreateModel(
            name='BankStatementLine',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('entry_date', models.DateField(verbose_name='对账日期')),
                ('direction', models.CharField(choices=[('in', '收入'), ('out', '支出')], max_length=8, verbose_name='收支')),
                ('amount', models.DecimalField(decimal_places=2, max_digits=14, verbose_name='金额')),
                ('summary', models.CharField(blank=True, default='', max_length=256, verbose_name='摘要')),
                ('counterparty', models.CharField(blank=True, default='', max_length=128, verbose_name='对方')),
                ('bank_account_name', models.CharField(blank=True, default='', max_length=128, verbose_name='银行账户')),
                ('is_matched', models.BooleanField(db_index=True, default=False, verbose_name='已勾对')),
                ('remark', models.CharField(blank=True, max_length=256, null=True)),
                ('book', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='bank_statements', to='core.accountbook')),
                ('matched_journal', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='bank_matches', to='core.journalentry', verbose_name='勾对日记账')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '银行对账单',
                'verbose_name_plural': '银行对账单',
                'db_table': 'erp_bank_statement_line',
                'ordering': ('-entry_date', '-sys_create_datetime'),
            },
        ),
        migrations.CreateModel(
            name='FixedAssetChange',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('change_type', models.CharField(choices=[('purchase', '购入'), ('dispose', '清理'), ('transfer', '调拨')], max_length=16)),
                ('change_date', models.DateField(verbose_name='变动日期')),
                ('amount', models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name='金额')),
                ('dept_name', models.CharField(blank=True, default='', max_length=128, verbose_name='部门')),
                ('remark', models.CharField(blank=True, max_length=256, null=True)),
                ('asset', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='changes', to='core.fixedasset')),
                ('book', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='asset_changes', to='core.accountbook')),
                ('voucher', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='asset_changes', to='core.voucher')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '固定资产变动',
                'verbose_name_plural': '固定资产变动',
                'db_table': 'erp_fixed_asset_change',
                'ordering': ('-change_date',),
            },
        ),
    ]
