<script lang="ts" setup>
import { computed } from 'vue';

import { LanguageToggle, ThemeToggle } from '@vben/layouts';
import { preferences } from '@vben/preferences';

import LogoMark from '#/asset/logo.png';
import LogoWhite from '#/asset/logo-white.png';
import { $t } from '#/locales';

const appName = computed(() => preferences.app.name || '销仓智联');
const year = computed(() => preferences.copyright.date || new Date().getFullYear());
const company = computed(() => preferences.copyright.companyName || appName.value);
</script>

<template>
  <div class="auth-page">
    <aside class="auth-brand">
      <div class="auth-brand__glow auth-brand__glow--a" />
      <div class="auth-brand__glow auth-brand__glow--b" />
      <div class="auth-brand__grid" />

      <div class="auth-brand__top">
        <img :src="LogoWhite" :alt="appName" class="auth-brand__logo-full" />
      </div>

      <div class="auth-brand__hero">
        <p class="auth-brand__eyebrow">Enterprise Platform</p>
        <h1 class="auth-brand__title">
          让经营数据<br />
          清晰可控
        </h1>
        <p class="auth-brand__desc">
          {{ $t('authentication.pageDesc') }}
        </p>
        <ul class="auth-brand__points">
          <li>进销存一体化</li>
          <li>客户与售后协同</li>
          <li>经营分析一目了然</li>
        </ul>
      </div>

      <p class="auth-brand__copy">
        © {{ year }} {{ company }}
      </p>
    </aside>

    <main class="auth-main">
      <div class="auth-main__toolbar">
        <LanguageToggle class="mr-1" />
        <ThemeToggle />
      </div>

      <div class="auth-main__panel">
        <div class="auth-main__mobile-brand">
          <img :src="LogoMark" :alt="appName" class="auth-brand__logo" />
          <span>{{ appName }}</span>
        </div>

        <RouterView v-slot="{ Component, route }">
          <Transition appear mode="out-in" name="auth-fade">
            <KeepAlive :include="['Login']">
              <component
                :is="Component"
                :key="route.fullPath"
                class="auth-main__form"
              />
            </KeepAlive>
          </Transition>
        </RouterView>
      </div>
    </main>
  </div>
</template>

<style scoped>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&family=Noto+Sans+SC:wght@400;500;700&display=swap');

.auth-page {
  --auth-ink: #0f172a;
  --auth-muted: #64748b;
  --auth-panel: #f4f6f9;

  display: flex;
  min-height: 100vh;
  min-height: 100dvh;
  font-family: 'IBM Plex Sans', 'Noto Sans SC', sans-serif;
  background: var(--auth-panel);
  color: var(--auth-ink);
}

