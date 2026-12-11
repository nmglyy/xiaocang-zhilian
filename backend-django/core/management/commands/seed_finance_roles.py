# -*- coding: utf-8 -*-
"""
播种财务角色包：出纳 / 会计 / 老板（idempotent）。
按菜单名绑定菜单；若已跑过 seed_menu_api_permissions，一并挂上菜单下权限。
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from core.menu.menu_model import Menu
from core.permission.permission_model import Permission
from core.role.role_model import Role

ROLE_PACKS = {
    'finance_cashier': {
        'name': '出纳',
        'description': '收付款、日记账、银行对账、往来查看',
        'menus': {
            'FinanceRoot',
            'ErpFinanceDashboard',
            'ErpFinanceCashier',
            'ErpReceipt',
            'ErpPayment',
            'ErpCharge',
            'ErpAccountTransfer',
            'ErpCashJournal',
            'ErpBankJournal',
            'ErpBankReconciliation',
            'ErpFinanceARAP',
            'ErpClientReceivable',
            'ErpSupplierPayable',
        },
        'data_scope': 3,
        'priority': 40,
    },
    'finance_accountant': {
        'name': '会计',
        'description': '总账凭证、科目、期初、结账、报表、发票固资税务',
        'menus': {
            'FinanceRoot',
            'ErpFinanceDashboard',
            'ErpAccountBooks',
            'ErpFinanceLedger',
            'ErpLedgerSubjects',
            'ErpAccountingProjects',
            'ErpOpeningBalances',
            'ErpLedgerVouchers',
            'ErpExpenseAllocation',
            'ErpTrialBalance',
            'ErpAccountingPeriod',
            'ErpBadDebtProvision',
            'ErpLedgerReports',
            'ErpFinanceAuditLogs',
            'ErpFinancePlugins',
            'ErpTaxInvoice',
            'ErpFixedAssets',
            'ErpTaxEstimate',
            'ErpFinanceSubjectMap',
            'ErpFinanceSyncLogs',
            'ErpFinanceARAP',
            'ErpClientReceivable',
            'ErpSupplierPayable',
            'ErpFinanceCashier',
            'ErpReceipt',
            'ErpPayment',
            'ErpCharge',
            'ErpCashJournal',
            'ErpBankJournal',
            'ErpBankReconciliation',
        },
        'data_scope': 3,
        'priority': 50,
    },
    'finance_boss': {
        'name': '财务老板',
        'description': '经营看板与报表只读视角',
        'menus': {
            'FinanceRoot',
            'ErpFinanceDashboard',
            'ErpBossDashboard',
            'ErpLedgerReports',
            'ErpTrialBalance',
            'ErpClientReceivable',
            'ErpSupplierPayable',
            'ErpFinanceARAP',
        },
        'data_scope': 3,
        'priority': 30,
    },
}


class Command(BaseCommand):
    help = 'Seed finance role packs (cashier/accountant/boss), idempotent'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='只打印将要绑定的菜单，不写库',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        dry = options.get('dry_run')
        for code, pack in ROLE_PACKS.items():
            menus = list(
                Menu.objects.filter(name__in=pack['menus'], is_deleted=False)
            )
            missing = pack['menus'] - {m.name for m in menus}
            if missing:
                self.stdout.write(self.style.WARNING(f'{code} missing menus: {sorted(missing)}'))
            if dry:
                self.stdout.write(f'[dry] {code} -> {len(menus)} menus')
                continue
            role, created = Role.objects.get_or_create(
                code=code,
                defaults={
                    'name': pack['name'],
                    'description': pack['description'],
                    'role_type': 0,
                    'status': True,
                    'data_scope': pack['data_scope'],
                    'priority': pack['priority'],
                },
            )
            if not created:
                role.name = pack['name']
                role.description = pack['description']
                role.status = True
                role.data_scope = pack['data_scope']
                role.priority = pack['priority']
                role.save(
                    update_fields=[
                        'name',
                        'description',
                        'status',
                        'data_scope',
                        'priority',
                        'sys_update_datetime',
                    ]
                )
            role.menu.set(menus)
            perms = Permission.objects.filter(menu__in=menus, is_deleted=False)
            role.permission.set(perms)
            self.stdout.write(
                self.style.SUCCESS(
                    f"{'created' if created else 'updated'} {code}: "
                    f"menus={len(menus)} perms={perms.count()}"
                )
            )
        self.stdout.write(self.style.SUCCESS('SEED_FINANCE_ROLES_OK'))
