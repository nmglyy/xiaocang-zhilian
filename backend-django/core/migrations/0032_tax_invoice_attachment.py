# Generated manually: tax invoice attachments

import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0031_goods_brand"),
    ]

    operations = [
        migrations.CreateModel(
            name="TaxInvoiceAttachment",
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
                    models.DateTimeField(
                        auto_now_add=True, db_index=True, help_text="创建时间"
                    ),
                ),
                (
                    "sys_update_datetime",
                    models.DateTimeField(
                        auto_now=True, db_index=True, help_text="更新时间"
                    ),
                ),
                (
                    "is_deleted",
                    models.BooleanField(
                        db_index=True, default=False, help_text="是否软删除"
                    ),
                ),
                ("sort", models.IntegerField(default=0, help_text="排序", verbose_name="排序")),
                (
                    "file",
                    models.CharField(
                        help_text="关联 FileManager.id",
                        max_length=36,
                        verbose_name="文件ID",
                    ),
                ),
                ("name", models.CharField(max_length=256, verbose_name="文件名称")),
                (
                    "file_ext",
                    models.CharField(
                        blank=True, max_length=32, null=True, verbose_name="扩展名"
                    ),
                ),
                (
                    "mime_type",
                    models.CharField(
                        blank=True, max_length=128, null=True, verbose_name="MIME"
                    ),
                ),
                (
                    "invoice",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="attachments",
                        to="core.taxinvoice",
                        verbose_name="发票",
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
                "verbose_name": "发票附件",
                "verbose_name_plural": "发票附件",
                "db_table": "erp_tax_invoice_attachment",
                "ordering": ("sort", "sys_create_datetime"),
            },
        ),
    ]
