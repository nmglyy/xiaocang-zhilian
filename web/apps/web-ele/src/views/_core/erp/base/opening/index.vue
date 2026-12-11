<script lang="ts" setup>
import type { OpeningImportResult, OpeningStatusItem } from '#/api/core/erp-opening';

import { computed, onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { FileExcelOutlined, ReloadOutlined, UploadOutlined } from '@vben/icons';

import {
  ElButton,
  ElCard,
  ElMessage,
  ElMessageBox,
  ElTag,
  ElUpload,
} from 'element-plus';

import {
  downloadOpeningTemplateApi,
  getOpeningStatusApi,
  importOpeningAccountApi,
  importOpeningInventoryApi,
  importOpeningPartnerApi,
  setOpeningLockApi,
} from '#/api/core/erp-opening';

defineOptions({ name: 'ErpOpening' });

const loading = ref(false);
const statusList = ref<OpeningStatusItem[]>([]);
const lastResult = ref<OpeningImportResult | null>(null);
const lastResultTitle = ref('');

const statusMap = computed(() => {
  const map: Record<string, OpeningStatusItem> = {};
  for (const item of statusList.value) {
    map[item.scope] = item;
  }
  return map;
});

async function loadStatus() {
  loading.value = true;
  try {
    statusList.value = await getOpeningStatusApi();
  } catch (error) {
    console.error(error);
    ElMessage.error('获取期初锁定状态失败');
  } finally {
    loading.value = false;
  }
}

function isLocked(scope: string) {
  return Boolean(statusMap.value[scope]?.is_locked);
}

async function toggleLock(scope: 'inventory' | 'partner' | 'account' | 'all', locked: boolean) {
  const action = locked ? '锁定' : '解锁';
  try {
    await ElMessageBox.confirm(
      locked
        ? `${action}后将禁止再修改对应期初数据，确认继续？`
        : `确认${action}期初？解锁后可再次导入/修改期初。`,
      `${action}期初`,
      { type: 'warning' },
    );
  } catch {
    return;
  }
  try {
    await setOpeningLockApi({ scope, locked });
    ElMessage.success(`${action}成功`);
    await loadStatus();
  } catch (error: any) {
    ElMessage.error(error?.message || `${action}失败`);
  }
}

function triggerDownload(blob: Blob, filename: string) {
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  window.URL.revokeObjectURL(url);
}

async function downloadTemplate(kind: 'inventory' | 'partner' | 'account') {
  try {
    const blob = await downloadOpeningTemplateApi(kind);
    const names = {
      inventory: '期初库存导入模板.xlsx',
      partner: '期初往来导入模板.xlsx',
      account: '期初账户导入模板.xlsx',
    };
    triggerDownload(blob, names[kind]);
  } catch (error: any) {
    ElMessage.error(error?.message || '模板下载失败');
  }
}

function showResult(title: string, result: OpeningImportResult) {
  lastResultTitle.value = title;
  lastResult.value = result;
  if (result.error_count > 0) {
    ElMessage.warning(`${title}：成功 ${result.success_count}，失败 ${result.error_count}`);
  } else {
    ElMessage.success(`${title}：成功 ${result.success_count} 行`);
  }
}

async function onImportInventory(option: any) {
  try {
    const res: any = await importOpeningInventoryApi(option.file as File);
    const data = (res?.data ?? res) as OpeningImportResult;
    showResult('库存期初导入', data);
    option.onSuccess?.(res);
  } catch (error: any) {
    option.onError?.(error);
    ElMessage.error(error?.message || '库存期初导入失败');
  }
}

async function onImportPartner(option: any) {
  try {
    const res: any = await importOpeningPartnerApi(option.file as File);
    const data = (res?.data ?? res) as OpeningImportResult;
    showResult('往来期初导入', data);
    option.onSuccess?.(res);
  } catch (error: any) {
    option.onError?.(error);
    ElMessage.error(error?.message || '往来期初导入失败');
  }
}

async function onImportAccount(option: any) {
  try {
    const res: any = await importOpeningAccountApi(option.file as File);
    const data = (res?.data ?? res) as OpeningImportResult;
    showResult('账户期初导入', data);
    option.onSuccess?.(res);
  } catch (error: any) {
    option.onError?.(error);
    ElMessage.error(error?.message || '账户期初导入失败');
  }
}

onMounted(() => {
  void loadStatus();
});
</script>

<template>
  <Page auto-content-height>
    <div class="p-4 space-y-4">
      <ElCard v-loading="loading">
        <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <div class="text-base font-medium">期初建账</div>
            <div class="text-sm text-gray-500 mt-1">
              先下载模板填入数据并导入，确认无误后锁定，避免业务开展后误改期初。
            </div>
          </div>
          <div class="flex gap-2">
            <ElButton type="danger" @click="toggleLock('all', true)">
              全部锁定
            </ElButton>
            <ElButton @click="toggleLock('all', false)">
              全部解锁
            </ElButton>
            <ElButton :icon="ReloadOutlined" @click="loadStatus">刷新状态</ElButton>
          </div>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
          <ElCard shadow="never" class="border">
            <div class="flex items-center justify-between mb-3">
              <span class="font-medium">库存期初</span>
              <ElTag :type="isLocked('inventory') ? 'danger' : 'success'" size="small">
                {{ isLocked('inventory') ? '已锁定' : '未锁定' }}
              </ElTag>
            </div>
            <div class="text-xs text-gray-500 mb-3">
              列：仓库编号、商品编号、数量、单位成本、批次号、生产日期、到期日期、备注
            </div>
            <div class="flex flex-wrap gap-2">
              <ElButton size="small" :icon="FileExcelOutlined" @click="downloadTemplate('inventory')">
                下载模板
              </ElButton>
              <ElUpload
                :show-file-list="false"
                :http-request="onImportInventory"
                accept=".xlsx,.xls"
                :disabled="isLocked('inventory')"
              >
                <ElButton
                  size="small"
                  type="primary"
                  :icon="UploadOutlined"
                  :disabled="isLocked('inventory')"
                >
                  导入 Excel
                </ElButton>
              </ElUpload>
              <ElButton
                size="small"
                type="danger"
                plain
                :disabled="isLocked('inventory')"
                @click="toggleLock('inventory', true)"
              >
                锁定
              </ElButton>
              <ElButton
                size="small"
                plain
                :disabled="!isLocked('inventory')"
                @click="toggleLock('inventory', false)"
              >
                解锁
              </ElButton>
            </div>
          </ElCard>

          <ElCard shadow="never" class="border">
            <div class="flex items-center justify-between mb-3">
              <span class="font-medium">往来期初</span>
              <ElTag :type="isLocked('partner') ? 'danger' : 'success'" size="small">
                {{ isLocked('partner') ? '已锁定' : '未锁定' }}
              </ElTag>
            </div>
            <div class="text-xs text-gray-500 mb-3">
              列：类型（客户/供应商）、编号、期初欠款、备注
            </div>
            <div class="flex flex-wrap gap-2">
              <ElButton size="small" :icon="FileExcelOutlined" @click="downloadTemplate('partner')">
                下载模板
              </ElButton>
              <ElUpload
                :show-file-list="false"
                :http-request="onImportPartner"
                accept=".xlsx,.xls"
                :disabled="isLocked('partner')"
              >
                <ElButton
                  size="small"
                  type="primary"
                  :icon="UploadOutlined"
                  :disabled="isLocked('partner')"
                >
                  导入 Excel
                </ElButton>
              </ElUpload>
              <ElButton
                size="small"
                type="danger"
                plain
                :disabled="isLocked('partner')"
                @click="toggleLock('partner', true)"
              >
                锁定
              </ElButton>
              <ElButton
                size="small"
                plain
                :disabled="!isLocked('partner')"
                @click="toggleLock('partner', false)"
              >
                解锁
              </ElButton>
            </div>
          </ElCard>

          <ElCard shadow="never" class="border">
            <div class="flex items-center justify-between mb-3">
              <span class="font-medium">账户期初</span>
              <ElTag :type="isLocked('account') ? 'danger' : 'success'" size="small">
                {{ isLocked('account') ? '已锁定' : '未锁定' }}
              </ElTag>
            </div>
            <div class="text-xs text-gray-500 mb-3">
              列：账户编号、期初余额、备注
            </div>
            <div class="flex flex-wrap gap-2">
              <ElButton size="small" :icon="FileExcelOutlined" @click="downloadTemplate('account')">
                下载模板
              </ElButton>
              <ElUpload
                :show-file-list="false"
                :http-request="onImportAccount"
                accept=".xlsx,.xls"
                :disabled="isLocked('account')"
              >
                <ElButton
                  size="small"
                  type="primary"
                  :icon="UploadOutlined"
                  :disabled="isLocked('account')"
                >
                  导入 Excel
                </ElButton>
              </ElUpload>
              <ElButton
                size="small"
                type="danger"
                plain
                :disabled="isLocked('account')"
                @click="toggleLock('account', true)"
              >
                锁定
              </ElButton>
              <ElButton
                size="small"
                plain
                :disabled="!isLocked('account')"
                @click="toggleLock('account', false)"
              >
                解锁
              </ElButton>
            </div>
          </ElCard>
        </div>
      </ElCard>

      <ElCard v-if="lastResult">
        <div class="font-medium mb-2">{{ lastResultTitle }}结果</div>
        <div class="text-sm mb-2">
          成功 {{ lastResult.success_count }} 行，失败 {{ lastResult.error_count }} 行
        </div>
        <div v-if="lastResult.errors?.length" class="text-sm text-red-500 space-y-1">
          <div v-for="err in lastResult.errors" :key="`${err.row}-${err.message}`">
            第 {{ err.row }} 行：{{ err.message }}
          </div>
        </div>
      </ElCard>
    </div>
  </Page>
</template>
