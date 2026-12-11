# Generated manually for POS secondary authorization

from django.db import migrations, models
import django.db.models.deletion
import uuid


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0009_pos_customer_balance'),
    ]

    operations = [
        migrations.AddField(
            model_name='poscart',
            name='price_overridden',
            field=models.BooleanField(default=False, verbose_name='Manual price override'),
        ),
        migrations.AddField(
            model_name='possystemconfig',
            name='require_auth_price_change',
            field=models.BooleanField(default=True, verbose_name='Require auth for price change'),
        ),
        migrations.AddField(
            model_name='possystemconfig',
            name='price_change_auth_min_diff',
            field=models.DecimalField(decimal_places=2, default=0.01, max_digits=12, verbose_name='Min price diff requiring auth'),
        ),
        migrations.AddField(
            model_name='possystemconfig',
            name='require_auth_large_refund',
            field=models.BooleanField(default=True, verbose_name='Require auth for large refund'),
        ),
        migrations.AddField(
            model_name='possystemconfig',
            name='large_refund_auth_amount',
            field=models.DecimalField(decimal_places=2, default=100, max_digits=12, verbose_name='Large refund auth threshold'),
        ),
        migrations.CreateModel(
            name='PosAuthLog',
            fields=[
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('id', models.CharField(default=uuid.uuid4, editable=False, max_length=36, primary_key=True, serialize=False)),
                ('action', models.CharField(choices=[('price_change', '改价'), ('large_refund', '大额退款'), ('verify', '授权校验')], max_length=32, verbose_name='Action')),
                ('reference_no', models.CharField(blank=True, max_length=64, null=True, verbose_name='Reference no')),
                ('amount', models.DecimalField(decimal_places=2, default=0, max_digits=12, verbose_name='Amount')),
                ('detail', models.JSONField(blank=True, default=dict, verbose_name='Detail')),
                ('remark', models.CharField(blank=True, max_length=512, null=True, verbose_name='Remark')),
                ('authorizer', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='pos_auth_approvals', to='core.user', verbose_name='Authorizer')),
                ('operator', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='pos_auth_operations', to='core.user', verbose_name='Operator')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': 'POS Auth Log',
                'verbose_name_plural': 'POS Auth Log',
                'db_table': 'pos_auth_log',
                'ordering': ('-sys_create_datetime',),
            },
        ),
    ]
