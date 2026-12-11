# 手写迁移漏建 RootModel.sort，批量补齐企微相关表

from django.db import migrations, models

TABLES = [
    "crm_wecom_corp_tag",
    "crm_wecom_material",
    "crm_wecom_transfer_log",
    "crm_wecom_group_chat",
    "crm_wecom_group_join_way",
    "crm_wecom_mass_task",
    "crm_wecom_moment_task",
    "crm_assign_rule",
]


def forwards(apps, schema_editor):
    with schema_editor.connection.cursor() as cur:
        for table in TABLES:
            cur.execute(
                f'ALTER TABLE "{table}" ADD COLUMN IF NOT EXISTS "sort" INTEGER NOT NULL DEFAULT 0'
            )


def backwards(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0047_wecom_transfer_log_sort"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddField(
                    model_name="crmwecomcorptag",
                    name="sort",
                    field=models.IntegerField(
                        db_index=True,
                        default=0,
                        help_text="排序（数字越大越靠前）",
                    ),
                ),
            ],
            database_operations=[],
        ),
    ]
