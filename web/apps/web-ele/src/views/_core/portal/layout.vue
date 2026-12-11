<script lang="ts" setup>
import { computed, onMounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';

import { ElButton, ElMessage } from 'element-plus';

import { portalMeApi, type PortalMe } from '#/api/core/portal';

defineOptions({ name: 'PortalLayout' });

const router = useRouter();
const route = useRoute();
const me = ref<null | PortalMe>(null);

const nav = [
  { path: '/portal/rfq', title: '询价报价' },
  { path: '/portal/po', title: '采购订单' },
  { path: '/portal/asn', title: '到货预报' },
  { path: '/portal/payable', title: '应付对账' },
  { path: '/portal/invoice', title: '进项发票' },
];

const active = computed(() => route.path);

onMounted(async () => {
  const token = localStorage.getItem('portal_access_token');
  if (!token) {
    router.replace('/portal/login');
    return;
  }
  try {
    me.value = await portalMeApi();
  } catch {
    localStorage.removeItem('portal_access_token');
    router.replace('/portal/login');
  }
});

function logout() {
  localStorage.removeItem('portal_access_token');
  localStorage.removeItem('portal_refresh_token');
  ElMessage.success('已退出');
  router.replace('/portal/login');
}
</script>

<template>
  <div class="portal-shell">
    <header class="portal-header">
      <div class="brand">
        <span class="brand-name">供应商门户</span>
        <span v-if="me" class="brand-sub">{{ me.supplier_name }}</span>
      </div>
      <nav class="portal-nav">
        <RouterLink
          v-for="item in nav"
          :key="item.path"
          :class="{ active: active.startsWith(item.path) }"
          :to="item.path"
        >
          {{ item.title }}
        </RouterLink>
      </nav>
      <div class="portal-user">
        <span v-if="me">{{ me.name || me.username }}</span>
        <ElButton size="small" text type="primary" @click="logout">退出</ElButton>
      </div>
    </header>
    <main class="portal-main">
      <RouterView />
    </main>
  </div>
</template>

<style scoped>
.portal-shell {
  min-height: 100vh;
  background: linear-gradient(165deg, #f3f6f4 0%, #e8eef2 45%, #f7f5f0 100%);
  color: #1c2b24;
}
.portal-header {
  display: flex;
  align-items: center;
  gap: 24px;
  padding: 14px 28px;
  border-bottom: 1px solid rgba(28, 43, 36, 0.08);
  background: rgba(255, 255, 255, 0.72);
  backdrop-filter: blur(8px);
}
.brand {
  display: flex;
  flex-direction: column;
  min-width: 160px;
}
.brand-name {
  font-family: 'Segoe UI', 'PingFang SC', sans-serif;
  font-size: 18px;
  font-weight: 700;
  letter-spacing: 0.02em;
}
.brand-sub {
  font-size: 12px;
  color: #5a6b62;
}
.portal-nav {
  display: flex;
  flex: 1;
  gap: 8px;
  flex-wrap: wrap;
}
.portal-nav a {
  padding: 6px 12px;
  border-radius: 6px;
  color: #3a4a42;
  text-decoration: none;
  font-size: 14px;
}
.portal-nav a.active,
.portal-nav a:hover {
  background: #1c2b24;
  color: #f7f5f0;
}
.portal-user {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}
.portal-main {
  max-width: 1100px;
  margin: 0 auto;
  padding: 24px 20px 48px;
}
</style>
