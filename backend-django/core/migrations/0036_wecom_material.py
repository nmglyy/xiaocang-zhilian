# P0-3: 企微轻量素材库 + 活码欢迎语引用

import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0035_wecom_contact_way_welcome_reception"),
    ]

    operations = [
        migrations.CreateModel(
            name="CrmWecomMaterial",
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
                ("name", models.CharField(max_length=128, verbose_name="素材名称")),
                (
                    "msg_type",
                    models.CharField(
                        choices=[("text", "文本"), ("link", "链接")],
                        db_index=True,
                        default="text",
                        max_length=16,
                        verbose_name="类型",
                    ),
                ),
                ("text", models.TextField(blank=True, default="", verbose_name="文本内容")),
                (
                    "link_title",
                    models.CharField(blank=True, max_length=128, null=True, verbose_name="链接标题"),
                ),
                (
                    "link_url",
                    models.CharField(blank=True, max_length=512, null=True, verbose_name="链接URL"),
                ),
                (
                    "link_picurl",
                    models.CharField(blank=True, max_length=512, null=True, verbose_name="链接封面"),
                ),
                (
                    "link_desc",
                    models.CharField(blank=True, max_length=256, null=True, verbose_name="链接描述"),
                ),
                ("is_active", models.BooleanField(db_index=True, default=True, verbose_name="启用")),
                ("remark", models.CharField(blank=True, max_length=256, null=True, verbose_name="备注")),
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
                "verbose_name": "CRM企微素材",
                "verbose_name_plural": "CRM企微素材",
                "db_table": "crm_wecom_material",
                "ordering": ("-sys_create_datetime",),
            },
        ),
        migrations.AddField(
            model_name="crmwecomcontactway",
            name="welcome_material",
            field=models.ForeignKey(
                blank=True,
                db_constraint=False,
                help_text="选中后优先用素材内容；未选则用下方自定义字段",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="contact_ways",
                to="core.crmwecommaterial",
                verbose_name="欢迎语素材",
            ),
        ),
    ]
