# Generated manually for M1-12: Goods.supply_type + MrpSuggestion.subcontract

from django.db import migrations, models


def forwards_set_supply_type(apps, schema_editor):
    Goods = apps.get_model('core', 'Goods')
    for g in Goods.objects.all().iterator():
        if g.can_produce:
            st = 'make'
        elif g.can_purchase:
            st = 'buy'
        else:
            st = 'buy'
        if g.supply_type != st:
            Goods.objects.filter(pk=g.pk).update(supply_type=st)


def backwards_noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0100_manufacture_s20'),
    ]

    operations = [
        migrations.AddField(
            model_name='goods',
            name='supply_type',
            field=models.CharField(
                choices=[
                    ('make', '自制'),
                    ('buy', '采购'),
                    ('subcontract', '委外'),
                    ('phantom', '虚拟件'),
                ],
                db_index=True,
                default='buy',
                help_text='自制/采购/委外/虚拟件；计划展开据此决定做买委外或穿透',
                max_length=16,
                verbose_name='供给类型',
            ),
        ),
        migrations.AddIndex(
            model_name='goods',
            index=models.Index(fields=['supply_type', 'is_active'], name='goods_supply_type_idx'),
        ),
        migrations.AlterField(
            model_name='mrpsuggestion',
            name='suggest_type',
            field=models.CharField(
                choices=[
                    ('work_order', '建议工单'),
                    ('purchase', '建议请购'),
                    ('subcontract', '建议委外'),
                ],
                max_length=16,
                verbose_name='建议类型',
            ),
        ),
        migrations.RunPython(forwards_set_supply_type, backwards_noop),
    ]
