# -*- coding: utf-8 -*-
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('core', '0112_plm_drawing_mes_claim')]

    operations = [
        migrations.AddField(
            model_name='drawingdoc',
            name='project',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='drawing_docs',
                to='core.businessproject',
                verbose_name='关联项目',
            ),
        ),
        migrations.AddField(
            model_name='drawingdoc',
            name='submitted_at',
            field=models.DateTimeField(blank=True, null=True, verbose_name='提交审签时间'),
        ),
        migrations.AddField(
            model_name='drawingdoc',
            name='submitted_by',
            field=models.CharField(blank=True, max_length=64, null=True, verbose_name='提交人'),
        ),
        migrations.AddField(
            model_name='drawingdoc',
            name='approved_at',
            field=models.DateTimeField(blank=True, null=True, verbose_name='审签时间'),
        ),
        migrations.AddField(
            model_name='drawingdoc',
            name='approved_by',
            field=models.CharField(blank=True, max_length=64, null=True, verbose_name='审签人'),
        ),
        migrations.AddField(
            model_name='drawingdoc',
            name='released_at',
            field=models.DateTimeField(blank=True, null=True, verbose_name='发放时间'),
        ),
        migrations.AddField(
            model_name='drawingdoc',
            name='reject_reason',
            field=models.CharField(blank=True, max_length=256, null=True, verbose_name='驳回原因'),
        ),
        migrations.AlterField(
            model_name='drawingdoc',
            name='status',
            field=models.CharField(
                choices=[
                    ('draft', '草稿'),
                    ('pending_review', '待审签'),
                    ('released', '已发放'),
                    ('obsolete', '已作废'),
                ],
                db_index=True,
                default='draft',
                max_length=16,
                verbose_name='状态',
            ),
        ),
        migrations.AddField(
            model_name='ecnorder',
            name='stage',
            field=models.CharField(
                choices=[('ecr', 'ECR'), ('ecn', 'ECN')],
                db_index=True,
                default='ecn',
                max_length=8,
                verbose_name='阶段',
            ),
        ),
        migrations.AddField(
            model_name='ecnorder',
            name='project',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='ecn_orders',
                to='core.businessproject',
                verbose_name='关联项目',
            ),
        ),
        migrations.AddField(
            model_name='ecnorder',
            name='switch_strategy',
            field=models.CharField(
                choices=[('immediate', '立即切换'), ('natural', '自然切换')],
                default='natural',
                max_length=16,
                verbose_name='切换策略',
            ),
        ),
        migrations.AddField(
            model_name='ecnorder',
            name='submitted_at',
            field=models.DateTimeField(blank=True, null=True, verbose_name='提交时间'),
        ),
        migrations.AddField(
            model_name='ecnorder',
            name='submitted_by',
            field=models.CharField(blank=True, max_length=64, null=True, verbose_name='提交人'),
        ),
        migrations.AddField(
            model_name='ecnorder',
            name='approved_at',
            field=models.DateTimeField(blank=True, null=True, verbose_name='批准时间'),
        ),
        migrations.AddField(
            model_name='ecnorder',
            name='approved_by',
            field=models.CharField(blank=True, max_length=64, null=True, verbose_name='批准人'),
        ),
        migrations.AddField(
            model_name='ecnorder',
            name='reject_reason',
            field=models.CharField(blank=True, max_length=256, null=True, verbose_name='驳回原因'),
        ),
        migrations.AlterField(
            model_name='ecnorder',
            name='from_bom',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='ecn_from',
                to='core.bom',
                verbose_name='旧版 BOM',
            ),
        ),
        migrations.AlterField(
            model_name='ecnorder',
            name='to_bom',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='ecn_to',
                to='core.bom',
                verbose_name='新版 BOM',
            ),
        ),
        migrations.AlterField(
            model_name='ecnorder',
            name='effective_date',
            field=models.DateField(blank=True, null=True, verbose_name='生效日'),
        ),
        migrations.AlterField(
            model_name='ecnorder',
            name='status',
            field=models.CharField(
                choices=[
                    ('draft', '草稿'),
                    ('submitted', '已提交'),
                    ('approved', '已批准'),
                    ('rejected', '已驳回'),
                    ('posted', '已生效'),
                    ('void', '作废'),
                ],
                default='draft',
                max_length=16,
                verbose_name='状态',
            ),
        ),
        migrations.AlterField(
            model_name='ecnorder',
            name='number',
            field=models.CharField(max_length=64, verbose_name='变更单号'),
        ),
        migrations.AddIndex(
            model_name='ecnorder',
            index=models.Index(fields=['stage', 'status'], name='erp_ecn_stage_st_idx'),
        ),
    ]
