<script lang="ts" setup>
import type { CrmAccount, CrmPoolRules } from '#/api/core/crm';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Search } from '@vben/icons';

import {
  ElButton,
  ElCard,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  assignCrmPoolApi,
  claimCrmPoolApi,
  getCrmPoolListApi,
  getCrmPoolRulesApi,
  reclaimCrmPoolApi,
  updateCrmPoolRulesApi,
} from '#/api/core/crm';

defineOptions({ name: 'CrmPool' });

const STAGE_LABELS: Record<string, string> = {
  prospect: '潜客',
  intent: '意向',
  won: '成交',
  dormant: '沉睡',
  lost: '流失',
};

const SOURCE_LABELS: Record<string, string> = {
  manual: '手工录入',
  import: '导入',
  wecom: '企业微信',
  outbound: '外呼',
  referral: '转介绍',
  store: '门店',
  other: '其他',
};

const list = ref<CrmAccount[]>([]);
const loading = ref(false);
const total = ref(0);
const currentPage = ref(1);
const pageSize = ref(20);
const keyword = ref('');
const stageFilter = ref<string>();
const selectedIds = ref<string[]>([]);
const rules = ref<CrmPoolRules | null>(null);

const assignVisible = ref(false);
const assigning = ref(false);
const assignForm = reactive({ owner_id: '' });

async function fetchRules() {
  try {
    rules.value = await getCrmPoolRulesApi();
  } catch {
    rules.value = null;
  }
}

const ruleVisible = ref(false);
const ruleSaving = ref(false);
const ruleForm = reactive({
  reclaim_days_default: 30,
  protect_days: 7,
  claim_daily_limit: 20,
  private_limit: 100,
  skip_open_opportunity: true,
});

function openRuleEdit() {
  if (!rules.value) return;
  Object.assign(ruleForm, {
    reclaim_days_default: rules.value.reclaim_days_default,
    protect_days: rules.value.protect_days,
    claim_daily_limit: rules.value.claim_daily_limit,
    private_limit: rules.value.private_limit,
    skip_open_opportunity: rules.value.skip_open_opportunity !== false,
  });
  ruleVisible.value = true;
}

async function saveRules() {
  try {
    ruleSaving.value = true;
    rules.value = await updateCrmPoolRulesApi({ ...ruleForm });
    ElMessage.success('公海规则已更新');
    ruleVisible.value = false;
  } catch {
    ElMessage.error('保存失败（仅管理员可改）');
  } finally {
    ruleSaving.value = false;
  }
}

async function fetchList() {
  try {
    loading.value = true;
    const res = await getCrmPoolListApi({
      page: currentPage.value,
      pageSize: pageSize.value,
      keyword: keyword.value.trim() || undefined,
      stage: stageFilter.value,
    });
    list.value = res.items || [];
    total.value = res.total || 0;
  } catch {
    ElMessage.error('加载公海失败');
  } finally {
    loading.value = false;
  }
}

async function handleClaim(row: CrmAccount) {
  try {
    await ElMessageBox.confirm(`确认领取客户「${row.client_name || row.id}」？`, '领取确认');
    await claimCrmPoolApi(row.id);
    ElMessage.success('领取成功');
    await fetchList();
  } catch (e: any) {
    if (e !== 'cancel' && e?.toString?.() !== 'cancel') {
      ElMessage.error(e?.message || '领取失败');
    }
  }
}

function openAssign() {
  if (!selectedIds.value.length) {
    ElMessage.warning('请先勾选客户');
    return;
  }
  assignForm.owner_id = '';
  assignVisible.value = true;
}

async function handleAssign() {
  if (!assignForm.owner_id.trim()) {
    ElMessage.warning('请填写负责人用户 ID');
    return;
  }
  try {
    assigning.value = true;
    await assignCrmPoolApi(selectedIds.value, assignForm.owner_id.trim());
    ElMessage.success('分配成功');
    assignVisible.value = false;
    selectedIds.value = [];
    await fetchList();
  } catch {
    ElMessage.error('分配失败（需管理员权限）');
  } finally {
    assigning.value = false;
  }
}

async function handleReclaim(dryRun: boolean) {
  try {
    const tip = dryRun ? '试运行回收（不写库）？' : '确认执行逾期回收到公海？';
    await ElMessageBox.confirm(tip, '公海回收');
    const res = await reclaimCrmPoolApi(dryRun);
    const data = (res as any)?.data ?? res;
    const names = (data?.items || [])
      .slice(0, 3)
      .map((item: { client_name?: string; reason?: string }) => `${item.client_name || ''} ${item.reason || ''}`)
      .join('；');
    ElMessage.success(
      `命中 ${data?.count ?? 0} 条${dryRun ? '（试运行）' : ''}${names ? `：${names}` : ''}`,
    );
    if (!dryRun) await fetchList();
  } catch (e: any) {
    if (e !== 'cancel' && e?.toString?.() !== 'cancel') {
      ElMessage.error(e?.message || '回收失败');
    }
  }
}

