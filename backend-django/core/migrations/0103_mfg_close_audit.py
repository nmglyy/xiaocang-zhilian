# S22: 关单审计 + 余料策略

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0102_qc_order_line'),
    ]

    operations = [
        migrations.AddField(
            model_name='workorder',
            name='remaining_action',
            field=models.CharField(
                blank=True,
                choices=[('return', '退库'), ('scrap', '转损耗'), ('waive', '放弃')],
                max_length=16,
                null=True,
                verbose_name='关单余料策略',
            ),
        ),
        migrations.AddField(
            model_name='workorder',
            name='closed_at',
            field=models.DateTimeField(blank=True, null=True, verbose_name='关单时间'),
        ),
        migrations.AddField(
            model_name='workorder',
            name='closed_by',
            field=models.CharField(blank=True, max_length=64, null=True, verbose_name='关单人'),
        ),
    ]
