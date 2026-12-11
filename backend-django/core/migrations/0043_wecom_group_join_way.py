# P2-2: 企微群活码

import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0042_wecom_group_chat"),
    ]

    operations = [
        migrations.CreateModel(
            name="CrmWecomGroupJoinWay",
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
                ("name", models.CharField(max_length=128, verbose_name="名称")),
                ("state", models.CharField(db_index=True, max_length=64, unique=True, verbose_name="渠道State")),
                (
                    "config_id",
                    models.CharField(blank=True, db_index=True, max_length=64, null=True, verbose_name="企微配置ID"),
                ),
                ("qr_code", models.CharField(blank=True, max_length=512, null=True, verbose_name="二维码URL")),
                (
                    "scene",
                    models.PositiveSmallIntegerField(
                        default=2, help_text="1小程序 2二维码", verbose_name="场景"
                    ),
                ),
                ("chat_id_list", models.JSONField(blank=True, default=list, verbose_name="客户群ID列表")),
                ("auto_create_room", models.BooleanField(default=False, verbose_name="群满自动建群")),
                (
                    "room_base_name",
                    models.CharField(blank=True, default="", max_length=40, verbose_name="自动建群名前缀"),
                ),
                ("room_base_id", models.PositiveIntegerField(default=1, verbose_name="自动建群起始序号")),
                ("wecom_remark", models.CharField(blank=True, default="", max_length=30, verbose_name="企微备注")),
                ("is_active", models.BooleanField(db_index=True, default=True, verbose_name="启用")),
                ("remark", models.CharField(blank=True, max_length=256, null=True, verbose_name="本地备注")),
                (
                    "sys_creator",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text="创建人",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="+",
                        to="core.user",
                        verbose_name="创建人",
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
                        related_name="+",
                        to="core.user",
                        verbose_name="修改人",
                    ),
                ),
            ],
            options={
                "verbose_name": "CRM企微群活码",
                "verbose_name_plural": "CRM企微群活码",
                "db_table": "crm_wecom_group_join_way",
                "ordering": ("-sys_create_datetime",),
            },
        ),
    ]
