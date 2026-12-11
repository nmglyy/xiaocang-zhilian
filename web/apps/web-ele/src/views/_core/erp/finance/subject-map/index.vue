<script lang="ts" setup>
import type { AccountSubject } from '#/api/core/erp-ledger';
import type { SubjectMap } from '#/api/core/erp-finance-sync';

import { computed, onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Refresh } from '@vben/icons';

import {
  ElButton,
  ElInput,
  ElMessage,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
} from 'element-plus';

import {
  batchUpsertSubjectMapsApi,
  getSubjectMapsApi,
  testFinanceSyncConnectionApi,
} from '#/api/core/erp-finance-sync';
import { getAllLedgerSubjectsApi } from '#/api/core/erp-ledger';

defineOptions({ name: 'ErpFinanceSubjectMap' });

const TARGET_OPTIONS = [
  { label: '畅捷通 T+', value: 'tplus' },
  { label: '金蝶星空 K3Cloud', value: 'k3cloud' },
];

const loading = ref(false);
const saving = ref(false);
const testing = ref(false);
const target = ref('tplus');
const subjects = ref<AccountSubject[]>([]);
const remoteBySubject = reactive<Record<string, string>>({});
const mapIdBySubject = reactive<Record<string, string>>({});

const rows = computed(() =>
  subjects.value.map((s) => ({
    ...s,
    remote_code: remoteBySubject[s.id] || '',
    map_id: mapIdBySubject[s.id] || '',
  })),
);

function normalizeList<T>(data: any): T[] {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  if (Array.isArray(data?.results)) return data.results;
  return [];
}

async function loadData() {
  loading.value = true;
  try {
    const [subjectData, mapData] = await Promise.all([
      getAllLedgerSubjectsApi(),
      getSubjectMapsApi({ target: target.value, page: 1, size: 500 }),
    ]);
    subjects.value = normalizeList<AccountSubject>(subjectData).filter(
      (s) => s.is_enabled !== false,
    );
    Object.keys(remoteBySubject).forEach((k) => delete remoteBySubject[k]);
    Object.keys(mapIdBySubject).forEach((k) => delete mapIdBySubject[k]);
    for (const m of normalizeList<SubjectMap>(mapData)) {
      if (!m.local_subject_id) continue;
      remoteBySubject[m.local_subject_id] = m.remote_code || '';
      mapIdBySubject[m.local_subject_id] = m.id;
    }
  } catch (error) {
    console.error(error);
    ElMessage.error('加载科目映射失败');
  } finally {
    loading.value = false;
  }
}

async function saveAll() {
  saving.value = true;
  try {
    const items = subjects.value
      .map((s) => ({
        local_subject_id: s.id,
        target: target.value,
        remote_code: (remoteBySubject[s.id] || '').trim(),
      }))
      .filter((x) => x.remote_code);
    await batchUpsertSubjectMapsApi({ target: target.value, items });
    ElMessage.success(`已保存 ${items.length} 条映射`);
    await loadData();
  } catch (error) {
    console.error(error);
    ElMessage.error('保存失败');
  } finally {
    saving.value = false;
  }
}

async function testConnection() {
  testing.value = true;
  try {
    const res: any = await testFinanceSyncConnectionApi();
    const data = res?.data ?? res;
    if (data?.ok) {
      ElMessage.success(`连接成功（${data.target || target.value}）`);
    } else {
      ElMessage.warning(data?.error || '连接失败，请检查系统配置');
    }
  } catch (error) {
    console.error(error);
    ElMessage.error('测试连接失败');
  } finally {
    testing.value = false;
  }
}

onMounted(loadData);
</script>

<template>
  <Page description="将本地会计科目映射到畅捷通 T+ / 金蝶 K3Cloud 末级科目编码" title="财务科目映射">
    <div class="mb-4 flex flex-wrap items-center gap-3">
      <ElSelect
        v-model="target"
        class="w-52"
        @change="loadData"
      >
        <ElOption
          v-for="opt in TARGET_OPTIONS"
          :key="opt.value"
          :label="opt.label"
          :value="opt.value"
        />
      </ElSelect>
      <ElButton :icon="Refresh" @click="loadData">刷新</ElButton>
      <ElButton :loading="testing" @click="testConnection">测试连接</ElButton>
      <ElButton type="primary" :loading="saving" @click="saveAll">
        保存映射
      </ElButton>
    </div>

    <ElTable v-loading="loading" :data="rows" border stripe>
      <ElTableColumn prop="code" label="本地编码" width="120" />
      <ElTableColumn prop="name" label="本地名称" min-width="160" />
      <ElTableColumn prop="subject_type" label="类型" width="100" />
      <ElTableColumn label="对方科目编码" min-width="200">
        <template #default="{ row }">
          <ElInput
            v-model="remoteBySubject[row.id]"
            clearable
            placeholder="对方末级科目编码"
          />
        </template>
      </ElTableColumn>
    </ElTable>
  </Page>
</template>
