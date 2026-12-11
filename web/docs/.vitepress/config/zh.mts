import type { DefaultTheme } from 'vitepress';

import { defineConfig } from 'vitepress';

export const zh = defineConfig({
  description:
    '销仓智联 · ERP / HCRM / WMS / HR / POS / 生产制造 / PLM / 财务 / 门户 / 供应商协同 操作说明',
  lang: 'zh-Hans',
  themeConfig: {
    darkModeSwitchLabel: '主题',
    darkModeSwitchTitle: '切换到深色模式',
    docFooter: {
      next: '下一页',
      prev: '上一页',
    },
    editLink: {
      pattern:
        'https://github.com/jiangzhikj/zq-platform/edit/main/web/docs/src/:path',
      text: '在 GitHub 上编辑此页面',
    },
    footer: {
      copyright: `Copyright © 2024-${new Date().getFullYear()} 销仓智联`,
      message:
        'ERP · HCRM · WMS · HR · POS · 生产制造 · PLM · 财务 · 门户 · 供应商协同',
    },
    langMenuLabel: '多语言',
    lastUpdated: {
      formatOptions: {
        dateStyle: 'short',
        timeStyle: 'medium',
      },
      text: '最后更新于',
    },
    lightModeSwitchTitle: '切换到浅色模式',
    nav: nav(),
    outline: {
      label: '本页目录',
    },
    returnToTopLabel: '回到顶部',
    sidebar: {
      '/crm/': { base: '/crm/', items: sidebarCrm() },
      '/erp/': { base: '/erp/', items: sidebarErp() },
      '/wms/': { base: '/wms/', items: sidebarWms() },
      '/hr/': { base: '/hr/', items: sidebarHr() },
      '/manufacture/': { base: '/manufacture/', items: sidebarManufacture() },
      '/plm/': { base: '/plm/', items: sidebarPlm() },
      '/finance/': { base: '/finance/', items: sidebarFinance() },
      '/project/': { base: '/project/', items: sidebarProject() },
      '/pos/': { base: '/pos/', items: sidebarPos() },
      '/portal/': { base: '/portal/', items: sidebarPortal() },
      '/srm/': { base: '/srm/', items: sidebarSrm() },
      '/guide/': { base: '/guide/', items: sidebarGuide() },
      '/system/': { base: '/system/', items: sidebarSystem() },
    },
    sidebarMenuLabel: '菜单',
  },
});

function nav(): DefaultTheme.NavItem[] {
  return [
    { link: '/guide/introduction', text: '指南' },
    {
      text: '业务模块',
      items: [
        { link: '/crm/overview', text: 'HCRM' },
        { link: '/erp/overview', text: 'ERP' },
        { link: '/wms/overview', text: 'WMS' },
        { link: '/hr/overview', text: 'HR' },
        { link: '/manufacture/overview', text: '生产制造' },
        { link: '/plm/overview', text: 'PLM' },
        { link: '/finance/overview', text: '财务' },
        { link: '/srm/overview', text: '供应商协同' },
        { link: '/portal/overview', text: '门户' },
        { link: '/project/overview', text: '项目' },
        { link: '/pos/overview', text: 'POS' },
      ],
    },
    { link: '/system/users-roles', text: '系统' },
    { link: '/faq', text: 'FAQ' },
  ];
}

function sidebarGuide(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: '开始使用',
      items: [
        { link: 'introduction', text: '产品介绍' },
        { link: 'quick-start', text: '快速上手' },
        { link: 'login', text: '登录与门户' },
      ],
    },
  ];
}

function sidebarCrm(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: '客户关系',
      items: [
        { link: 'overview', text: '模块总览' },
        { link: 'lead', text: '线索' },
        { link: 'account', text: '客户与 360' },
        { link: 'opportunity', text: '商机与报价' },
        { link: 'ticket', text: '工单与回访' },
        { link: 'wecom', text: '企微与活码' },
      ],
    },
  ];
}

function sidebarErp(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: '进销存',
      items: [
        { link: 'overview', text: '模块总览' },
        { link: 'goods', text: '商品与分类' },
        { link: 'package-bom', text: '套餐与 BOM' },
        { link: 'purchase', text: '采购' },
        { link: 'sales', text: '销售' },
        { link: 'stock', text: '库存与调拨' },
        { link: 'finance', text: '财务（旧入口）' },
        { link: 'tax-invoice', text: '税务发票（旧入口）' },
      ],
    },
  ];
}

function sidebarManufacture(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: '生产管理',
      items: [
        { link: 'overview', text: '模块总览' },
        { link: 'master', text: '基础资料' },
        { link: 'plan', text: '计划（MPS/MRP）' },
        { link: 'shop', text: '工单执行' },
        { link: 'outsource-qc', text: '委外与质量' },
        { link: 'cost', text: '成本与分析' },
        { link: 'capacity', text: '产能与设备' },
      ],
    },
  ];
}

function sidebarFinance(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: '财务管理',
      items: [
        { link: 'overview', text: '模块总览' },
        { link: 'cashier', text: '出纳' },
        { link: 'arap', text: '往来' },
        { link: 'ledger', text: '总账' },
        { link: 'plugins', text: '发票 · 资产 · 外推' },
      ],
    },
  ];
}

function sidebarProject(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: '项目管理',
      items: [
        { link: 'overview', text: '模块总览' },
        { link: 'lifecycle', text: '立项与结项' },
        { link: 'budget-contract', text: '预算 · 合同 · 报工' },
        { link: 'monitor', text: '驾驶舱 · 预警 · 风险' },
      ],
    },
  ];
}

function sidebarPos(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: '门店收银',
      items: [
        { link: 'overview', text: 'POS 概览' },
        { link: 'checkout', text: '开单收款' },
        { link: 'orders', text: '订单、退货与核销' },
      ],
    },
  ];
}

function sidebarSystem(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: '系统管理',
      items: [
        { link: 'users-roles', text: '用户与权限' },
        { link: 'tenant', text: '多租户' },
        { link: 'config', text: '系统配置' },
        { link: 'workflow-notify', text: '钉钉 / 企微审批' },
        { link: 'ai-assistant', text: 'AI 助手' },
      ],
    },
  ];
}

function sidebarWms(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: '仓储管理',
      items: [{ link: 'overview', text: '模块总览' }],
    },
  ];
}

function sidebarHr(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: '人力资源',
      items: [{ link: 'overview', text: '模块总览' }],
    },
  ];
}

function sidebarPlm(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: '产品数据',
      items: [{ link: 'overview', text: '模块总览' }],
    },
  ];
}

function sidebarPortal(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: '门户',
      items: [{ link: 'overview', text: '模块总览' }],
    },
  ];
}

function sidebarSrm(): DefaultTheme.SidebarItem[] {
  return [
    {
      text: '供应商协同',
      items: [{ link: 'overview', text: '模块总览' }],
    },
  ];
}

export const search: DefaultTheme.LocalSearchOptions['locales'] = {
  root: {
    translations: {
      button: {
        buttonAriaLabel: '搜索文档',
        buttonText: '搜索文档',
      },
      modal: {
        footer: {
          navigateText: '切换',
          selectText: '选择',
        },
        noResultsText: '无法找到相关结果',
        resetButtonTitle: '清除查询条件',
      },
    },
  },
};
