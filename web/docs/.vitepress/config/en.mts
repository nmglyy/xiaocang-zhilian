import type { DefaultTheme } from 'vitepress';

import { defineConfig } from 'vitepress';

export const en = defineConfig({
  description: 'Xiaocang Zhilian · CRM / ERP / POS operation guide',
  lang: 'en-US',
  themeConfig: {
    darkModeSwitchLabel: 'Theme',
    darkModeSwitchTitle: 'Switch to Dark Mode',
    docFooter: {
      next: 'Next',
      prev: 'Previous',
    },
    editLink: {
      pattern:
        'https://github.com/jiangzhikj/zq-platform/edit/main/web/docs/src/:path',
      text: 'Edit this page on GitHub',
    },
    footer: {
      copyright: `Copyright © 2024-${new Date().getFullYear()} Xiaocang Zhilian`,
      message: 'CRM · ERP · POS · Approvals · Finance sync · AI',
    },
    langMenuLabel: 'Language',
    lastUpdated: {
      formatOptions: {
        dateStyle: 'short',
        timeStyle: 'medium',
      },
      text: 'Last updated',
    },
    lightModeSwitchTitle: 'Switch to Light Mode',
    nav: nav(),
    outline: {
      label: 'On this page',
    },
    returnToTopLabel: 'Back to top',
    sidebar: {
      '/en/crm/': { base: '/en/crm/', items: sidebarCrm() },
      '/en/erp/': { base: '/en/erp/', items: sidebarErp() },
      '/en/guide/': { base: '/en/guide/', items: sidebarGuide() },
      '/en/pos/': { base: '/en/pos/', items: sidebarPos() },
      '/en/system/': { base: '/en/system/', items: sidebarSystem() },
    },
  },
});

function nav(): DefaultTheme.NavItem[] {
  return [
    { link: '/en/guide/introduction', text: 'Guide' },
    { link: '/en/crm/overview', text: 'CRM' },
    { link: '/en/erp/overview', text: 'ERP' },
    { link: '/en/pos/overview', text: 'POS' },
    { link: '/en/system/users-roles', text: 'Admin' },
    { link: '/en/faq', text: 'FAQ' },
  ];
}

function sidebarGuide(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: 'Getting started',
      items: [
        { link: 'introduction', text: 'Introduction' },
        { link: 'quick-start', text: 'Quick start' },
        { link: 'login', text: 'Login & portal' },
      ],
    },
  ];
}

function sidebarCrm(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: 'CRM',
      items: [
        { link: 'overview', text: 'Overview' },
        { link: 'lead', text: 'Leads' },
        { link: 'account', text: 'Accounts & 360' },
        { link: 'opportunity', text: 'Opportunities & quotes' },
        { link: 'ticket', text: 'Tickets' },
        { link: 'wecom', text: 'WeCom' },
      ],
    },
  ];
}

function sidebarErp(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: 'ERP',
      items: [
        { link: 'overview', text: 'Overview' },
        { link: 'goods', text: 'Goods' },
        { link: 'package-bom', text: 'Package & BOM' },
        { link: 'purchase', text: 'Purchase' },
        { link: 'sales', text: 'Sales' },
        { link: 'stock', text: 'Stock' },
        { link: 'finance', text: 'Finance & voucher sync' },
        { link: 'tax-invoice', text: 'Tax invoice OCR' },
      ],
    },
  ];
}

function sidebarPos(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: 'POS',
      items: [
        { link: 'overview', text: 'Overview' },
        { link: 'checkout', text: 'Checkout' },
        { link: 'orders', text: 'Orders, refunds & write-off' },
      ],
    },
  ];
}

function sidebarSystem(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: 'System',
      items: [
        { link: 'users-roles', text: 'Users & roles' },
        { link: 'tenant', text: 'Multi-tenant' },
        { link: 'config', text: 'System config' },
        { link: 'workflow-notify', text: 'DingTalk / WeCom approvals' },
        { link: 'ai-assistant', text: 'AI assistant' },
      ],
    },
  ];
}
