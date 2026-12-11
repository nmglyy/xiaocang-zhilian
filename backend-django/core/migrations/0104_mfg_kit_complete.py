# S23: 齐套完工门槛

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0103_mfg_close_audit'),
    ]

    operations = [
        migrations.AddField(
            model_name='manufacturesetting',
            name='kit_complete_ratio',
            field=models.DecimalField(
                decimal_places=4,
                default=1,
                help_text='0~1，默认1=须100%齐套；按用料行 min(issued,planned)/planned 汇总',
                max_digits=8,
                verbose_name='完工齐套率门槛',
            ),
        ),
        migrations.AddField(
            model_name='manufacturesetting',
            name='allow_incomplete_complete',
            field=models.BooleanField(
                default=False,
                help_text='开启后须填写 incomplete_remark 方可低于齐套门槛完工',
                verbose_name='允许缺料特批完工',
            ),
        ),
    ]
