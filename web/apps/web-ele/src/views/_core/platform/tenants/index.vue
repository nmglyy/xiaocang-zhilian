<script lang="ts" setup>
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue';
import { useRouter } from 'vue-router';

import {
  ElButton,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElOption,
  ElSelect,
  ElSpace,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  clearPlatformSession,
  createPlatformTenantApi,
  getPlatformToken,
  getPlatformUser,
  listDemoLeadsApi,
  listPlatformPlansApi,
  listTenantOverviewApi,
  provisionPlatformTenantApi,
  setPlatformTenantStatusApi,
  type DemoLead,
  type PlatformClient,
  type PlatformPlan,
  type TenantOverview,
} from '#/api/core/platform';

defineOptions({ name: 'PlatformTenants' });

const router = useRouter();
const loading = ref(false);
const tenants = ref<TenantOverview[]>([]);
const plans = ref<PlatformPlan[]>([]);
const leads = ref<DemoLead[]>([]);
const userName = computed(() => getPlatformUser()?.realName || getPlatformUser()?.username || '平台管理员');
const totals = computed(() => {
  return tenants.value.reduce(
    (acc, t) => {
      acc.users += t.user_count || 0;
      acc.accounts += t.account_count || 0;
      acc.leads += t.lead_count || 0;
      acc.opps += t.opportunity_count || 0;
      acc.groups += t.group_chat_count || 0;
      return acc;
    },
    { users: 0, accounts: 0, leads: 0, opps: 0, groups: 0 },
  );
});
let pollTimer: ReturnType<typeof setInterval> | null = null;

const createVisible = ref(false);
const createForm = reactive({
  name: '',
  slug: '',
  plan_code: '',
  contact_name: '',
  contact_email: '',
  admin_username: 'admin',
  admin_password: '123456',
});

const statusMap: Record<string, { label: string; type: 'info' | 'success' | 'warning' | 'danger' }> = {
  draft: { label: '草稿', type: 'info' },
  provisioning: { label: '开通中', type: 'warning' },
  active: { label: '正常', type: 'success' },
  suspended: { label: '停用', type: 'danger' },
  failed: { label: '失败', type: 'danger' },
  deleted: { label: '已删除', type: 'info' },
};

async function ensureAuth() {
  if (!getPlatformToken()) {
    await router.replace('/platform/login');
    return false;
  }
  return true;
}

async function loadData() {
  if (!(await ensureAuth())) return;
  loading.value = true;
  try {
    const [list, planList, leadList] = await Promise.all([
      listTenantOverviewApi(),
      listPlatformPlansApi().catch(() => [] as PlatformPlan[]),
      listDemoLeadsApi().catch(() => [] as DemoLead[]),
    ]);
    tenants.value = Array.isArray(list) ? list : [];
    plans.value = Array.isArray(planList) ? planList : [];
    leads.value = Array.isArray(leadList) ? leadList : [];
  } catch (error: any) {
    const msg = error?.msg || error?.detail || error?.message || '加载失败';
    if (String(msg).includes('401') || String(msg).includes('令牌') || String(msg).includes('登录')) {
      clearPlatformSession();
      await router.replace('/platform/login');
      return;
    }
    ElMessage.error(msg);
  } finally {
    loading.value = false;
  }
}

const modeLabel: Record<string, string> = {
  saas: 'SaaS',
  oem: 'OEM',
  private: '私有化',
};

function openCreate() {
  createForm.name = '';
  createForm.slug = '';
  createForm.plan_code = plans.value[0]?.code || '';
  createForm.contact_name = '';
  createForm.contact_email = '';
  createForm.admin_username = 'admin';
  createForm.admin_password = '123456';
  createVisible.value = true;
}

async function submitCreate() {
  if (!createForm.name || !createForm.slug) {
    ElMessage.warning('请填写名称与 slug');
    return;
  }
  try {
    await createPlatformTenantApi({
      name: createForm.name,
      slug: createForm.slug.toLowerCase(),
      plan_code: createForm.plan_code || undefined,
      contact_name: createForm.contact_name,
      contact_email: createForm.contact_email,
      admin_username: createForm.admin_username,
      admin_password: createForm.admin_password,
    });
    ElMessage.success('已创建租户草稿');
    createVisible.value = false;
    await loadData();
  } catch (error: any) {
    ElMessage.error(error?.msg || error?.detail || error?.message || '创建失败');
  }
}

