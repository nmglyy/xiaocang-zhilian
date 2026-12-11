# CrmWecomTransferLog 继承 RootModel，0038 漏建 sort 字段

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0046_wecom_moment_task"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddField(
                    model_name="crmwecomtransferlog",
                    name="sort",
                    field=models.IntegerField(
                        db_index=True,
                        default=0,
                        help_text="排序（数字越大越靠前）",
                    ),
                ),
            ],
            database_operations=[
                migrations.RunSQL(
                    sql=(
                        'ALTER TABLE crm_wecom_transfer_log '
                        'ADD COLUMN IF NOT EXISTS "sort" INTEGER NOT NULL DEFAULT 0;'
                        "CREATE INDEX IF NOT EXISTS crm_wecom_transfer_log_sort_idx "
                        "ON crm_wecom_transfer_log (sort);"
                    ),
                    reverse_sql=(
                        "DROP INDEX IF EXISTS crm_wecom_transfer_log_sort_idx;"
                        'ALTER TABLE crm_wecom_transfer_log DROP COLUMN IF EXISTS "sort";'
                    ),
                ),
            ],
        ),
    ]
