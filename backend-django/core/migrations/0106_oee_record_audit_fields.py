# S25 follow-up: OeeRecord sys_creator / sys_modifier

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0105_mfg_oee_record'),
    ]

    operations = [
        migrations.AddField(
            model_name='oeerecord',
            name='sys_creator',
            field=models.ForeignKey(
                blank=True,
                db_constraint=False,
                help_text='创建人',
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='%(app_label)s_%(class)s_created',
                to='core.user',
            ),
        ),
        migrations.AddField(
            model_name='oeerecord',
            name='sys_modifier',
            field=models.ForeignKey(
                blank=True,
                db_constraint=False,
                help_text='修改人',
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='%(app_label)s_%(class)s_modified',
                to='core.user',
            ),
        ),
    ]
