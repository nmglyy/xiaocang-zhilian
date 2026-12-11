import type { RouteRecordRaw } from 'vue-router';

import { LOGIN_PATH } from '@vben/constants';
import { preferences } from '@vben/preferences';

import { $t } from '#/locales';

const BasicLayout = () => import('#/layouts/basic.vue');
const AuthPageLayout = () => import('#/layouts/auth.vue');
/** 全局404页面 */
const fallbackNotFoundRoute: RouteRecordRaw = {
  component: () => import('#/views/_core/fallback/not-found.vue'),
  meta: {
    hideInBreadcrumb: true,
    hideInMenu: true,
    hideInTab: true,
    title: '404',
  },
  name: 'FallbackNotFound',
  path: '/:path(.*)*',
};

/** 基本路由，这些路由是必须存在的 */
const coreRoutes: RouteRecordRaw[] = [
  /**
   * 根路由
   * 使用基础布局，作为所有页面的父级容器，子级就不必配置BasicLayout。
   * 此路由必须存在，且不应修改
   */
  {
    component: BasicLayout,
    meta: {
      hideInBreadcrumb: true,
      title: 'Root',
    },
    name: 'Root',
    path: '/',
    redirect: preferences.app.defaultHomePath,
    children: [],
  },
  {
    component: AuthPageLayout,
    meta: {
      hideInTab: true,
      title: 'Authentication',
    },
    name: 'Authentication',
    path: '/auth',
    redirect: LOGIN_PATH,
    children: [
      {
        name: 'Login',
        path: 'login',
        component: () => import('#/views/_core/authentication/login.vue'),
        meta: {
          title: $t('page.auth.login'),
        },
      },
      {
        name: 'CodeLogin',
        path: 'code-login',
        component: () => import('#/views/_core/authentication/code-login.vue'),
        meta: {
          title: $t('page.auth.codeLogin'),
        },
      },
      {
        name: 'QrCodeLogin',
        path: 'qrcode-login',
        component: () =>
          import('#/views/_core/authentication/qrcode-login.vue'),
        meta: {
          title: $t('page.auth.qrcodeLogin'),
        },
      },
      {
        name: 'ForgetPassword',
        path: 'forget-password',
        component: () =>
          import('#/views/_core/authentication/forget-password.vue'),
        meta: {
          title: $t('page.auth.forgetPassword'),
        },
      },
      {
        name: 'Register',
        path: 'register',
        component: () => import('#/views/_core/authentication/register.vue'),
        meta: {
          title: $t('page.auth.register'),
        },
      },
    ],
  },
  // OAuth 回调路由（独立路由，不在 auth 布局下，支持多个提供商）
  {
    name: 'OAuthCallback',
    path: '/oauth/:provider/callback',
    component: () => import('#/views/_core/authentication/oauth-callback.vue'),
    meta: {
      hideInBreadcrumb: true,
      hideInMenu: true,
      hideInTab: true,
      title: 'OAuth 登录回调',
    },
  },
  // SaaS 平台管理（独立于租户动态菜单，使用 platform token）
  {
    name: 'PlatformLogin',
    path: '/platform/login',
    component: () => import('#/views/_core/platform/login.vue'),
    meta: {
      hideInBreadcrumb: true,
      hideInMenu: true,
      hideInTab: true,
      title: '平台登录',
      ignoreAccess: true,
    },
  },
  {
    name: 'PlatformTenants',
    path: '/platform/tenants',
    component: () => import('#/views/_core/platform/tenants/index.vue'),
    meta: {
      hideInBreadcrumb: true,
      hideInMenu: true,
      hideInTab: true,
      title: '租户管理',
      ignoreAccess: true,
    },
  },
  // 企微聊天工具栏专用：无后台菜单/顶栏，仅侧边栏 H5（仍需登录）
  {
    name: 'WecomSidebarEmbed',
    path: '/wecom/sidebar',
    component: () => import('#/views/_core/crm/wecom-sidebar/index.vue'),
    meta: {
      hideInBreadcrumb: true,
      hideInMenu: true,
      hideInTab: true,
      title: '企微侧边栏',
      noBasicLayout: true,
      requiresAuth: true,
    },
  },
  // 供应商门户（独立壳，ignoreAccess；鉴权用 portal_access_token）
  {
    name: 'PortalLogin',
    path: '/portal/login',
    component: () => import('#/views/_core/portal/login.vue'),
    meta: {
      hideInBreadcrumb: true,
      hideInMenu: true,
      hideInTab: true,
      title: '供应商门户登录',
      ignoreAccess: true,
    },
  },
  {
    name: 'PortalRoot',
    path: '/portal',
    component: () => import('#/views/_core/portal/layout.vue'),
    redirect: '/portal/rfq',
    meta: {
      hideInBreadcrumb: true,
      hideInMenu: true,
      hideInTab: true,
      title: '供应商门户',
      ignoreAccess: true,
    },
    children: [
      {
        name: 'PortalRfq',
        path: 'rfq',
        component: () => import('#/views/_core/portal/rfq.vue'),
        meta: { title: '询价报价', ignoreAccess: true },
      },
      {
        name: 'PortalPo',
        path: 'po',
        component: () => import('#/views/_core/portal/po.vue'),
        meta: { title: '采购订单', ignoreAccess: true },
      },
      {
        name: 'PortalAsn',
        path: 'asn',
        component: () => import('#/views/_core/portal/asn.vue'),
        meta: { title: '到货预报', ignoreAccess: true },
      },
      {
        name: 'PortalPayable',
        path: 'payable',
        component: () => import('#/views/_core/portal/payable.vue'),
        meta: { title: '应付对账', ignoreAccess: true },
      },
      {
        name: 'PortalInvoice',
        path: 'invoice',
        component: () => import('#/views/_core/portal/invoice.vue'),
        meta: { title: '进项发票', ignoreAccess: true },
      },
    ],
  },
];

export { coreRoutes, fallbackNotFoundRoute };
