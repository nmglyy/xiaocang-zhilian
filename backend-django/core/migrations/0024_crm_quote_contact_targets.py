# Generated manually for CRM quote / contact / targets

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0023_crm_activity_collection_extra"),
    ]

    operations = [
        migrations.CreateModel(
            name="CrmContact",
            fields=[
                (
                    "id",
                    models.CharField(
                        default=uuid.uuid4,
                        editable=False,
                        help_text="主键ID",
                        max_length=36,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "sys_create_datetime",
                    models.DateTimeField(auto_now_add=True, db_index=True, help_text="创建时间"),
                ),
                (
                    "sys_update_datetime",
                    models.DateTimeField(auto_now=True, db_index=True, help_text="更新时间"),
                ),
                (
                    "is_deleted",
                    models.BooleanField(db_index=True, default=False, help_text="是否删除（软删除标识）"),
                ),
                (
                    "sort",
                    models.IntegerField(db_index=True, default=0, help_text="排序（数字越大越靠前）"),
                ),
                ("name", models.CharField(max_length=64, verbose_name="姓名")),
                (
                    "phone",
                    models.CharField(blank=True, db_index=True, max_length=32, null=True, verbose_name="手机号"),
                ),
                ("email", models.CharField(blank=True, max_length=128, null=True, verbose_name="邮箱")),
                ("title", models.CharField(blank=True, max_length=64, null=True, verbose_name="职务")),
                (
                    "role",
                    models.CharField(
                        choices=[
                            ("decision", "决策人"),
                            ("buyer", "采购"),
                            ("finance", "财务"),
                            ("tech", "技术"),
                            ("other", "其他"),
                        ],
                        db_index=True,
                        default="other",
                        max_length=16,
                        verbose_name="角色",
                    ),
                ),
                ("is_primary", models.BooleanField(db_index=True, default=False, verbose_name="主联系人")),
                (
                    "wecom_external_userid",
                    models.CharField(
                        blank=True, db_index=True, max_length=128, null=True, verbose_name="企微外部联系人"
                    ),
                ),
                ("remark", models.CharField(blank=True, max_length=256, null=True, verbose_name="备注")),
                (
                    "client",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="crm_contacts",
                        to="core.client",
                        verbose_name="客户",
                    ),
                ),
                (
                    "sys_creator",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text="创建人",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(app_label)s_%(class)s_created",
                        to="core.user",
                    ),
                ),
                (
                    "sys_modifier",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text="修改人",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(app_label)s_%(class)s_modified",
                        to="core.user",
                    ),
                ),
            ],
            options={
                "verbose_name": "CRM联系人",
                "verbose_name_plural": "CRM联系人",
                "db_table": "crm_contact",
            },
        ),
        migrations.CreateModel(
            name="CrmLostReason",
            fields=[
                (
                    "id",
                    models.CharField(
                        default=uuid.uuid4,
                        editable=False,
                        help_text="主键ID",
                        max_length=36,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "sys_create_datetime",
                    models.DateTimeField(auto_now_add=True, db_index=True, help_text="创建时间"),
                ),
                (
                    "sys_update_datetime",
                    models.DateTimeField(auto_now=True, db_index=True, help_text="更新时间"),
                ),
                (
                    "is_deleted",
                    models.BooleanField(db_index=True, default=False, help_text="是否删除（软删除标识）"),
                ),
                (
                    "sort",
                    models.IntegerField(db_index=True, default=0, help_text="排序（数字越大越靠前）"),
                ),
                ("code", models.CharField(max_length=32, unique=True, verbose_name="编码")),
                ("name", models.CharField(max_length=64, verbose_name="名称")),
                ("is_active", models.BooleanField(db_index=True, default=True, verbose_name="启用")),
                (
                    "sys_creator",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text="创建人",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(app_label)s_%(class)s_created",
                        to="core.user",
                    ),
                ),
                (
                    "sys_modifier",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text="修改人",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(app_label)s_%(class)s_modified",
                        to="core.user",
                    ),
                ),
            ],
            options={
                "verbose_name": "CRM输单原因",
                "db_table": "crm_lost_reason",
                "ordering": ("-sort", "sys_create_datetime"),
            },
        ),
        migrations.CreateModel(
            name="CrmOwnerTarget",
            fields=[
                (
                    "id",
                    models.CharField(
                        default=uuid.uuid4,
                        editable=False,
                        help_text="主键ID",
                        max_length=36,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "sys_create_datetime",
                    models.DateTimeField(auto_now_add=True, db_index=True, help_text="创建时间"),
                ),
                (
                    "sys_update_datetime",
                    models.DateTimeField(auto_now=True, db_index=True, help_text="更新时间"),
                ),
                (
                    "is_deleted",
                    models.BooleanField(db_index=True, default=False, help_text="是否删除（软删除标识）"),
                ),
                (
                    "sort",
                    models.IntegerField(db_index=True, default=0, help_text="排序（数字越大越靠前）"),
                ),
                ("year", models.PositiveIntegerField(verbose_name="年")),
                ("month", models.PositiveIntegerField(verbose_name="月")),
                (
                    "amount_target",
                    models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name="金额目标"),
                ),
                (
                    "owner",
                    models.ForeignKey(
                        db_constraint=False,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="crm_owner_targets",
                        to="core.user",
                        verbose_name="负责人",
                    ),
                ),
                (
                    "sys_creator",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text="创建人",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(app_label)s_%(class)s_created",
                        to="core.user",
                    ),
                ),
                (
                    "sys_modifier",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text="修改人",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(app_label)s_%(class)s_modified",
                        to="core.user",
                    ),
                ),
            ],
            options={
                "verbose_name": "CRM销售月目标",
                "db_table": "crm_owner_target",
            },
        ),
        migrations.CreateModel(
            name="CrmQuote",
            fields=[
                (
                    "id",
                    models.CharField(
                        default=uuid.uuid4,
                        editable=False,
                        help_text="主键ID",
                        max_length=36,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "sys_create_datetime",
                    models.DateTimeField(auto_now_add=True, db_index=True, help_text="创建时间"),
                ),
                (
                    "sys_update_datetime",
                    models.DateTimeField(auto_now=True, db_index=True, help_text="更新时间"),
                ),
                (
                    "is_deleted",
                    models.BooleanField(db_index=True, default=False, help_text="是否删除（软删除标识）"),
                ),
                (
                    "sort",
                    models.IntegerField(db_index=True, default=0, help_text="排序（数字越大越靠前）"),
                ),
                (
                    "quote_no",
                    models.CharField(db_index=True, max_length=32, unique=True, verbose_name="报价单号"),
                ),
                ("name", models.CharField(max_length=128, verbose_name="报价标题")),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("draft", "草稿"),
                            ("sent", "已发出"),
                            ("accepted", "已接受"),
                            ("rejected", "已拒绝"),
                            ("expired", "已过期"),
                            ("cancelled", "已作废"),
                        ],
                        db_index=True,
                        default="draft",
                        max_length=16,
                        verbose_name="状态",
                    ),
                ),
                ("valid_until", models.DateField(blank=True, null=True, verbose_name="有效期至")),
                (
                    "amount",
                    models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name="报价总额"),
                ),
                (
                    "contact_name",
                    models.CharField(blank=True, max_length=64, null=True, verbose_name="联系人"),
                ),
                (
                    "contact_phone",
                    models.CharField(blank=True, max_length=32, null=True, verbose_name="联系电话"),
                ),
                ("remark", models.CharField(blank=True, max_length=512, null=True, verbose_name="备注")),
                ("accepted_at", models.DateTimeField(blank=True, null=True, verbose_name="接受时间")),
                ("sent_at", models.DateTimeField(blank=True, null=True, verbose_name="发出时间")),
                (
                    "client",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="crm_quotes",
                        to="core.client",
                        verbose_name="客户",
                    ),
                ),
                (
                    "opportunity",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="quotes",
                        to="core.crmopportunity",
                        verbose_name="关联商机",
                    ),
                ),
                (
                    "owner",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="crm_quotes",
                        to="core.user",
                        verbose_name="负责人",
                    ),
                ),
                (
                    "sales_order",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="crm_quotes",
                        to="core.salesorder",
                        verbose_name="转出销售单",
                    ),
                ),
                (
                    "sys_creator",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text="创建人",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(app_label)s_%(class)s_created",
                        to="core.user",
                    ),
                ),
                (
                    "sys_modifier",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text="修改人",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(app_label)s_%(class)s_modified",
                        to="core.user",
                    ),
                ),
            ],
            options={
                "verbose_name": "CRM报价单",
                "verbose_name_plural": "CRM报价单",
                "db_table": "crm_quote",
                "ordering": ("-sys_create_datetime",),
            },
        ),
        migrations.CreateModel(
            name="CrmQuoteLine",
            fields=[
                (
                    "id",
                    models.CharField(
                        default=uuid.uuid4,
                        editable=False,
                        help_text="主键ID",
                        max_length=36,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "sys_create_datetime",
                    models.DateTimeField(auto_now_add=True, db_index=True, help_text="创建时间"),
                ),
                (
                    "sys_update_datetime",
                    models.DateTimeField(auto_now=True, db_index=True, help_text="更新时间"),
                ),
                (
                    "is_deleted",
                    models.BooleanField(db_index=True, default=False, help_text="是否删除（软删除标识）"),
                ),
                (
                    "sort",
                    models.IntegerField(db_index=True, default=0, help_text="排序（数字越大越靠前）"),
                ),
                ("goods_name", models.CharField(max_length=128, verbose_name="商品名称快照")),
                ("quantity", models.DecimalField(decimal_places=4, max_digits=14, verbose_name="数量")),
                ("price", models.DecimalField(decimal_places=2, max_digits=12, verbose_name="单价")),
                (
                    "discount_rate",
                    models.DecimalField(decimal_places=2, default=0, max_digits=8, verbose_name="折扣率%"),
                ),
                (
                    "tax_rate",
                    models.DecimalField(decimal_places=2, default=0, max_digits=8, verbose_name="税率%"),
                ),
                (
                    "discount_amount",
                    models.DecimalField(decimal_places=2, default=0, max_digits=12, verbose_name="折扣额"),
                ),
                (
                    "tax_amount",
                    models.DecimalField(decimal_places=2, default=0, max_digits=12, verbose_name="税额"),
                ),
                (
                    "total_amount",
                    models.DecimalField(decimal_places=2, default=0, max_digits=12, verbose_name="行金额"),
                ),
                ("line_no", models.PositiveIntegerField(default=1, verbose_name="行号")),
                ("remark", models.CharField(blank=True, max_length=256, null=True, verbose_name="备注")),
                (
                    "goods",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="crm_quote_lines",
                        to="core.goods",
                        verbose_name="商品",
                    ),
                ),
                (
                    "quote",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="lines",
                        to="core.crmquote",
                        verbose_name="报价单",
                    ),
                ),
                (
                    "unit",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="crm_quote_lines",
                        to="core.goodsunit",
                        verbose_name="单位",
                    ),
                ),
                (
                    "sys_creator",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text="创建人",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(app_label)s_%(class)s_created",
                        to="core.user",
                    ),
                ),
                (
                    "sys_modifier",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text="修改人",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(app_label)s_%(class)s_modified",
                        to="core.user",
                    ),
                ),
            ],
            options={
                "verbose_name": "CRM报价明细",
                "verbose_name_plural": "CRM报价明细",
                "db_table": "crm_quote_line",
                "ordering": ("line_no", "sys_create_datetime"),
            },
        ),
        migrations.AddField(
            model_name="crmopportunity",
            name="lost_reason_code",
            field=models.CharField(
                blank=True, db_index=True, max_length=32, null=True, verbose_name="输单原因编码"
            ),
        ),
        migrations.AddIndex(
            model_name="crmcontact",
            index=models.Index(fields=["client", "is_deleted"], name="crm_contact_client__2882b1_idx"),
        ),
        migrations.AddIndex(
            model_name="crmcontact",
            index=models.Index(fields=["client", "is_primary"], name="crm_contact_client__7cf9fe_idx"),
        ),
        migrations.AddConstraint(
            model_name="crmownertarget",
            constraint=models.UniqueConstraint(
                fields=("owner", "year", "month"), name="uniq_crm_owner_target_month"
            ),
        ),
        migrations.AddIndex(
            model_name="crmquote",
            index=models.Index(fields=["status", "owner"], name="crm_quote_status_f79a28_idx"),
        ),
        migrations.AddIndex(
            model_name="crmquote",
            index=models.Index(fields=["client", "is_deleted"], name="crm_quote_client__87491a_idx"),
        ),
        migrations.AddIndex(
            model_name="crmquote",
            index=models.Index(fields=["opportunity", "is_deleted"], name="crm_quote_opportu_e07b84_idx"),
        ),
    ]
