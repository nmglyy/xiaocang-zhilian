# 业务单据补齐部门/核算项目，供自动凭证透传辅助核算（对齐用友/金蝶）

from django.db import migrations, models
import django.db.models.deletion


def _add_project_sql(table: str) -> str:
    return (
        f'ALTER TABLE {table} '
        f'ADD COLUMN IF NOT EXISTS project_id varchar(36) NULL;'
        f'ALTER TABLE {table} '
        f'ADD COLUMN IF NOT EXISTS project_name varchar(128) NULL;'
    )


def _drop_project_sql(table: str) -> str:
    return (
        f'ALTER TABLE {table} DROP COLUMN IF EXISTS project_id;'
        f'ALTER TABLE {table} DROP COLUMN IF EXISTS project_name;'
    )


def _add_dept_sql(table: str) -> str:
    return (
        f'ALTER TABLE {table} '
        f'ADD COLUMN IF NOT EXISTS dept_id varchar(36) NULL;'
    )


def _drop_dept_sql(table: str) -> str:
    return f'ALTER TABLE {table} DROP COLUMN IF EXISTS dept_id;'


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0065_expense_allocation'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddField(
                    model_name='salesorder',
                    name='project_id',
                    field=models.CharField(
                        blank=True, max_length=36, null=True, verbose_name='核算项目ID'
                    ),
                ),
                migrations.AddField(
                    model_name='salesorder',
                    name='project_name',
                    field=models.CharField(
                        blank=True, max_length=128, null=True, verbose_name='核算项目'
                    ),
                ),
                migrations.AddField(
                    model_name='salesout',
                    name='dept',
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='sales_outs',
                        to='core.dept',
                        verbose_name='销售部门',
                    ),
                ),
                migrations.AddField(
                    model_name='salesout',
                    name='project_id',
                    field=models.CharField(
                        blank=True, max_length=36, null=True, verbose_name='核算项目ID'
                    ),
                ),
                migrations.AddField(
                    model_name='salesout',
                    name='project_name',
                    field=models.CharField(
                        blank=True, max_length=128, null=True, verbose_name='核算项目'
                    ),
                ),
                migrations.AddField(
                    model_name='salesreturn',
                    name='dept',
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='sales_returns',
                        to='core.dept',
                        verbose_name='销售部门',
                    ),
                ),
                migrations.AddField(
                    model_name='salesreturn',
                    name='project_id',
                    field=models.CharField(
                        blank=True, max_length=36, null=True, verbose_name='核算项目ID'
                    ),
                ),
                migrations.AddField(
                    model_name='salesreturn',
                    name='project_name',
                    field=models.CharField(
                        blank=True, max_length=128, null=True, verbose_name='核算项目'
                    ),
                ),
                migrations.AddField(
                    model_name='payment',
                    name='project_id',
                    field=models.CharField(
                        blank=True, max_length=36, null=True, verbose_name='核算项目ID'
                    ),
                ),
                migrations.AddField(
                    model_name='payment',
                    name='project_name',
                    field=models.CharField(
                        blank=True, max_length=128, null=True, verbose_name='核算项目'
                    ),
                ),
                migrations.AddField(
                    model_name='receipt',
                    name='project_id',
                    field=models.CharField(
                        blank=True, max_length=36, null=True, verbose_name='核算项目ID'
                    ),
                ),
                migrations.AddField(
                    model_name='receipt',
                    name='project_name',
                    field=models.CharField(
                        blank=True, max_length=128, null=True, verbose_name='核算项目'
                    ),
                ),
                migrations.AddField(
                    model_name='charge',
                    name='dept',
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='charges',
                        to='core.dept',
                        verbose_name='业务部门',
                    ),
                ),
                migrations.AddField(
                    model_name='charge',
                    name='project_id',
                    field=models.CharField(
                        blank=True, max_length=36, null=True, verbose_name='核算项目ID'
                    ),
                ),
                migrations.AddField(
                    model_name='charge',
                    name='project_name',
                    field=models.CharField(
                        blank=True, max_length=128, null=True, verbose_name='核算项目'
                    ),
                ),
            ],
            database_operations=[
                migrations.RunSQL(
                    sql=_add_project_sql('sales_order'),
                    reverse_sql=_drop_project_sql('sales_order'),
                ),
                migrations.RunSQL(
                    sql=_add_dept_sql('sales_out') + _add_project_sql('sales_out'),
                    reverse_sql=_drop_dept_sql('sales_out') + _drop_project_sql('sales_out'),
                ),
                migrations.RunSQL(
                    sql=_add_dept_sql('sales_return') + _add_project_sql('sales_return'),
                    reverse_sql=_drop_dept_sql('sales_return') + _drop_project_sql('sales_return'),
                ),
                migrations.RunSQL(
                    sql=_add_project_sql('payment'),
                    reverse_sql=_drop_project_sql('payment'),
                ),
                migrations.RunSQL(
                    sql=_add_project_sql('receipt'),
                    reverse_sql=_drop_project_sql('receipt'),
                ),
                migrations.RunSQL(
                    sql=_add_dept_sql('charge') + _add_project_sql('charge'),
                    reverse_sql=_drop_dept_sql('charge') + _drop_project_sql('charge'),
                ),
            ],
        ),
    ]
