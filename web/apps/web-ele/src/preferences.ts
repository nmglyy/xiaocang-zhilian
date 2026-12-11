import { defineOverridesPreferences } from '@vben/preferences';

import Logo from '#/asset/logo.png';

/**
 * @description 项目配置文件
 * 只需要覆盖项目中的一部分配置，不需要的配置不用覆盖，会自动使用默认配置
 * !!! 更改配置后请清空缓存，否则可能不生效
 */
export const overridesPreferences = defineOverridesPreferences({
  // overrides
  app: {
    name: import.meta.env.VITE_APP_TITLE,
    enableRefreshToken: true,
    accessMode: 'mixed',
    authPageLayout: 'panel-center',
    layout: 'mixed-nav',
    date: '2026',
    // 登录后默认进入经营分析，而不是低代码 page-render 首页
    defaultHomePath: '/analytics',
  },
  theme: {
    mode: 'light',
  },
  copyright: {
    companyName: '销仓智联',
    companySiteLink: 'https://ld3.cc',
    date: '2026',
    enable: true,
    icp: '',
    icpLink: '',
    settingShow: true,
  },
  logo: {
    enable: true,
    fit: 'contain',
    source: Logo,
  },
});



