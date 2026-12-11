# -*- coding: utf-8 -*-
"""为存量科目/凭证/期间回填默认账套。"""
import uuid
from datetime import date

from django.db import migrations


def forwards(apps, schema_editor):
    AccountBook = apps.get_model('core', 'AccountBook')
    AccountSubject = apps.get_model('core', 'AccountSubject')
    Voucher = apps.get_model('core', 'Voucher')
    AccountingPeriod = apps.get_model('core', 'AccountingPeriod')

    today = date.today()
    book = AccountBook.objects.filter(is_default=True, is_deleted=False).first()
    if not book:
        book = AccountBook.objects.filter(is_deleted=False).order_by('sys_create_datetime').first()
    if not book:
        book = AccountBook.objects.create(
            id=str(uuid.uuid4()),
            name='默认账套',
            company_name='默认账套',
            standard='small',
            taxpayer_type='general',
            start_year=today.year,
            start_month=today.month,
            base_currency='CNY',
            status='active',
            is_default=True,
            require_approve=True,
            is_deleted=False,
            sort=0,
        )
    elif not book.is_default:
        AccountBook.objects.filter(is_default=True).update(is_default=False)
        book.is_default = True
        book.save(update_fields=['is_default'])

    AccountSubject.objects.filter(book__isnull=True).update(book_id=book.id)
    Voucher.objects.filter(book__isnull=True).update(book_id=book.id)
    AccountingPeriod.objects.filter(book__isnull=True).update(book_id=book.id)


def backwards(apps, schema_editor):
    AccountSubject = apps.get_model('core', 'AccountSubject')
    Voucher = apps.get_model('core', 'Voucher')
    AccountingPeriod = apps.get_model('core', 'AccountingPeriod')
    AccountSubject.objects.all().update(book_id=None)
    Voucher.objects.all().update(book_id=None)
    AccountingPeriod.objects.all().update(book_id=None)


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0055_account_book_ledger_v2'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
