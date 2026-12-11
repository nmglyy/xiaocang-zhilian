# P0-3: 企微素材增加图片类型

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0039_wecom_contact_way_sop"),
    ]

    operations = [
        migrations.AlterField(
            model_name="crmwecommaterial",
            name="msg_type",
            field=models.CharField(
                choices=[("text", "文本"), ("link", "链接"), ("image", "图片")],
                db_index=True,
                default="text",
                max_length=16,
                verbose_name="类型",
            ),
        ),
        migrations.AddField(
            model_name="crmwecommaterial",
            name="image_url",
            field=models.CharField(
                blank=True,
                help_text="公网可访问的图片地址；发送欢迎语时会 uploadimg 到企微",
                max_length=512,
                null=True,
                verbose_name="图片源URL",
            ),
        ),
        migrations.AddField(
            model_name="crmwecommaterial",
            name="image_pic_url",
            field=models.CharField(
                blank=True,
                help_text="media/uploadimg 返回的永久链接缓存",
                max_length=512,
                null=True,
                verbose_name="企微图片URL",
            ),
        ),
    ]
