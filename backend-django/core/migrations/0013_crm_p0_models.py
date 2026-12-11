# Generated manually for CRM P0 models — aligned with RootModel / 0001_initial

import django.db.models.deletion
from django.db import migrations, models
import uuid


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0012_goods_category_parent"),
    ]

    operations = [
        migrations.CreateModel(
            name="CrmOpportunityStage",
            fields=[
                ("id", models.CharField(default=uuid.uuid4, editable=False, help_text="主键ID", max_length=36, primary_key=True, serialize=False)),
                ("sys_create_datetime", models.DateTimeField(auto_now_add=True, db_index=True, help_text="创建时间")),
                ("sys_update_datetime", models.DateTimeField(auto_now=True, db_index=True, help_text="更新时间")),
                ("is_deleted", models.BooleanField(db_index=True, default=False, help_text="是否删除（软删除标识）")),
                ("sort", models.IntegerField(db_index=True, default=0, help_text="排序（数字越大越靠前）")),
                ("code", models.CharField(max_length=32, unique=True, verbose_name="阶段编码")),
                ("name", models.CharField(max_length=64, verbose_name="阶段名称")),
                ("win_rate", models.DecimalField(decimal_places=2, default=0, max_digits=5, verbose_name="默认赢单率%")),
                ("is_won", models.BooleanField(default=False, verbose_name="是否赢单阶段")),
                ("is_lost", models.BooleanField(default=False, verbose_name="是否输单阶段")),
                ("is_active", models.BooleanField(default=True, verbose_name="启用")),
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
                "verbose_name": "CRM商机阶段",
                "db_table": "crm_opportunity_stage",
                "ordering": ("-sort", "sys_create_datetime"),
            },
        ),
        migrations.CreateModel(
            name="CrmLead",
            fields=[
                ("id", models.CharField(default=uuid.uuid4, editable=False, help_text="主键ID", max_length=36, primary_key=True, serialize=False)),
                ("sys_create_datetime", models.DateTimeField(auto_now_add=True, db_index=True, help_text="创建时间")),
                ("sys_update_datetime", models.DateTimeField(auto_now=True, db_index=True, help_text="更新时间")),
                ("is_deleted", models.BooleanField(db_index=True, default=False, help_text="是否删除（软删除标识）")),
                ("sort", models.IntegerField(db_index=True, default=0, help_text="排序（数字越大越靠前）")),
                ("name", models.CharField(max_length=64, verbose_name="联系人/线索名")),
                ("company", models.CharField(blank=True, max_length=128, null=True, verbose_name="公司")),
                ("phone", models.CharField(blank=True, db_index=True, max_length=32, null=True, verbose_name="手机号")),
                ("email", models.CharField(blank=True, max_length=128, null=True, verbose_name="邮箱")),
                (
                    "source",
                    models.CharField(
                        choices=[
                            ("manual", "手工录入"),
                            ("import", "导入"),
                            ("wecom", "企业微信"),
                            ("outbound", "外呼"),
                            ("referral", "转介绍"),
                            ("store", "门店"),
                            ("other", "其他"),
                        ],
                        default="manual",
                        max_length=32,
                        verbose_name="来源",
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[("open", "跟进中"), ("converted", "已转化"), ("discarded", "已废弃")],
                        db_index=True,
                        default="open",
                        max_length=16,
                        verbose_name="状态",
                    ),
                ),
                ("intent_category", models.CharField(blank=True, max_length=128, null=True, verbose_name="意向品类")),
                ("budget", models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True, verbose_name="预算")),
                ("discard_reason", models.CharField(blank=True, max_length=256, null=True, verbose_name="废弃原因")),
                ("remark", models.CharField(blank=True, max_length=512, null=True, verbose_name="备注")),
                ("last_follow_at", models.DateTimeField(blank=True, null=True, verbose_name="最近跟进时间")),
                ("next_follow_at", models.DateTimeField(blank=True, null=True, verbose_name="下次跟进时间")),
                (
                    "client",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="crm_leads",
                        to="core.client",
                        verbose_name="转化客户",
                    ),
                ),
                (
                    "owner",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="crm_leads",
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
                "verbose_name": "CRM线索",
                "verbose_name_plural": "CRM线索",
                "db_table": "crm_lead",
            },
        ),
        migrations.CreateModel(
            name="CrmAccountProfile",
            fields=[
                ("id", models.CharField(default=uuid.uuid4, editable=False, help_text="主键ID", max_length=36, primary_key=True, serialize=False)),
                ("sys_create_datetime", models.DateTimeField(auto_now_add=True, db_index=True, help_text="创建时间")),
                ("sys_update_datetime", models.DateTimeField(auto_now=True, db_index=True, help_text="更新时间")),
                ("is_deleted", models.BooleanField(db_index=True, default=False, help_text="是否删除（软删除标识）")),
                ("sort", models.IntegerField(db_index=True, default=0, help_text="排序（数字越大越靠前）")),
                (
                    "source",
                    models.CharField(
                        choices=[
                            ("manual", "手工录入"),
                            ("import", "导入"),
                            ("wecom", "企业微信"),
                            ("outbound", "外呼"),
                            ("referral", "转介绍"),
                            ("store", "门店"),
                            ("other", "其他"),
                        ],
                        default="manual",
                        max_length=32,
                        verbose_name="来源",
                    ),
                ),
                (
                    "stage",
                    models.CharField(
                        choices=[
                            ("prospect", "潜客"),
                            ("intent", "意向"),
                            ("won", "成交"),
                            ("dormant", "沉睡"),
                            ("lost", "流失"),
                        ],
                        default="prospect",
                        max_length=32,
                        verbose_name="生命周期",
                    ),
                ),
                (
                    "pool_status",
                    models.CharField(
                        choices=[("private", "私海"), ("public", "公海")],
                        default="private",
                        max_length=16,
                        verbose_name="公私海",
                    ),
                ),
                ("tags", models.JSONField(blank=True, default=list, verbose_name="标签")),
                (
                    "wecom_external_userid",
                    models.CharField(blank=True, db_index=True, max_length=128, null=True, verbose_name="企微外部联系人"),
                ),
                ("last_follow_at", models.DateTimeField(blank=True, null=True, verbose_name="最近跟进时间")),
                ("next_follow_at", models.DateTimeField(blank=True, null=True, verbose_name="下次跟进时间")),
                ("remark", models.CharField(blank=True, max_length=512, null=True, verbose_name="备注")),
                (
                    "client",
                    models.OneToOneField(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="crm_profile",
                        to="core.client",
                        verbose_name="客户",
                    ),
                ),
                (
                    "owner",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="crm_owned_accounts",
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
                "verbose_name": "CRM客户档案",
                "verbose_name_plural": "CRM客户档案",
                "db_table": "crm_account_profile",
            },
        ),
        migrations.CreateModel(
            name="CrmOpportunity",
            fields=[
                ("id", models.CharField(default=uuid.uuid4, editable=False, help_text="主键ID", max_length=36, primary_key=True, serialize=False)),
                ("sys_create_datetime", models.DateTimeField(auto_now_add=True, db_index=True, help_text="创建时间")),
                ("sys_update_datetime", models.DateTimeField(auto_now=True, db_index=True, help_text="更新时间")),
                ("is_deleted", models.BooleanField(db_index=True, default=False, help_text="是否删除（软删除标识）")),
                ("sort", models.IntegerField(db_index=True, default=0, help_text="排序（数字越大越靠前）")),
                ("name", models.CharField(max_length=128, verbose_name="商机名称")),
                ("amount", models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name="预计金额")),
                ("win_rate", models.DecimalField(decimal_places=2, default=0, max_digits=5, verbose_name="赢单率%")),
                ("expected_close_date", models.DateField(blank=True, null=True, verbose_name="预计成交日")),
                (
                    "status",
                    models.CharField(
                        choices=[("open", "进行中"), ("won", "赢单"), ("lost", "输单")],
                        db_index=True,
                        default="open",
                        max_length=16,
                        verbose_name="状态",
                    ),
                ),
                ("lost_reason", models.CharField(blank=True, max_length=256, null=True, verbose_name="输单原因")),
                ("remark", models.CharField(blank=True, max_length=512, null=True, verbose_name="备注")),
                ("last_follow_at", models.DateTimeField(blank=True, null=True, verbose_name="最近跟进时间")),
                ("next_follow_at", models.DateTimeField(blank=True, null=True, verbose_name="下次跟进时间")),
                (
                    "client",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="crm_opportunities",
                        to="core.client",
                        verbose_name="客户",
                    ),
                ),
                (
                    "lead",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="opportunities",
                        to="core.crmlead",
                        verbose_name="来源线索",
                    ),
                ),
                (
                    "owner",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="crm_opportunities",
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
                        related_name="crm_opportunities",
                        to="core.salesorder",
                        verbose_name="关联销售订单",
                    ),
                ),
                (
                    "stage",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="opportunities",
                        to="core.crmopportunitystage",
                        verbose_name="阶段",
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
                "verbose_name": "CRM商机",
                "verbose_name_plural": "CRM商机",
                "db_table": "crm_opportunity",
            },
        ),
        migrations.CreateModel(
            name="CrmActivity",
            fields=[
                ("id", models.CharField(default=uuid.uuid4, editable=False, help_text="主键ID", max_length=36, primary_key=True, serialize=False)),
                ("sys_create_datetime", models.DateTimeField(auto_now_add=True, db_index=True, help_text="创建时间")),
                ("sys_update_datetime", models.DateTimeField(auto_now=True, db_index=True, help_text="更新时间")),
                ("is_deleted", models.BooleanField(db_index=True, default=False, help_text="是否删除（软删除标识）")),
                ("sort", models.IntegerField(db_index=True, default=0, help_text="排序（数字越大越靠前）")),
                (
                    "activity_type",
                    models.CharField(
                        choices=[("follow", "跟进记录"), ("task", "待办任务"), ("visit", "拜访")],
                        db_index=True,
                        default="follow",
                        max_length=16,
                        verbose_name="类型",
                    ),
                ),
                (
                    "related_type",
                    models.CharField(
                        choices=[("client", "客户"), ("lead", "线索"), ("opportunity", "商机")],
                        max_length=16,
                        verbose_name="关联类型",
                    ),
                ),
                ("related_id", models.CharField(db_index=True, max_length=36, verbose_name="关联ID")),
                ("title", models.CharField(max_length=128, verbose_name="标题")),
                ("content", models.TextField(blank=True, null=True, verbose_name="内容")),
                (
                    "status",
                    models.CharField(
                        choices=[("open", "未完成"), ("done", "已完成"), ("cancelled", "已取消")],
                        db_index=True,
                        default="done",
                        max_length=16,
                        verbose_name="状态",
                    ),
                ),
                ("due_at", models.DateTimeField(blank=True, null=True, verbose_name="截止/计划时间")),
                ("done_at", models.DateTimeField(blank=True, null=True, verbose_name="完成时间")),
                ("next_follow_at", models.DateTimeField(blank=True, null=True, verbose_name="下次跟进时间")),
                ("channel", models.CharField(blank=True, max_length=32, null=True, verbose_name="渠道")),
                (
                    "owner",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="crm_activities",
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
                "verbose_name": "CRM活动",
                "verbose_name_plural": "CRM活动",
                "db_table": "crm_activity",
            },
        ),
        migrations.AddIndex(
            model_name="crmlead",
            index=models.Index(fields=["status", "owner"], name="crm_lead_status_owner_idx"),
        ),
        migrations.AddIndex(
            model_name="crmlead",
            index=models.Index(fields=["phone", "is_deleted"], name="crm_lead_phone_del_idx"),
        ),
        migrations.AddIndex(
            model_name="crmopportunity",
            index=models.Index(fields=["status", "owner"], name="crm_opp_status_owner_idx"),
        ),
        migrations.AddIndex(
            model_name="crmopportunity",
            index=models.Index(fields=["client", "is_deleted"], name="crm_opp_client_del_idx"),
        ),
        migrations.AddIndex(
            model_name="crmactivity",
            index=models.Index(fields=["related_type", "related_id"], name="crm_act_related_idx"),
        ),
        migrations.AddIndex(
            model_name="crmactivity",
            index=models.Index(fields=["activity_type", "status", "owner"], name="crm_act_type_status_idx"),
        ),
    ]
