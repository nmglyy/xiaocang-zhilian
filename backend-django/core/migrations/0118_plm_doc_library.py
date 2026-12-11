# -*- coding: utf-8 -*-
"""S31：产品文档库（DrawingDoc 加 doc_type，复用图纸审签模式）"""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0117_bom_lifecycle'),
    ]

    operations = [
        migrations.AddField(
            model_name='drawingdoc',
            name='doc_type',
            field=models.CharField(
                choices=[
                    ('drawing', '图纸'),
                    ('spec', '技术规格'),
                    ('work_instruction', '作业指导书'),
                    ('inspection_standard', '检验标准'),
                    ('other', '其他'),
                ],
                db_index=True,
                default='drawing',
                help_text='存量默认 drawing，行为等价',
                max_length=24,
                verbose_name='文档类型',
            ),
        ),
    ]