function handleSelectionChange(rows: CrmAccount[]) {
  selectedIds.value = rows.map((r) => r.id);
}

function handleSearch() {
  currentPage.value = 1;
  fetchList();
}

function handlePageChange(page: number) {
  currentPage.value = page;
  fetchList();
}

function handleSizeChange(size: number) {
  pageSize.value = size;
  currentPage.value = 1;
  fetchList();
}

function formatTime(val?: string | null) {
  if (!val) return '-';
  return val.replace('T', ' ').slice(0, 16);
}

onMounted(async () => {
  await Promise.all([fetchList(), fetchRules()]);
});
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none">
      <div class="mb-3 rounded bg-gray-50 p-3 text-sm text-gray-600" v-if="rules">
        {{ rules.summary || `规则：默认 ${rules.reclaim_days_default} 天未跟进入公海` }}
        <ElButton class="ml-2" link type="primary" @click="openRuleEdit">修改规则</ElButton>
      </div>

      <div class="mb-4 flex flex-wrap items-center gap-3">
        <ElSelect
          v-model="stageFilter"
          clearable
          placeholder="生命周期"
          style="width: 130px"
          @change="handleSearch"
        >
          <ElOption
            v-for="(label, value) in STAGE_LABELS"
            :key="value"
            :label="label"
            :value="value"
          />
        </ElSelect>
        <ElInput
          v-model="keyword"
          clearable
          placeholder="客户名 / 手机 / 编号"
          style="width: 220px"
          :prefix-icon="Search"
          @keyup.enter="handleSearch"
        />
        <ElButton type="primary" @click="handleSearch">查询</ElButton>
        <ElButton @click="openAssign">批量分配</ElButton>
        <ElButton @click="handleReclaim(true)">试运行回收</ElButton>
        <ElButton type="danger" plain @click="handleReclaim(false)">执行回收</ElButton>
      </div>

      <ElTable
        v-loading="loading"
        :data="list"
        stripe
        style="width: 100%"
        @selection-change="handleSelectionChange"
      >
        <ElTableColumn type="selection" width="48" />
        <ElTableColumn type="index" label="序号" width="60" />
        <ElTableColumn prop="client_name" label="客户名称" min-width="140" />
        <ElTableColumn prop="client_phone" label="手机号" min-width="120" />
        <ElTableColumn label="生命周期" width="100" align="center">
          <template #default="{ row }">
            <ElTag>{{ STAGE_LABELS[row.stage] || row.stage }}</ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="来源" width="110" align="center">
          <template #default="{ row }">
            {{ SOURCE_LABELS[row.source] || row.source }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="入池时间" min-width="140">
          <template #default="{ row }">
            {{ formatTime(row.pool_entered_at) }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="最近跟进" min-width="140">
          <template #default="{ row }">
            {{ formatTime(row.last_follow_at) }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="remark" label="备注" min-width="140" show-overflow-tooltip />
        <ElTableColumn label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <ElButton link type="primary" @click="handleClaim(row)">领取</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>

      <div class="mt-4 flex justify-end">
        <el-pagination
          :current-page="currentPage"
          :page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="total"
          background
          layout="total, sizes, prev, pager, next, jumper"
          @current-change="handlePageChange"
          @size-change="handleSizeChange"
        />
      </div>
    </ElCard>

    <ElDialog v-model="assignVisible" title="批量分配公海客户" width="420px" destroy-on-close>
      <ElForm label-width="100px">
        <ElFormItem label="已选" >
          {{ selectedIds.length }} 条
        </ElFormItem>
        <ElFormItem label="负责人 ID" required>
          <ElInput v-model="assignForm.owner_id" placeholder="目标用户 UUID" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="assignVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="assigning" @click="handleAssign">分配</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="ruleVisible" title="公海规则" width="480px" destroy-on-close>
      <ElForm label-width="140px">
        <ElFormItem label="未跟进天数">
          <ElInputNumber v-model="ruleForm.reclaim_days_default" :min="1" :max="365" />
        </ElFormItem>
        <ElFormItem label="领取保护期(天)">
          <ElInputNumber v-model="ruleForm.protect_days" :min="0" :max="365" />
        </ElFormItem>
        <ElFormItem label="每日领取上限">
          <ElInputNumber v-model="ruleForm.claim_daily_limit" :min="1" :max="500" />
        </ElFormItem>
        <ElFormItem label="私海上限">
          <ElInputNumber v-model="ruleForm.private_limit" :min="1" :max="5000" />
        </ElFormItem>
        <ElFormItem label="进行中商机不回收">
          <ElSwitch v-model="ruleForm.skip_open_opportunity" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="ruleVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="ruleSaving" @click="saveRules">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