.auth-brand {
  position: relative;
  display: none;
  flex-direction: column;
  width: min(56%, 720px);
  padding: 40px 52px 28px;
  overflow: hidden;
  color: #e2e8f0;
  background: linear-gradient(160deg, #0b1220 0%, #15243a 52%, #0f1b2d 100%);
}

@media (min-width: 960px) {
  .auth-brand {
    display: flex;
  }
}

.auth-brand__grid {
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgb(148 163 184 / 9%) 1px, transparent 1px),
    linear-gradient(90deg, rgb(148 163 184 / 9%) 1px, transparent 1px);
  background-size: 44px 44px;
  mask-image: radial-gradient(ellipse 85% 70% at 28% 38%, #000 15%, transparent 72%);
  pointer-events: none;
}

.auth-brand__glow {
  position: absolute;
  border-radius: 50%;
  filter: blur(90px);
  pointer-events: none;
}

.auth-brand__glow--a {
  top: -14%;
  left: -10%;
  width: 440px;
  height: 440px;
  background: rgb(37 99 235 / 30%);
  animation: auth-float 11s ease-in-out infinite;
}

.auth-brand__glow--b {
  right: -12%;
  bottom: 4%;
  width: 340px;
  height: 340px;
  background: rgb(14 165 233 / 16%);
  animation: auth-float 13s ease-in-out infinite reverse;
}

.auth-brand__top,
.auth-brand__hero,
.auth-brand__copy {
  position: relative;
  z-index: 1;
}

.auth-brand__top {
  display: flex;
  align-items: center;
  gap: 12px;
}

.auth-brand__logo {
  width: 36px;
  height: 36px;
  object-fit: contain;
}

.auth-brand__logo-full {
  height: 40px;
  width: auto;
  max-width: 220px;
  object-fit: contain;
}

.auth-brand__name {
  font-size: 18px;
  font-weight: 600;
  letter-spacing: 0.02em;
  color: #f8fafc;
}

.auth-brand__hero {
  display: flex;
  flex: 1;
  flex-direction: column;
  justify-content: center;
  max-width: 460px;
  padding: 56px 0 40px;
}

.auth-brand__eyebrow {
  margin: 0 0 18px;
  font-size: 12px;
  font-weight: 500;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: #93c5fd;
}

.auth-brand__title {
  margin: 0;
  font-size: clamp(34px, 4vw, 50px);
  font-weight: 700;
  line-height: 1.16;
  letter-spacing: -0.025em;
  color: #f8fafc;
}

.auth-brand__desc {
  margin: 22px 0 0;
  max-width: 340px;
  font-size: 15px;
  line-height: 1.75;
  color: #94a3b8;
}

.auth-brand__points {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin: 40px 0 0;
  padding: 0;
  list-style: none;
}

.auth-brand__points li {
  padding: 8px 14px;
  border: 1px solid rgb(148 163 184 / 24%);
  border-radius: 999px;
  background: rgb(15 23 42 / 40%);
  font-size: 13px;
  color: #cbd5e1;
  backdrop-filter: blur(6px);
}

.auth-brand__copy {
  margin: 0;
  font-size: 12px;
  color: #64748b;
}

.auth-main {
  position: relative;
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  background: #f4f6f9;
}

.auth-main__toolbar {
  position: absolute;
  top: 18px;
  right: 18px;
  z-index: 2;
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px;
  border-radius: 999px;
  background: rgb(255 255 255 / 80%);
  box-shadow: 0 1px 2px rgb(15 23 42 / 6%);
  backdrop-filter: blur(8px);
}

.auth-main__panel {
  display: flex;
  flex: 1;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 28px;
  padding: 80px 28px 48px;
}

.auth-main__mobile-brand {
  display: none;
  align-items: center;
  gap: 10px;
  font-size: 18px;
  font-weight: 600;
  color: var(--auth-ink);
}

.auth-main__form {
  width: 100%;
  max-width: 400px;
  padding: 36px 32px 32px;
  border: 1px solid rgb(15 23 42 / 6%);
  border-radius: 20px;
  background: #fff;
  box-shadow:
    0 1px 2px rgb(15 23 42 / 4%),
    0 24px 48px -20px rgb(15 23 42 / 12%);
}

.auth-main__form :deep(h2) {
  margin-bottom: 8px !important;
  font-size: 26px !important;
  font-weight: 700 !important;
  letter-spacing: -0.02em;
  color: var(--auth-ink);
}

.auth-main__form :deep(.text-muted-foreground),
.auth-main__form :deep(.login-extra__link) {
  color: var(--auth-muted) !important;
}

.auth-main__form :deep(button[aria-label='login']) {
  height: 44px;
  margin-top: 4px;
  font-size: 15px;
  font-weight: 600;
  border-radius: 10px;
}

@keyframes auth-float {
  0%,
  100% {
    transform: translate3d(0, 0, 0);
  }
  50% {
    transform: translate3d(16px, 20px, 0);
  }
}

.auth-fade-enter-active,
.auth-fade-leave-active {
  transition:
    opacity 0.22s ease,
    transform 0.22s ease;
}

.auth-fade-enter-from,
.auth-fade-leave-to {
  opacity: 0;
  transform: translateY(8px);
}

@media (max-width: 959px) {
  .auth-main {
    background:
      radial-gradient(ellipse 100% 45% at 50% -8%, rgb(37 99 235 / 10%), transparent 55%),
      #f4f6f9;
  }

  .auth-main__mobile-brand {
    display: flex;
  }

  .auth-main__form {
    box-shadow:
      0 1px 2px rgb(15 23 42 / 4%),
      0 18px 36px -18px rgb(15 23 42 / 14%);
  }
}
</style>
