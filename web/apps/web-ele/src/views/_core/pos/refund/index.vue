<script lang="ts" setup>
import type { PosRefund } from '#/api/pos';

import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { RefreshCw, Search } from '@vben/icons';

import {
  ElButton,
  ElCard,
  ElDescriptions,
  ElDescriptionsItem,
  ElDialog,
  ElInput,
  ElOption,
  ElPagination,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { getAllClientApi } from '#/api/core/erp-base';
import { getUserOptionsApi } from '#/api/core/user';
import { getPosRefundDetailApi, getPosRefundListApi } from '#/api/pos';
import {
  formatDetailAmount,
  formatDetailDate,
  formatDetailNumber,
} from '#/utils/erp-detail';

defineOptions({ name: 'PosRefundList' });

const loading = ref(false);
const detailLoading = ref(false);
const refundList = ref<PosRefund[]>([]);
const total = ref(0);
const currentPage = ref(1);
const pageSize = ref(20);
const detailVisible = ref(false);
const detailData = ref<PosRefund>();

const refundNumber = ref('');
const orderNumber = ref('');
const clientId = ref('');
const refundedById = ref('');
const refundStatus = ref('');

const clientOptions = ref<Array<{ label: string; value: string }>>([]);
const refundedByOptions = ref<Array<{ label: string; value: string }>>([]);

const statusOptions = [
  { label: '&#24453;&#22788;&#29702;', value: 'pending' },
  { label: '&#24050;&#25209;&#20934;', value: 'approved' },
  { label: '&#24050;&#25322;&#32477;', value: 'rejected' },
  { label: '&#24050;&#23436;&#25104;', value: 'completed' },
];

function getStatusType(status: string) {
  const map: Record<string, 'danger' | 'info' | 'success' | 'warning'> = {
    pending: 'warning',
    approved: 'success',
    rejected: 'danger',
    completed: 'success',
  };
  return map[status] || 'info';
}

async function loadOptions() {
  const [clients, users] = await Promise.all([getAllClientApi(), getUserOptionsApi()]);
  clientOptions.value = (clients || []).map((item) => ({
    label: item.name,
    value: item.id,
  }));
  refundedByOptions.value = (users || []).map((item) => ({
    label: item.name || item.username,
    value: item.id,
  }));
}

async function fetchRefundList() {
  try {
    loading.value = true;
    const response = await getPosRefundListApi({
      page: currentPage.value,
      pageSize: pageSize.value,
      refund_number: refundNumber.value || undefined,
      order_number: orderNumber.value || undefined,
      client_id: clientId.value || undefined,
      refunded_by_id: refundedById.value || undefined,
      refund_status: refundStatus.value || undefined,
    });
    refundList.value = response.items || [];
    total.value = response.total || 0;
  } finally {
    loading.value = false;
  }
}

function handleSearch() {
  currentPage.value = 1;
  fetchRefundList();
}

async function handleRefresh() {
  await loadOptions();
  await fetchRefundList();
}

async function handleDetail(row: PosRefund) {
  try {
    detailLoading.value = true;
    detailVisible.value = true;
    detailData.value = await getPosRefundDetailApi(row.id);
  } finally {
    detailLoading.value = false;
  }
}

function handlePageChange(page: number) {
  currentPage.value = page;
  fetchRefundList();
}

function handleSizeChange(size: number) {
  pageSize.value = size;
  currentPage.value = 1;
  fetchRefundList();
}

onMounted(async () => {
  await handleRefresh();
});
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none">
      <div class="mb-4 flex flex-wrap items-center gap-3">
        <ElInput v-model="refundNumber" clearable placeholder="&#36864;&#36135;&#21333;&#21495;" style="width: 220px" />
        <ElInput v-model="orderNumber" clearable placeholder="&#21407;&#38144;&#21806;&#21333;&#21495;" style="width: 220px" />
        <ElSelect v-model="clientId" clearable filterable placeholder="&#23458;&#25143;" style="width: 180px">
          <ElOption
            v-for="item in clientOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </ElSelect>
        <ElSelect v-model="refundedById" clearable filterable placeholder="&#36864;&#36135;&#25805;&#20316;&#21592;" style="width: 180px">
          <ElOption
            v-for="item in refundedByOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </ElSelect>
        <ElSelect v-model="refundStatus" clearable placeholder="&#29366;&#24577;" style="width: 160px">
          <ElOption
            v-for="item in statusOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </ElSelect>
        <ElButton type="primary" :icon="Search" @click="handleSearch">&#26597;&#35810;</ElButton>
        <ElButton :icon="RefreshCw" @click="handleRefresh">&#21047;&#26032;</ElButton>
      </div>

      <ElTable v-loading="loading" :data="refundList" stripe style="width: 100%">
        <ElTableColumn type="index" label="&#24207;&#21495;" width="60" />
        <ElTableColumn prop="refund_number" label="&#36864;&#36135;&#21333;&#21495;" min-width="160" />
        <ElTableColumn prop="order_number" label="&#21407;&#38144;&#21806;&#21333;&#21495;" min-width="160" />
        <ElTableColumn prop="client_name" label="&#23458;&#25143;" min-width="140" />
        <ElTableColumn prop="refunded_by_name" label="&#36864;&#36135;&#25805;&#20316;&#21592;" min-width="120" />
        <ElTableColumn prop="refund_time" label="&#36864;&#36135;&#26102;&#38388;" min-width="170" />
        <ElTableColumn label="&#36864;&#36135;&#37329;&#39069;" width="120" align="right">
          <template #default="{ row }">{{ formatDetailAmount(row.refund_amount || 0) }}</template>
        </ElTableColumn>
        <ElTableColumn label="&#29366;&#24577;" width="100" align="center">
          <template #default="{ row }">
            <ElTag :type="getStatusType(row.refund_status)">
              {{ row.refund_status_display }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="refund_reason" label="&#36864;&#36135;&#21407;&#22240;" min-width="180" show-overflow-tooltip />
        <ElTableColumn prop="remark" label="&#22791;&#27880;" min-width="180" show-overflow-tooltip />
        <ElTableColumn label="&#25805;&#20316;" width="100" fixed="right" align="center">
          <template #default="{ row }">
            <ElButton type="primary" text @click="handleDetail(row)">&#35814;&#24773;</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>

      <div class="mt-4 flex justify-end">
        <ElPagination
          background
          layout="total, sizes, prev, pager, next, jumper"
          :current-page="currentPage"
          :page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="total"
          @current-change="handlePageChange"
          @size-change="handleSizeChange"
        />
      </div>
    </ElCard>

    <ElDialog v-model="detailVisible" title="POS &#36864;&#36135;&#21333;&#35814;&#24773;" width="1000px">
      <div v-loading="detailLoading" class="space-y-4">
        <ElDescriptions v-if="detailData" :column="3" border>
          <ElDescriptionsItem label="&#36864;&#36135;&#21333;&#21495;">{{ detailData.refund_number }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#21407;&#38144;&#21806;&#21333;&#21495;">{{ detailData.order_number }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#29366;&#24577;">{{ detailData.refund_status_display }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#23458;&#25143;">{{ detailData.client_name || '-' }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#25910;&#38134;&#21592;">{{ detailData.cashier_name || '-' }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#36864;&#36135;&#25805;&#20316;&#21592;">{{ detailData.refunded_by_name || '-' }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#36864;&#36135;&#26102;&#38388;">{{ formatDetailDate(detailData.refund_time) }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#36864;&#36135;&#21407;&#22240;">{{ detailData.refund_reason || '-' }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#22791;&#27880;">{{ detailData.remark || '-' }}</ElDescriptionsItem>
        </ElDescriptions>

        <div v-if="detailData" class="grid grid-cols-1 gap-4 md:grid-cols-3">
          <div class="rounded-xl border border-gray-200 p-4">
            &#36864;&#36135;&#37329;&#39069;&#65306;{{ formatDetailAmount(detailData.refund_amount || 0) }}
          </div>
          <div class="rounded-xl border border-gray-200 p-4">
            &#21407;&#21333;&#37329;&#39069;&#65306;{{ formatDetailAmount(detailData.order_total_amount || 0) }}
          </div>
          <div class="rounded-xl border border-gray-200 p-4">
            &#21830;&#21697;&#25968;&#37327;&#65306;{{ formatDetailNumber((detailData.items || []).length) }}
          </div>
        </div>

        <ElTable v-if="detailData" :data="detailData.items || []" border stripe>
          <ElTableColumn type="index" label="&#24207;&#21495;" width="56" align="center" />
          <ElTableColumn prop="goods_number" label="&#21830;&#21697;&#32534;&#21495;" min-width="120" />
          <ElTableColumn prop="goods_name" label="&#21830;&#21697;&#21517;&#31216;" min-width="180" />
          <ElTableColumn prop="goods_spec" label="&#35268;&#26684;" min-width="140" />
          <ElTableColumn prop="unit_name" label="&#21333;&#20301;" width="80" align="center" />
          <ElTableColumn label="&#25968;&#37327;" width="100" align="right">
            <template #default="{ row }">{{ formatDetailNumber(row.quantity || 0) }}</template>
          </ElTableColumn>
          <ElTableColumn label="&#36864;&#36135;&#21333;&#20215;" width="120" align="right">
            <template #default="{ row }">{{ formatDetailAmount(row.unit_price || 0) }}</template>
          </ElTableColumn>
          <ElTableColumn label="&#36864;&#36135;&#37329;&#39069;" width="120" align="right">
            <template #default="{ row }">{{ formatDetailAmount(row.total_amount || 0) }}</template>
          </ElTableColumn>
          <ElTableColumn prop="reason" label="&#36864;&#36135;&#21407;&#22240;" min-width="160" />
        </ElTable>
      </div>
    </ElDialog>
  </Page>
</template>
