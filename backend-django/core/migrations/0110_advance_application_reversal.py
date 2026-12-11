from django.db import migrations, models
import django.db.models.deletion
import uuid


class Migration(migrations.Migration):
    dependencies = [('core', '0109_advance_order_attribution')]

    operations = [
        migrations.CreateModel(
            name='AdvanceApplication',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True)),
                ('is_deleted', models.BooleanField(default=False, db_index=True)),
                ('sort', models.IntegerField(default=0, db_index=True)),
                ('direction', models.CharField(choices=[('receivable', '预收冲应收'), ('payable', '预付冲应付')], max_length=16)),
                ('application_date', models.DateField()),
                ('amount', models.DecimalField(decimal_places=2, max_digits=16)),
                ('status', models.CharField(choices=[('posted', '已冲抵'), ('reversed', '已撤销')], db_index=True, default='posted', max_length=16)),
                ('voucher_id', models.CharField(blank=True, max_length=36, null=True)),
                ('remark', models.CharField(blank=True, max_length=512, null=True)),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={'db_table': 'erp_advance_application', 'ordering': ('-application_date', '-sys_create_datetime')},
        ),
        migrations.CreateModel(
            name='AdvanceApplicationLine',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True)),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True)),
                ('is_deleted', models.BooleanField(default=False, db_index=True)),
                ('sort', models.IntegerField(default=0, db_index=True)),
                ('amount', models.DecimalField(decimal_places=2, max_digits=16)),
                ('advance_balance', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='application_lines', to='core.advancebalance')),
                ('application', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='lines', to='core.advanceapplication')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
                ('writeoff', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='advance_application_lines', to='core.writeoff')),
            ],
            options={'db_table': 'erp_advance_application_line'},
        ),
    ]
