# Generated manually for S84 F3 资金日记账溯源
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0129_s82_source_trust'),
    ]

    operations = [
        migrations.AddField(
            model_name='journalentry',
            name='source_type',
            field=models.CharField(
                blank=True, db_index=True, default='', max_length=32, verbose_name='来源类型'
            ),
        ),
        migrations.AddField(
            model_name='journalentry',
            name='source_id',
            field=models.CharField(
                blank=True, db_index=True, default='', max_length=36, verbose_name='来源单据ID'
            ),
        ),
        migrations.AddField(
            model_name='journalentry',
            name='source_number',
            field=models.CharField(
                blank=True, default='', max_length=64, verbose_name='来源单号'
            ),
        ),
        migrations.AddConstraint(
            model_name='journalentry',
            constraint=models.UniqueConstraint(
                condition=models.Q(is_deleted=False) & ~models.Q(source_id=''),
                fields=('source_type', 'source_id'),
                name='uniq_erp_journal_source_active',
            ),
        ),
    ]
