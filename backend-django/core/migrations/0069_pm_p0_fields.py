# Generated manually for PM P0

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0068_business_project_pm'),
    ]

    operations = [
        migrations.AddField(
            model_name='businessproject',
            name='project_type',
            field=models.CharField(
                choices=[
                    ('investment', '投资'),
                    ('engineering', '工程'),
                    ('it_service', 'IT服务'),
                    ('research', '科研'),
                    ('other', '其他'),
                ],
                db_index=True,
                default='other',
                max_length=32,
                verbose_name='项目类型',
            ),
        ),
        migrations.AddField(
            model_name='businessproject',
            name='dept',
            field=models.ForeignKey(
                blank=True,
                db_constraint=False,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='business_projects',
                to='core.dept',
                verbose_name='参与组织/部门',
            ),
        ),
        migrations.AddField(
            model_name='projectbudgetline',
            name='direction',
            field=models.CharField(
                choices=[('income', '收入预算'), ('expenditure', '支出预算')],
                db_index=True,
                default='expenditure',
                max_length=16,
                verbose_name='预算方向',
            ),
        ),
    ]
