# -*- coding: utf-8 -*-
"""S106：内置首个接入应用「AI·HR 专家」（示例，scopes 只申请待办读取）。

数据迁移而非 seed 命令：应用注册是低频配置、幂等（按 code 唯一），
跟着表一起建好，开箱即可在「应用管理」里授权。
"""
from django.db import migrations


def seed_apps(apps, schema_editor):
    ConnectedApp = apps.get_model('core', 'ConnectedApp')
    ConnectedApp.objects.update_or_create(
        code='ai-hr-expert',
        defaults={
            'name': 'AI·HR 专家',
            'description': '示例应用：授权后读取待办中心任务列表与详情',
            'icon': 'lucide:sparkles',
            'scopes': ['todo:read'],
            'is_enabled': True,
        },
    )


def remove_apps(apps, schema_editor):
    ConnectedApp = apps.get_model('core', 'ConnectedApp')
    ConnectedApp.objects.filter(code='ai-hr-expert').delete()


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0146_s106_app_grant'),
    ]

    operations = [
        migrations.RunPython(seed_apps, remove_apps),
    ]
