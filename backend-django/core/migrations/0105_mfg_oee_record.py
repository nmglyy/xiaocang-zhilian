# S25: OeeRecord 落库

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0104_mfg_kit_complete'),
    ]

    operations = [
        migrations.CreateModel(
            name='OeeRecord',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('record_date', models.DateField(verbose_name='日期')),
                ('availability', models.DecimalField(blank=True, decimal_places=4, help_text='0~1', max_digits=8, null=True, verbose_name='可用率')),
                ('performance', models.DecimalField(blank=True, decimal_places=4, help_text='0~1', max_digits=8, null=True, verbose_name='性能率')),
                ('quality', models.DecimalField(blank=True, decimal_places=4, help_text='0~1', max_digits=8, null=True, verbose_name='良率')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('equipment', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='oee_records', to='core.equipment', verbose_name='设备')),
            ],
            options={
                'verbose_name': '设备OEE',
                'verbose_name_plural': '设备OEE',
                'db_table': 'erp_oee_record',
                'ordering': ('-record_date', '-sys_create_datetime'),
                'indexes': [
                    models.Index(fields=['equipment', 'record_date'], name='erp_oee_rec_equipme_idx'),
                    models.Index(fields=['record_date'], name='erp_oee_rec_record__idx'),
                ],
            },
        ),
        migrations.AddConstraint(
            model_name='oeerecord',
            constraint=models.UniqueConstraint(fields=('equipment', 'record_date'), name='uniq_erp_oee_record_equipment_date'),
        ),
    ]
