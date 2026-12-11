# CRM 优化迭代：协作人/触达偏好、商机阶段门槛、拜访签到、企微事件日志

import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0021_crm_wecom_ops"),
    ]

    operations = [
        migrations.AddField(
            model_name="crmaccountprofile",
            name="collaborator_ids",
            field=models.JSONField(blank=True, default=list, verbose_name="协作人用户ID列表"),
        ),
        migrations.AddField(
            model_name="crmaccountprofile",
            name="notify_preference",
            field=models.CharField(
                default="wecom_first",
                help_text="wecom_first / phone_first / reject_marketing",
                max_length=32,
                verbose_name="触达偏好",
            ),
        ),
        migrations.AddField(
            model_name="crmopportunitystage",
            name="require_amount",
            field=models.BooleanField(default=False, verbose_name="进入本阶段需填写金额"),
        ),
        migrations.AddField(
            model_name="crmopportunitystage",
            name="require_next_follow",
            field=models.BooleanField(default=False, verbose_name="进入本阶段需下次跟进时间"),
        ),
        migrations.AddField(
            model_name="crmopportunitystage",
            name="min_amount",
            field=models.DecimalField(
                blank=True, decimal_places=2, max_digits=14, null=True, verbose_name="进入本阶段最低金额"
            ),
        ),
        migrations.AddField(
            model_name="crmopportunity",
            name="stage_entered_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="进入当前阶段时间"),
        ),
        migrations.AddField(
            model_name="crmactivity",
            name="checkin_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="签到时间"),
        ),
        migrations.AddField(
            model_name="crmactivity",
            name="checkin_lat",
            field=models.DecimalField(blank=True, decimal_places=6, max_digits=10, null=True, verbose_name="签到纬度"),
        ),
        migrations.AddField(
            model_name="crmactivity",
            name="checkin_lng",
            field=models.DecimalField(blank=True, decimal_places=6, max_digits=10, null=True, verbose_name="签到经度"),
        ),
        migrations.AddField(
            model_name="crmactivity",
            name="checkin_address",
            field=models.CharField(blank=True, max_length=256, null=True, verbose_name="签到地址"),
        ),
        migrations.AddIndex(
            model_name="crmactivity",
            index=models.Index(fields=["due_at", "status", "owner"], name="crm_act_due_status_owner_idx"),
        ),
        migrations.CreateModel(
            name="CrmWecomEventLog",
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
                ("change_type", models.CharField(db_index=True, max_length=64, verbose_name="事件类型")),
                (
                    "external_userid",
                    models.CharField(blank=True, db_index=True, max_length=128, null=True, verbose_name="外部联系人"),
                ),
                (
                    "wecom_userid",
                    models.CharField(blank=True, db_index=True, max_length=64, null=True, verbose_name="员工userid"),
                ),
                ("state", models.CharField(blank=True, max_length=128, null=True, verbose_name="活码State")),
                ("payload", models.JSONField(blank=True, default=dict, verbose_name="原始载荷")),
                ("result", models.JSONField(blank=True, default=dict, verbose_name="处理结果")),
                (
                    "status",
                    models.CharField(
                        db_index=True,
                        default="ok",
                        help_text="ok / error / ignored",
                        max_length=16,
                        verbose_name="状态",
                    ),
                ),
                ("error_message", models.CharField(blank=True, max_length=512, null=True, verbose_name="错误信息")),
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
                "verbose_name": "企微事件日志",
                "verbose_name_plural": "企微事件日志",
                "db_table": "crm_wecom_event_log",
                "ordering": ("-sys_create_datetime",),
            },
        ),
        migrations.AddIndex(
            model_name="crmwecomeventlog",
            index=models.Index(fields=["change_type", "sys_create_datetime"], name="crm_wecom_evt_type_dt_idx"),
        ),
        migrations.AddIndex(
            model_name="crmwecomeventlog",
            index=models.Index(fields=["status", "sys_create_datetime"], name="crm_wecom_evt_status_dt_idx"),
        ),
    ]
