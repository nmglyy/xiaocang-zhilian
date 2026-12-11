# Generated manually for POS day-close expected cash

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0010_pos_secondary_auth'),
    ]

    operations = [
        migrations.AddField(
            model_name='poscheckoutrecord',
            name='expected_cash',
            field=models.DecimalField(decimal_places=2, default=0, max_digits=12, verbose_name='Expected cash'),
        ),
    ]
