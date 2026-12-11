<!--
S106：应用管理（WorkBuddy 模式）
- 「可接入的应用」卡片：授权入口，弹窗列出「应用将能读取你的以下信息」；
- 「我的授权」列表：状态、授权范围、撤销——撤销即时生效。
授权成功后展示应用访问 token（第一刀直接展示 + 复制；后续可换成
应用回跳携带 code 的标准 OAuth 流程）。
-->
<script lang="ts" setup>
import { computed, onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElDialog,
  ElInput,
  ElMessage,
  ElMessageBox,
  ElTag,
} from 'element-plus';

import {
  authorizeAppApi,
  getConnectedAppsApi,
  getMyGrantsApi,
  renewGrantApi,
  revokeGrantApi,
  type AppGrantInfo,
  type AuthorizeResult,
  type ConnectedAppInfo,
} from '#/api/core/app-auth';

defineOptions({ name: 'ErpAppManager' });

const apps = ref<ConnectedAppInfo[]>([]);
const grants = ref<AppGrantInfo[]>([]);
const loading = ref(false);

// 授权弹窗
const consentVisible = ref(false);
const consentApp = ref<null | ConnectedAppInfo>(null);
const consenting = ref(false);

// token 展示弹窗（授权成功）
const tokenVisible = ref(false);
const tokenResult = ref<null | AuthorizeResult>(null);
const copied = ref(false);

const activeGrants = computed(() =>
  grants.value.filter((g) => g.status === 'active'),
);

async function load() {
  loading.value = true;
  try {
    const [a, g] = await Promise.all([getConnectedAppsApi(), getMyGrantsApi()]);
    apps.value = a || [];
    grants.value = g || [];
  } catch (error) {
    console.error(error);
  } finally {
    loading.value = false;
  }
}

function scopeLabel(app: ConnectedAppInfo) {
  return app.scopes;
}

function openConsent(app: ConnectedAppInfo) {
  consentApp.value = app;
  consentVisible.value = true;
}

async function confirmConsent() {
  const app = consentApp.value;
  if (!app) return;
  consenting.value = true;
  try {
    const result = await authorizeAppApi(app.code, app.scopes);
    consentVisible.value = false;
    tokenResult.value = result;
    tokenVisible.value = true;
    copied.value = false;
    await load();
  } catch (error) {
    console.error(error);
  } finally {
    consenting.value = false;
  }
}

function copyToken() {
  if (!tokenResult.value) return;
  navigator.clipboard
    .writeText(tokenResult.value.access_token)
    .then(() => {
      copied.value = true;
      ElMessage.success('已复制到剪贴板');
    })
    .catch(() => ElMessage.error('复制失败，请手动选择复制'));
}

// S108：重新获取令牌（轮换语义——旧令牌立即失效）
async function renewToken(grant: AppGrantInfo) {
  try {
    await ElMessageBox.confirm(
      `将为「${grant.app_name}」签发新令牌，旧令牌立即失效。` +
        '请在应用中同步替换，避免两把令牌混用。',
      '重新获取令牌',
      { type: 'warning', confirmButtonText: '签发新令牌' },
    );
  } catch {
    return; // 用户取消
  }
  try {
    tokenResult.value = await renewGrantApi(grant.id);
    tokenVisible.value = true;
    copied.value = false;
    await load();
  } catch (error) {
    console.error(error);
  }
}

async function revoke(grant: AppGrantInfo) {
  try {
    await ElMessageBox.prompt(
      `撤销后「${grant.app_name}」将立即失去数据读取能力。可填写原因留痕：`,
      '撤销授权',
      { inputPlaceholder: '撤销原因（可空）', type: 'warning' },
    ).then(async ({ value }) => {
      await revokeGrantApi(grant.id, value || '');
      ElMessage.success('已撤销');
      await load();
    });
  } catch (error) {
    // 用户取消不算错误
  }
}

onMounted(() => {
  void load();
});
</script>