function openTenantPortal(row: TenantOverview) {
  const url = row.portal_url || (row.primary_domain ? `https://${row.primary_domain}` : '');
  if (!url) {
    ElMessage.warning('该租户尚未配置域名');
    return;
  }
  window.open(url, '_blank', 'noopener,noreferrer');
}

async function handleProvision(row: PlatformClient | TenantOverview) {
  try {
    const res = await provisionPlatformTenantApi(row.id, {
      async_mode: true,
      force: row.status === 'failed',
      admin_username: 'admin',
    });
    ElMessage.success((res as any)?.message || '已提交开通任务');
    await loadData();
  } catch (error: any) {
    ElMessage.error(error?.msg || error?.detail || error?.message || '开通失败');
  }
}

async function handleStatus(row: PlatformClient | TenantOverview, status: 'active' | 'suspended') {
  try {
    await setPlatformTenantStatusApi(row.id, status);
    ElMessage.success(status === 'active' ? '已启用' : '已停用');
    await loadData();
  } catch (error: any) {
    ElMessage.error(error?.msg || error?.detail || error?.message || '操作失败');
  }
}

function logout() {
  clearPlatformSession();
  router.replace('/platform/login');
}

onMounted(async () => {
  await loadData();
  pollTimer = setInterval(() => {
    if (tenants.value.some((t) => t.status === 'provisioning')) {
      loadData();
    }
  }, 5000);
});

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer);
});
</script>

