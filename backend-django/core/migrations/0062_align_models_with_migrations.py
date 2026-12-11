# 补齐「模型已改、迁移未建」的历史漂移，让测试库/新库能建出与模型一致的表结构。
#
# 这些改动在 HEAD 上就存在（Goods.input_tax/output_tax、TaxRate、TaxInvoice 的
# 认证与勾稽字段、各单据明细的 tax_profile 等），但一直没有任何迁移文件，
# 导致 migration 建出来的库缺列，任何触碰这些模型的用例都会报
# `column "input_tax_id" does not exist`。
#
# 含大量索引重命名与 choices 变更，均为 Django 自动比对生成。
import django.db.models.deletion
import uuid
from django.db import migrations, models


def _column_exists(schema_editor, table, column):
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name = %s AND column_name = %s
            """,
            [table, column],
        )
        return cursor.fetchone() is not None


def _index_exists(schema_editor, index_name):
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT 1 FROM pg_indexes
            WHERE schemaname = current_schema() AND indexname = %s
            """,
            [index_name],
        )
        return cursor.fetchone() is not None


def _add_column_sql(schema_editor, table, column, ddl):
    if _column_exists(schema_editor, table, column):
        return
    schema_editor.execute(f'ALTER TABLE "{table}" ADD COLUMN {ddl}')


def _ensure_tax_invoice_extra(apps, schema_editor):
    _add_column_sql(schema_editor, 'erp_tax_invoice', 'certified_at', 'certified_at timestamptz NULL')
    _add_column_sql(schema_editor, 'erp_tax_invoice', 'certify_period', 'certify_period varchar(7) NULL')
    _add_column_sql(
        schema_editor,
        'erp_tax_invoice',
        'certify_voucher_id',
        'certify_voucher_id varchar(36) NULL',
    )
    _add_column_sql(
        schema_editor,
        'erp_tax_invoice',
        'deductible',
        'deductible boolean NOT NULL DEFAULT false',
    )
    _add_column_sql(
        schema_editor,
        'erp_tax_invoice',
        'match_diff_amount',
        'match_diff_amount numeric(14,2) NOT NULL DEFAULT 0',
    )
    _add_column_sql(
        schema_editor,
        'erp_tax_invoice',
        'match_message',
        'match_message varchar(512) NULL',
    )
    _add_column_sql(
        schema_editor,
        'erp_tax_invoice',
        'match_status',
        "match_status varchar(16) NOT NULL DEFAULT 'none'",
    )


def _ensure_tax_rate_audit(apps, schema_editor):
    _add_column_sql(schema_editor, 'erp_tax_rate', 'sys_creator_id', 'sys_creator_id varchar(36) NULL')
    _add_column_sql(schema_editor, 'erp_tax_rate', 'sys_modifier_id', 'sys_modifier_id varchar(36) NULL')


def _ensure_tax_invoice_indexes(apps, schema_editor):
    if not _index_exists(schema_editor, 'erp_tax_inv_certify_5388c4_idx'):
        schema_editor.execute(
            'CREATE INDEX erp_tax_inv_certify_5388c4_idx ON erp_tax_invoice (certify_period)'
        )
    if not _index_exists(schema_editor, 'erp_tax_inv_match_s_2bcd96_idx'):
        schema_editor.execute(
            'CREATE INDEX erp_tax_inv_match_s_2bcd96_idx ON erp_tax_invoice (match_status)'
        )


