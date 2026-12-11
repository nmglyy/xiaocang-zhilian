<script lang="ts" setup>
import type { Goods } from '#/api/core/goods';

import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElAlert,
  ElButton,
  ElCheckbox,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { requestClient } from '#/api/request';
import { getAllGoodsApi } from '#/api/core/goods';

defineOptions({ name: 'PlmProductDocs' });

interface DocValid {
  id: string;
  version: string;
  title: string;
  status: string;
  file_id: null | string;
  file_name: null | string;
  released_at: null | string;
  bom_id: null | string;
}

interface DocGroup {
  doc_no: string;
  doc_type: string;
  title: string;
  valid: null | DocValid;
  version_count: number;
}

const goodsList = ref<Goods[]>([]);
const productId = ref('');
const docType = ref('');
const validOnly = ref(true);
const rows = ref<DocGroup[]>([]);
const loading = ref(false);

const DOC_TYPES = [
  { value: '', label: '全部类型' },
  { value: 'drawing', label: '图纸' },
  { value: 'spec', label: '技术规格' },
  { value: 'work_instruction', label: '作业指导书' },
  { value: 'inspection_standard', label: '检验标准' },
  { value: 'other', label: '其他' },
];

const typeLabel = (t?: string) =>
  DOC_TYPES.find((d) => d.value === t)?.label || t || '—';
const typeTag = (t?: string) =>
  t === 'drawing'
    ? 'primary'
    : t === 'spec'
      ? 'success'
      : t === 'work_instruction'
        ? 'warning'
        : t === 'inspection_standard'
          ? 'danger'
          : 'info';

async function fetchRows() {
  if (!productId.value) return;
  loading.value = true;
  try {
    const res = await requestClient.get<{ items: DocGroup[]; total: number }>(
      `/api/core/plm/product/${productId.value}/documents`,
      {
        params: {
          doc_type: docType.value || undefined,
          valid_only: validOnly.value,
        },
      },
    );
    rows.value = res.items || [];
  } finally {
    loading.value = false;
  }
}

onMounted(async () => {
  try {
    goodsList.value = (await getAllGoodsApi()) || [];
  } catch {
    goodsList.value = [];
  }
  if (goodsList.value.length > 0) {
    productId.value = goodsList.value[0]!.id;
    await fetchRows();
  }
});
</script>

<template>
  <Page
    title="产品文档库"
    description="按产品聚合受控文档（图纸 / 技术规格 / 作业指导书 / 检验标准），每个文档号展示当前有效版本；发新版后旧版本自动作废。"
  >
    <div class="mb-3 flex flex-wrap items-center gap-2">
      <ElSelect
        v-model="productId"
        filterable
        placeholder="选择产品"
        class="w-72"
        @change="fetchRows"
      >
        <ElOption
          v-for="g in goodsList"
          :key="g.id"
          :label="`${g.number} ${g.name}`"
          :value="g.id"
        />
      </ElSelect>
      <ElSelect v-model="docType" class="w-40" @change="fetchRows">
        <ElOption
          v-for="t in DOC_TYPES"
          :key="t.value"
          :label="t.label"
          :value="t.value"
        />
      </ElSelect>
      <ElCheckbox v-model="validOnly" @change="fetchRows">仅看有有效版本的文档</ElCheckbox>
      <ElButton @click="fetchRows">刷新</ElButton>
    </div>

    <ElAlert v-if="!productId" class="mb-3" type="info" :closable="false" title="请先选择产品" />
    <ElTable v-loading="loading" :data="rows" border>
      <ElTableColumn prop="doc_no" label="文档号" width="160" />
      <ElTableColumn label="类型" width="120">
        <template #default="{ row }">
          <ElTag :type="typeTag(row.doc_type)" size="small">
            {{ typeLabel(row.doc_type) }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn prop="title" label="标题" min-width="180" />
      <ElTableColumn label="当前有效版本" width="140">
        <template #default="{ row }">
          <template v-if="row.valid">
            <ElTag type="success" size="small">v{{ row.valid.version }}</ElTag>
          </template>
          <ElTag v-else type="info" size="small">未发放</ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn label="文件" min-width="160">
        <template #default="{ row }">
          <span v-if="row.valid?.file_name">{{ row.valid.file_name }}</span>
          <span v-else class="text-gray-400">未挂文件</span>
        </template>
      </ElTableColumn>
      <ElTableColumn label="发放时间" width="160">
        <template #default="{ row }">
          {{ row.valid?.released_at || '—' }}
        </template>
      </ElTableColumn>
      <ElTableColumn prop="version_count" label="版本数" width="90" align="center" />
    </ElTable>
  </Page>
</template>