<template>
  <div class="platform-tenants">
    <header class="platform-tenants__header">
      <div>
        <h1>租户管理</h1>
        <p>跨租户数据概览（只读）· 创建 / 开通 / 启停 · 打开租户后台需用该租户账号登录</p>
      </div>
      <ElSpace>
        <span class="platform-tenants__user">{{ userName }}</span>
        <ElButton @click="loadData">刷新</ElButton>
        <ElButton type="primary" @click="openCreate">新建租户</ElButton>
        <ElButton link type="danger" @click="logout">退出</ElButton>
      </ElSpace>
    </header>

    <div class="platform-tenants__stats">
      <div class="platform-tenants__stat">
        <strong>{{ tenants.length }}</strong>
        <span>租户</span>
      </div>
      <div class="platform-tenants__stat">
        <strong>{{ totals.users }}</strong>
        <span>用户合计</span>
      </div>
      <div class="platform-tenants__stat">
        <strong>{{ totals.accounts }}</strong>
        <span>客户合计</span>
      </div>
      <div class="platform-tenants__stat">
        <strong>{{ totals.leads }}</strong>
        <span>线索合计</span>
      </div>
      <div class="platform-tenants__stat">
        <strong>{{ totals.opps }}</strong>
        <span>商机合计</span>
      </div>
      <div class="platform-tenants__stat">
        <strong>{{ totals.groups }}</strong>
        <span>客户群合计</span>
      </div>
    </div>

    <ElTable v-loading="loading" :data="tenants" stripe border>
      <ElTableColumn prop="name" label="名称" min-width="120" />
      <ElTableColumn prop="slug" label="Slug" width="100" />
      <ElTableColumn prop="primary_domain" label="域名" min-width="140" />
      <ElTableColumn label="状态" width="100">
        <template #default="{ row }">
          <ElTag :type="statusMap[row.status]?.type || 'info'" size="small">
            {{ statusMap[row.status]?.label || row.status }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn prop="user_count" label="用户" width="70" align="right" />
      <ElTableColumn prop="account_count" label="客户" width="70" align="right" />
      <ElTableColumn prop="lead_count" label="线索" width="70" align="right" />
      <ElTableColumn prop="opportunity_count" label="商机" width="70" align="right" />
      <ElTableColumn prop="group_chat_count" label="客户群" width="80" align="right" />
      <ElTableColumn prop="created_at" label="创建时间" width="160" />
      <ElTableColumn label="操作" width="280" fixed="right">
        <template #default="{ row }">
          <ElSpace wrap>
            <ElButton
              v-if="row.portal_url || row.primary_domain"
              link
              type="primary"
              @click="openTenantPortal(row)"
            >
              打开后台
            </ElButton>
            <ElButton
              v-if="['draft', 'failed'].includes(row.status)"
              link
              type="primary"
              @click="handleProvision(row)"
            >
              开通
            </ElButton>
            <ElButton
              v-if="row.status === 'active'"
              link
              type="warning"
              @click="handleStatus(row, 'suspended')"
            >
              停用
            </ElButton>
            <ElButton
              v-if="row.status === 'suspended'"
              link
              type="success"
              @click="handleStatus(row, 'active')"
            >
              启用
            </ElButton>
            <ElButton
              v-if="row.status === 'provisioning'"
              link
              disabled
            >
              开通中…
            </ElButton>
          </ElSpace>
        </template>
      </ElTableColumn>
    </ElTable>

    <section class="platform-tenants__leads">
      <div class="platform-tenants__leads-head">
        <h2>预约演示线索</h2>
        <span>来自官网门户</span>
      </div>
      <ElTable v-loading="loading" :data="leads" stripe border empty-text="暂无线索">
        <ElTableColumn prop="created_at" label="提交时间" width="170" />
        <ElTableColumn prop="company" label="公司" min-width="140" />
        <ElTableColumn prop="name" label="联系人" width="100" />
        <ElTableColumn prop="phone" label="手机" width="130" />
        <ElTableColumn label="需求" width="100">
          <template #default="{ row }">
            {{ modeLabel[row.mode] || row.mode }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="note" label="备注" min-width="160" show-overflow-tooltip />
        <ElTableColumn prop="status" label="状态" width="90" />
      </ElTable>
    </section>

    <ElDialog v-model="createVisible" title="新建租户" width="480px" destroy-on-close>
      <ElForm label-width="100px">
        <ElFormItem label="名称" required>
          <ElInput v-model="createForm.name" placeholder="公司名称" />
        </ElFormItem>
        <ElFormItem label="Slug" required>
          <ElInput v-model="createForm.slug" placeholder="小写字母数字，如 acme" />
        </ElFormItem>
        <ElFormItem label="套餐">
          <ElSelect v-model="createForm.plan_code" clearable placeholder="可选" style="width: 100%">
            <ElOption
              v-for="p in plans"
              :key="p.code"
              :label="`${p.name} (${p.code})`"
              :value="p.code"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="联系人">
          <ElInput v-model="createForm.contact_name" />
        </ElFormItem>
        <ElFormItem label="邮箱">
          <ElInput v-model="createForm.contact_email" />
        </ElFormItem>
        <ElFormItem label="首管账号">
          <ElInput v-model="createForm.admin_username" />
        </ElFormItem>
        <ElFormItem label="首管密码">
          <ElInput v-model="createForm.admin_password" type="password" show-password />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitCreate">创建草稿</ElButton>
      </template>
    </ElDialog>
  </div>
</template>

<style scoped>
.platform-tenants {
  min-height: 100vh;
  padding: 24px 32px;
  background: #f1f5f9;
}
.platform-tenants__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  margin-bottom: 16px;
}
.platform-tenants__header h1 {
  margin: 0;
  font-size: 22px;
  color: #0f172a;
}
.platform-tenants__header p {
  margin: 6px 0 0;
  color: #64748b;
  font-size: 13px;
}
.platform-tenants__user {
  color: #475569;
  font-size: 13px;
}
.platform-tenants__stats {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 16px;
}
.platform-tenants__stat {
  min-width: 100px;
  padding: 12px 16px;
  background: #fff;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
}
.platform-tenants__stat strong {
  display: block;
  font-size: 20px;
  color: #0f172a;
  line-height: 1.2;
}
.platform-tenants__stat span {
  font-size: 12px;
  color: #64748b;
}
.platform-tenants__leads {
  margin-top: 28px;
}
.platform-tenants__leads-head {
  display: flex;
  align-items: baseline;
  gap: 12px;
  margin-bottom: 12px;
}
.platform-tenants__leads-head h2 {
  margin: 0;
  font-size: 18px;
  color: #0f172a;
}
.platform-tenants__leads-head span {
  color: #94a3b8;
  font-size: 12px;
}
</style>
