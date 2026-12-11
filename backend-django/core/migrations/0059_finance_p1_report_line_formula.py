# FIN-P1-05 利润表行次补全
#
# ReportLineMap.formula：计算行公式（如 ['I5001','-I5401']），
# 使「营业利润 / 利润总额 / 净利润」「负债和所有者权益总计」等
# 合计行可以引用其它行求值，而不是靠 subject_type 粗粒度汇总。
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0058_finance_p0_precision_and_verify'),
    ]

    operations = [
        migrations.AddField(
            model_name='reportlinemap',
            name='formula',
            field=models.JSONField(blank=True, default=list, verbose_name='计算公式'),
        ),
    ]