def _ensure_goods_tax_fks(apps, schema_editor):
    _add_column_sql(schema_editor, 'goods', 'input_tax_id', 'input_tax_id varchar(36) NULL')
    _add_column_sql(schema_editor, 'goods', 'output_tax_id', 'output_tax_id varchar(36) NULL')
    for table in (
        'purchase_in_item',
        'purchase_order_item',
        'purchase_return_item',
        'sales_order_item',
        'sales_out_item',
        'sales_return_item',
    ):
        _add_column_sql(schema_editor, table, 'tax_profile_id', 'tax_profile_id varchar(36) NULL')


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0061_finance_p1_finance_audit_log'),
    ]

    operations = [
        # 生产库早已手工/历史脚本建过 erp_tax_rate，CreateModel 会 DuplicateTable。
        # 仅同步 Django state；缺表时再真正建表。
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name='TaxRate',
                    fields=[
                        ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                        ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                        ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                        ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                        ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                        ('name', models.CharField(max_length=64, verbose_name='名称')),
                        ('rate', models.DecimalField(decimal_places=2, default=0, max_digits=8, verbose_name='税率(%)')),
                        ('price_includes_tax', models.BooleanField(default=False, verbose_name='标价含税')),
                        ('is_active', models.BooleanField(default=True, verbose_name='启用')),
                        ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                    ],
                    options={
                        'verbose_name': '税率',
                        'verbose_name_plural': '税率',
                        'db_table': 'erp_tax_rate',
                        'ordering': ('rate', 'name'),
                    },
                ),
            ],
            database_operations=[
                migrations.RunSQL(
                    sql="""
                    CREATE TABLE IF NOT EXISTS erp_tax_rate (
                        id varchar(36) NOT NULL PRIMARY KEY,
                        sys_create_datetime timestamptz NOT NULL,
                        sys_update_datetime timestamptz NOT NULL,
                        is_deleted boolean NOT NULL DEFAULT false,
                        sort integer NOT NULL DEFAULT 0,
                        name varchar(64) NOT NULL,
                        rate numeric(8,2) NOT NULL DEFAULT 0,
                        price_includes_tax boolean NOT NULL DEFAULT false,
                        is_active boolean NOT NULL DEFAULT true,
                        remark varchar(256) NULL
                    );
                    """,
                    reverse_sql=migrations.RunSQL.noop,
                ),
            ],
        ),
        migrations.AlterModelOptions(
            name='workflowapprovalnotifylog',
            options={'ordering': ['-sys_create_datetime']},
        ),
        migrations.RemoveIndex(
            model_name='crmaccountprofile',
            name='crm_acct_pool_entered_idx',
        ),
        migrations.RenameIndex(
            model_name='accountsubjectmap',
            new_name='erp_account_target_1ce06e_idx',
            old_name='erp_account_target_7a1e2d_idx',
        ),
        migrations.RenameIndex(
            model_name='aisession',
            new_name='ai_session_user_id_9b0937_idx',
            old_name='ai_session_user_id_4f1a2c_idx',
        ),
        migrations.RenameIndex(
            model_name='aisession',
            new_name='ai_session_busines_ac3bbf_idx',
            old_name='ai_session_busines_7c3d1e_idx',
        ),
        migrations.RenameIndex(
            model_name='crmactivity',
            new_name='crm_activit_related_38f0f9_idx',
            old_name='crm_act_related_idx',
        ),
        migrations.RenameIndex(
            model_name='crmactivity',
            new_name='crm_activit_activit_eb623e_idx',
            old_name='crm_act_type_status_idx',
        ),
        migrations.RenameIndex(
            model_name='crmactivity',
            new_name='crm_activit_due_at_e6814d_idx',
            old_name='crm_act_due_status_owner_idx',
        ),
        migrations.RenameIndex(
            model_name='crmlead',
            new_name='crm_lead_status_a842f0_idx',
            old_name='crm_lead_status_owner_idx',
        ),
        migrations.RenameIndex(
            model_name='crmlead',
            new_name='crm_lead_phone_0dabf1_idx',
            old_name='crm_lead_phone_del_idx',
        ),
        migrations.RenameIndex(
            model_name='crmnotifylog',
            new_name='crm_notify__intent_0c8b8b_idx',
            old_name='crm_notify__intent_7a2c1d_idx',
        ),
        migrations.RenameIndex(
            model_name='crmopportunity',
            new_name='crm_opportu_status_0bfded_idx',
            old_name='crm_opp_status_owner_idx',
        ),
        migrations.RenameIndex(
            model_name='crmopportunity',
            new_name='crm_opportu_client__c377da_idx',
            old_name='crm_opp_client_del_idx',
        ),
        migrations.RenameIndex(
            model_name='crmticket',
            new_name='crm_ticket_status_211147_idx',
            old_name='crm_ticket_status_a_idx',
        ),
        migrations.RenameIndex(
            model_name='crmticket',
            new_name='crm_ticket_client__236718_idx',
            old_name='crm_ticket_client__idx',
        ),
        migrations.RenameIndex(
            model_name='crmticket',
            new_name='crm_ticket_ticket__5d8788_idx',
            old_name='crm_ticket_ticket__idx',
        ),
        migrations.RenameIndex(
            model_name='crmwecomeventlog',
            new_name='crm_wecom_e_change__c85bf4_idx',
            old_name='crm_wecom_evt_type_dt_idx',
        ),
        migrations.RenameIndex(
            model_name='crmwecomeventlog',
            new_name='crm_wecom_e_status_240d56_idx',
            old_name='crm_wecom_evt_status_dt_idx',
        ),
        migrations.RenameIndex(
            model_name='financesynclog',
            new_name='erp_finance_status_7021f3_idx',
            old_name='erp_finance_status_3c4b1a_idx',
        ),
        migrations.RenameIndex(
            model_name='financesynclog',
            new_name='erp_finance_externa_83938a_idx',
            old_name='erp_finance_externa_8d2f0c_idx',
        ),
        migrations.RenameIndex(
            model_name='goodscategory',
            new_name='goods_categ_parent__cd10e4_idx',
            old_name='goods_categ_parent__idx',
        ),
        migrations.RenameIndex(
            model_name='inventoryhealthalert',
            new_name='inventory_h_status_090f5e_idx',
            old_name='inventory_h_status_7a0c8d_idx',
        ),
        migrations.RenameIndex(
            model_name='inventoryhealthalert',
            new_name='inventory_h_goods_i_24ccb0_idx',
            old_name='inventory_h_goods_i_8f2a1b_idx',
        ),
        migrations.RenameIndex(
            model_name='posgrouponwriteoff',
            new_name='pos_groupon_channel_e3c8df_idx',
            old_name='pos_grp_ch_st_idx',
        ),
        migrations.RenameIndex(
            model_name='posgrouponwriteoff',
            new_name='pos_groupon_coupon__1ab214_idx',
            old_name='pos_grp_code_ch_idx',
        ),
        migrations.RenameIndex(
            model_name='workflowapprovalnotifylog',
            new_name='workflow_ap_ticket__ad8e24_idx',
            old_name='workflow_ap_ticket__7b1c2a_idx',
        ),
        migrations.RenameIndex(
            model_name='workflowapprovalnotifylog',
            new_name='workflow_ap_approva_0564c4_idx',
            old_name='workflow_ap_approva_9c4e1d_idx',
        ),
        # 注意：makemigrations 原本还生成了
        #   migrations.RemoveField(model_name='crmwecomtransferlog', name='remark')
        # 该操作会 DROP 列、不可回滚，且不属于财务范围，已刻意剔除留待负责人确认。
        # 认证/勾稽列在生产库已存在，幂等补齐。
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddField(
                    model_name='taxinvoice',
                    name='certified_at',
                    field=models.DateTimeField(blank=True, null=True, verbose_name='认证时间'),
                ),
                migrations.AddField(
                    model_name='taxinvoice',
                    name='certify_period',
                    field=models.CharField(blank=True, max_length=7, null=True, verbose_name='认证所属期'),
                ),
                migrations.AddField(
                    model_name='taxinvoice',
                    name='certify_voucher',
                    field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='tax_invoice_certifies', to='core.voucher', verbose_name='认证结转凭证'),
                ),
                migrations.AddField(
                    model_name='taxinvoice',
                    name='deductible',
                    field=models.BooleanField(default=False, verbose_name='可抵扣'),
                ),
                migrations.AddField(
                    model_name='taxinvoice',
                    name='match_diff_amount',
                    field=models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name='勾稽差额'),
                ),
                migrations.AddField(
                    model_name='taxinvoice',
                    name='match_message',
                    field=models.CharField(blank=True, max_length=512, null=True, verbose_name='勾稽说明'),
                ),
                migrations.AddField(
                    model_name='taxinvoice',
                    name='match_status',
                    field=models.CharField(choices=[('none', '未勾稽'), ('matched', '勾稽通过'), ('diff', '金额差异'), ('forced', '强制通过')], default='none', max_length=16, verbose_name='勾稽状态'),
                ),
            ],
            database_operations=[
                migrations.RunPython(_ensure_tax_invoice_extra, migrations.RunPython.noop),
            ],
        ),
        migrations.AlterField(
            model_name='accountsubjectmap',
            name='is_deleted',
            field=models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）'),
        ),
        migrations.AlterField(
            model_name='accountsubjectmap',
            name='sort',
            field=models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）'),
        ),
        migrations.AlterField(
            model_name='crmassignrule',
            name='sys_creator',
            field=models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user'),
        ),
        migrations.AlterField(
            model_name='crmassignrule',
            name='sys_modifier',
            field=models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user'),
        ),
        migrations.AlterField(
            model_name='crmwecomcorptag',
            name='remark',
            field=models.CharField(blank=True, max_length=256, null=True, verbose_name='备注'),
        ),
        migrations.AlterField(
            model_name='crmwecomgroupchat',
            name='sys_creator',
            field=models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user'),
        ),
        migrations.AlterField(
            model_name='crmwecomgroupchat',
            name='sys_modifier',
            field=models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user'),
        ),
        migrations.AlterField(
            model_name='crmwecomgroupjoinway',
            name='sys_creator',
            field=models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user'),
        ),
        migrations.AlterField(
            model_name='crmwecomgroupjoinway',
            name='sys_modifier',
            field=models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user'),
        ),
        migrations.AlterField(
            model_name='crmwecommasstask',
            name='sys_creator',
            field=models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user'),
        ),
        migrations.AlterField(
            model_name='crmwecommasstask',
            name='sys_modifier',
            field=models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user'),
        ),
        migrations.AlterField(
            model_name='crmwecommomenttask',
            name='sys_creator',
            field=models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user'),
        ),
        migrations.AlterField(
            model_name='crmwecommomenttask',
            name='sys_modifier',
            field=models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user'),
        ),
        migrations.AlterField(
            model_name='financesynclog',
            name='is_deleted',
            field=models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）'),
        ),
        migrations.AlterField(
            model_name='financesynclog',
            name='sort',
            field=models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）'),
        ),
        migrations.AlterField(
            model_name='poscustomer',
            name='level',
            field=models.CharField(choices=[('normal', '普通客户'), ('silver', '银卡会员'), ('gold', '金卡会员'), ('platinum', '白金会员'), ('diamond', '钻石会员')], default='normal', max_length=32, verbose_name='Customer level'),
        ),
        migrations.AlterField(
            model_name='posgrouponwriteoff',
            name='id',
            field=models.CharField(default=uuid.uuid4, editable=False, max_length=36, primary_key=True, serialize=False),
        ),
        migrations.AlterField(
            model_name='state',
            name='label',
            field=models.TextField(blank=True, default='{}', help_text='json格式，由调用方根据实际定制需求自行确定；审批流设计器会把整棵流程树缓存在初始状态的label中', verbose_name='状态标签'),
        ),
        migrations.AlterField(
            model_name='taxinvoice',
            name='status',
            field=models.CharField(choices=[('draft', '草稿'), ('registered', '已登记'), ('issued', '已开具/已收票'), ('matched', '已勾稽'), ('certified', '已认证'), ('void', '已作废')], default='draft', max_length=16, verbose_name='状态'),
        ),
        migrations.AlterField(
            model_name='taxinvoiceattachment',
            name='is_deleted',
            field=models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）'),
        ),
        migrations.AlterField(
            model_name='taxinvoiceattachment',
            name='sort',
            field=models.IntegerField(default=0, verbose_name='排序'),
        ),
        migrations.AlterField(
            model_name='ticketapprovalbatch',
            name='approver_type_id',
            field=models.IntegerField(default=1, help_text='1.个人,2.多人,3.部门,4.角色,5.上级部门经理,6.发起人,7.本级部门负责人', verbose_name='审批人类型'),
        ),
        migrations.AlterField(
            model_name='ticketapprovalrecord',
            name='approver_type_id',
            field=models.IntegerField(default=1, help_text='1.个人,2.多人,3.部门,4.角色,5.上级部门经理,6.发起人,7.本级部门负责人', verbose_name='审批人类型'),
        ),
        migrations.AlterField(
            model_name='workflowapprovalnotifylog',
            name='is_deleted',
            field=models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）'),
        ),
        migrations.AlterField(
            model_name='workflowapprovalnotifylog',
            name='sort',
            field=models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）'),
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddIndex(
                    model_name='taxinvoice',
                    index=models.Index(fields=['certify_period'], name='erp_tax_inv_certify_5388c4_idx'),
                ),
                migrations.AddIndex(
                    model_name='taxinvoice',
                    index=models.Index(fields=['match_status'], name='erp_tax_inv_match_s_2bcd96_idx'),
                ),
            ],
            database_operations=[
                migrations.RunPython(_ensure_tax_invoice_indexes, migrations.RunPython.noop),
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddField(
                    model_name='taxrate',
                    name='sys_creator',
                    field=models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user'),
                ),
                migrations.AddField(
                    model_name='taxrate',
                    name='sys_modifier',
                    field=models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user'),
                ),
            ],
            database_operations=[
                migrations.RunPython(_ensure_tax_rate_audit, migrations.RunPython.noop),
            ],
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddField(
                    model_name='goods',
                    name='input_tax',
                    field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='input_goods', to='core.taxrate', verbose_name='进项税'),
                ),
                migrations.AddField(
                    model_name='goods',
                    name='output_tax',
                    field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='output_goods', to='core.taxrate', verbose_name='销项税'),
                ),
                migrations.AddField(
                    model_name='purchaseinitem',
                    name='tax_profile',
                    field=models.ForeignKey(blank=True, db_constraint=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='core.taxrate', verbose_name='税率档案'),
                ),
                migrations.AddField(
                    model_name='purchaseorderitem',
                    name='tax_profile',
                    field=models.ForeignKey(blank=True, db_constraint=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='core.taxrate', verbose_name='税率档案'),
                ),
                migrations.AddField(
                    model_name='purchasereturnitem',
                    name='tax_profile',
                    field=models.ForeignKey(blank=True, db_constraint=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='core.taxrate', verbose_name='税率档案'),
                ),
                migrations.AddField(
                    model_name='salesorderitem',
                    name='tax_profile',
                    field=models.ForeignKey(blank=True, db_constraint=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='core.taxrate', verbose_name='税率档案'),
                ),
                migrations.AddField(
                    model_name='salesoutitem',
                    name='tax_profile',
                    field=models.ForeignKey(blank=True, db_constraint=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='core.taxrate', verbose_name='税率档案'),
                ),
                migrations.AddField(
                    model_name='salesreturnitem',
                    name='tax_profile',
                    field=models.ForeignKey(blank=True, db_constraint=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='core.taxrate', verbose_name='税率档案'),
                ),
            ],
            database_operations=[
                migrations.RunPython(_ensure_goods_tax_fks, migrations.RunPython.noop),
            ],
        ),
    ]
