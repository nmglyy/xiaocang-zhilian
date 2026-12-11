# C-21: WeCom contact way (获客活码)

import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0018_crm_tag_rule_segment"),
    ]

    operations = [
        migrations.CreateModel(
            name="CrmWecomContactWay",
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
                ("sys_create_datetime", models.DateTimeField(auto_now_add=True, db_index=True, help_text="创建时间")),
                ("sys_update_datetime", models.DateTimeField(auto_now=True, db_index=True, help_text="更新时间")),
                ("is_deleted", models.BooleanField(db_index=True, default=False, help_text="是否删除（软删除标识）")),
                ("sort", models.IntegerField(db_index=True, default=0, help_text="排序（数字越大越靠前）")),
                ("name", models.CharField(max_length=128, verbose_name="活码名称")),
                ("code", models.CharField(db_index=True, max_length=64, unique=True, verbose_name="渠道编码")),
                ("state", models.CharField(db_index=True, max_length=64, unique=True, verbose_name="企微State")),
                ("config_id", models.CharField(blank=True, max_length=128, null=True, verbose_name="企微config_id")),
                ("qr_code", models.CharField(blank=True, max_length=512, null=True, verbose_name="二维码URL")),
                ("wecom_userids", models.JSONField(blank=True, default=list, verbose_name="接待员工userid列表")),
                ("lead_source", models.CharField(default="wecom", max_length=32, verbose_name="线索来源")),
                ("lead_tag", models.CharField(blank=True, max_length=64, null=True, verbose_name="自动标签")),
                ("skip_verify", models.BooleanField(default=True, verbose_name="免验证添加")),
                ("is_active", models.BooleanField(db_index=True, default=True, verbose_name="启用")),
                ("lead_count", models.IntegerField(default=0, verbose_name="获客线索数")),
                ("last_lead_at", models.DateTimeField(blank=True, null=True, verbose_name="最近获客时间")),
                ("remark", models.CharField(blank=True, max_length=256, null=True, verbose_name="备注")),
                (
                    "owner",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="crm_contact_ways",
                        to="core.user",
                        verbose_name="默认线索负责人",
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
                "verbose_name": "CRM企微活码",
                "verbose_name_plural": "CRM企微活码",
                "db_table": "crm_wecom_contact_way",
                "ordering": ("-sys_create_datetime",),
            },
        ),
    ]
