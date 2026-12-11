import type { PwaOptions } from '@vite-pwa/vitepress';
import type { HeadConfig } from 'vitepress';

import { resolve } from 'node:path';

import {
  viteArchiverPlugin,
  viteVxeTableImportsPlugin,
} from '@vben/vite-config';

import {
  GitChangelog,
  GitChangelogMarkdownSection,
} from '@nolebase/vitepress-plugin-git-changelog/vite';
import tailwind from 'tailwindcss';
import { defineConfig, postcssIsolateStyles } from 'vitepress';
import {
  groupIconMdPlugin,
  groupIconVitePlugin,
} from 'vitepress-plugin-group-icons';

import { demoPreviewPlugin } from './plugins/demo-preview';
import { search as zhSearch } from './zh.mts';

export const shared = defineConfig({
  appearance: 'dark',
  head: head(),
  markdown: {
    preConfig(md) {
      md.use(demoPreviewPlugin);
      md.use(groupIconMdPlugin);
    },
  },
  pwa: pwa(),
  srcDir: 'src',
  srcExclude: ['**/_archive/**'],
  themeConfig: {
    i18nRouting: true,
    logo: '/logo.svg',
    search: {
      options: {
        locales: {
          ...zhSearch,
        },
      },
      provider: 'local',
    },
    siteTitle: '销仓智联',
    socialLinks: [
      { icon: 'github', link: 'https://github.com/jiangzhikj/zq-platform' },
    ],
  },
  title: '销仓智联',
  titleTemplate: ':title · 操作说明',
  vite: {
    build: {
      chunkSizeWarningLimit: Infinity,
      minify: 'terser',
    },
    css: {
      postcss: {
        plugins: [
          tailwind(),
          postcssIsolateStyles({ includeFiles: [/vp-doc\.css/] }),
        ],
      },
      preprocessorOptions: {
        scss: {
          api: 'modern',
        },
      },
    },
    json: {
      stringify: true,
    },
    plugins: [
      GitChangelog({
        mapAuthors: [
          {
            mapByNameAliases: ['Vben'],
            name: 'vben',
            username: 'anncwb',
          },
          {
            name: 'vince',
            username: 'vince292007',
          },
          {
            name: 'Li Kui',
            username: 'likui628',
          },
        ],
        repoURL: () => 'https://github.com/jiangzhikj/zq-platform',
      }),
      // 产品文档不展示贡献者头像区（默认 Gravatar 在国内常超时）
      GitChangelogMarkdownSection({
        sections: {
          disableContributors: true,
        },
      }),
      // 若 changelog 数据里仍含 gravatar，改写为国内镜像
      {
        name: 'rewrite-gravatar-to-cravatar',
        enforce: 'post' as const,
        transform(code: string) {
          if (!code.includes('gravatar.com/avatar')) return null;
          return code.replaceAll(
            'https://gravatar.com/avatar/',
            'https://cravatar.cn/avatar/',
          );
        },
      },
      viteArchiverPlugin({ outputDir: '.vitepress' }),
      groupIconVitePlugin(),
      await viteVxeTableImportsPlugin(),
    ],
    server: {
      fs: {
        allow: ['../..'],
      },
      host: true,
      port: 6173,
    },

    ssr: {
      external: ['@vue/repl'],
    },
  },
});

function head(): HeadConfig[] {
  return [
    ['meta', { content: '销仓智联', name: 'author' }],
    [
      'meta',
      {
        content: '销仓智联,进销存,POS收银,多租户,ERP,操作说明',
        name: 'keywords',
      },
    ],
    ['link', { href: '/favicon.ico', rel: 'icon', type: 'image/svg+xml' }],
    [
      'meta',
      {
        content:
          'width=device-width,initial-scale=1,minimum-scale=1.0,maximum-scale=1.0,user-scalable=no',
        name: 'viewport',
      },
    ],
    ['link', { href: '/favicon.ico', rel: 'icon' }],
  ];
}

function pwa(): PwaOptions {
  return {
    includeManifestIcons: false,
    manifest: {
      description: '销仓智联产品操作说明',
      icons: [
        {
          sizes: '192x192',
          src: '/logo.svg',
          type: 'image/svg+xml',
        },
      ],
      id: '/',
      name: '销仓智联文档',
      short_name: '销仓智联',
      theme_color: '#ffffff',
    },
    outDir: resolve(process.cwd(), '.vitepress/dist'),
    registerType: 'autoUpdate',
    workbox: {
      globPatterns: ['**/*.{css,js,html,svg,png,ico,txt,woff2}'],
      maximumFileSizeToCacheInBytes: 5 * 1024 * 1024,
    },
  };
}