<template>
  <Page>
    <div class="grid gap-4">
      <ElCard shadow="never">
        <template #header>
          <div class="flex items-center justify-between">
            <span class="font-medium">可接入的应用</span>
            <ElButton :loading="loading" text @click="load">刷新</ElButton>
          </div>
        </template>
        <div class="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div
            v-for="app in apps"
            :key="app.code"
            class="flex items-start justify-between rounded-lg border p-4"
          >
            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-2">
                <span class="text-base font-medium">{{ app.name }}</span>
                <ElTag v-if="app.granted" size="small" type="success">已授权</ElTag>
              </div>
              <div v-if="app.description" class="mt-1 text-sm text-gray-500">
                {{ app.description }}
              </div>
              <div class="mt-2 flex flex-wrap gap-1">
                <ElTag
                  v-for="s in scopeLabel(app)"
                  :key="s"
                  size="small"
                  type="info"
                >
                  {{ s }}
                </ElTag>
              </div>
              <div v-if="app.last_auth_at" class="mt-2 text-xs text-gray-400">
                最近授权：{{ app.last_auth_at }}
              </div>
            </div>
            <div class="ml-3 shrink-0">
              <ElButton size="small" type="primary" @click="openConsent(app)">
                {{ app.granted ? '重新授权' : '授权' }}
              </ElButton>
            </div>
          </div>
          <div v-if="!apps.length && !loading" class="text-sm text-gray-400">
            暂无可接入的应用
          </div>
        </div>
      </ElCard>

      <ElCard shadow="never">
        <template #header>
          <span class="font-medium">我的授权（{{ activeGrants.length }} 个生效中）</span>
        </template>
        <div class="flex flex-col gap-3">
          <div
            v-for="g in grants"
            :key="g.id"
            class="flex items-center justify-between rounded-lg border p-3"
          >
            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-2">
                <span class="font-medium">{{ g.app_name }}</span>
                <ElTag size="small" :type="g.status === 'active' ? 'success' : 'info'">
                  {{ g.status === 'active' ? '授权中' : '已撤销' }}
                </ElTag>
                <ElTag v-for="s in g.scopes" :key="s" size="small">{{ s }}</ElTag>
              </div>
              <div class="mt-1 text-xs text-gray-400">
                <span v-if="g.last_auth_at">授权于 {{ g.last_auth_at }}</span>
                <span v-if="g.revoked_at"> · 撤销于 {{ g.revoked_at }}</span>
              </div>
            </div>
            <div v-if="g.status === 'active'" class="flex shrink-0 gap-2">
              <ElButton size="small" plain @click="renewToken(g)">
                获取新令牌
              </ElButton>
              <ElButton size="small" type="danger" plain @click="revoke(g)">
                撤销授权
              </ElButton>
            </div>
          </div>
          <div v-if="!grants.length" class="text-sm text-gray-400">
            还没有授权任何应用
          </div>
        </div>
      </ElCard>
    </div>

    <!-- 授权确认：对照 WorkBuddy「授权后，XX 将能读取你的以下信息」 -->
    <ElDialog v-model="consentVisible" title="授权确认" width="480px">
      <div v-if="consentApp" class="text-sm">
        <p>
          授权后，<b>{{ consentApp.name }}</b> 将能读取你的以下信息，可在
          「应用管理」中随时撤销授权：
        </p>
        <ul class="mt-3 list-inside list-disc rounded-lg bg-gray-50 p-3 dark:bg-gray-800">
          <li v-for="s in consentApp.scopes" :key="s">{{ s }}</li>
        </ul>
      </div>
      <template #footer>
        <ElButton @click="consentVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="consenting" @click="confirmConsent">
          确认授权
        </ElButton>
      </template>
    </ElDialog>

    <!-- 授权成功：展示应用访问 token -->
    <ElDialog v-model="tokenVisible" title="授权成功" width="560px">
      <div v-if="tokenResult" class="text-sm">
        <p>
          「{{ tokenResult.app_name }}」已获得以下权限：
          <ElTag v-for="s in tokenResult.scopes" :key="s" size="small" class="ml-1">
            {{ s }}
          </ElTag>
        </p>
        <p class="mt-3 text-gray-500">
          请将以下访问令牌配置到应用中（30 天有效；撤销授权或续期轮换后，旧令牌立即失效）：
        </p>
        <ElInput
          :model-value="tokenResult.access_token"
          type="textarea"
          :rows="4"
          readonly
          class="mt-2"
        />
      </div>
      <template #footer>
        <ElButton @click="tokenVisible = false">关闭</ElButton>
        <ElButton type="primary" @click="copyToken">
          {{ copied ? '已复制' : '复制令牌' }}
        </ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
