<script lang="ts" setup>
import type { PosPayment } from '#/api/pos';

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
import { getPosPaymentDetailApi, getPosPaymentListApi } from '#/api/pos';
import { formatDetailAmount, formatDetailDate } from '#/utils/erp-detail';

defineOptions({ name: 'PosPaymentList' });

const loading = ref(false);
const detailLoading = ref(false);
const paymentList = ref<PosPayment[]>([]);
const total = ref(0);
const currentPage = ref(1);
const pageSize = ref(20);
const detailVisible = ref(false);
const detailData = ref<PosPayment>();

const orderNumber = ref('');
const clientId = ref('');
const cashierId = ref('');
const paymentMethod = ref('');
const paymentStatus = ref('');
const transactionId = ref('');

const clientOptions = ref<Array<{ label: string; value: string }>>([]);
const cashierOptions = ref<Array<{ label: string; value: string }>>([]);

const methodOptions = [
  { label: '&#29616;&#37329;', value: 'cash' },
  { label: '&#25903;&#20184;&#23453;', value: 'alipay' },
  { label: '&#24494;&#20449;', value: 'wechat' },
  { label: '&#38134;&#34892;&#21345;', value: 'card' },
  { label: '&#20449;&#29992;&#39069;&#24230;', value: 'credit' },
  { label: '&#20250;&#21592;&#20313;&#39069;', value: 'member_balance' },
  { label: '&#20854;&#20182;', value: 'other' },
];

const statusOptions = [
  { label: '&#24453;&#25903;&#20184;', value: 'pending' },
  { label: '&#24050;&#25903;&#20184;', value: 'completed' },
  { label: '&#25903;&#20184;&#22833;&#36133;', value: 'failed' },
  { label: '&#24050;&#21462;&#28040;', value: 'cancelled' },
  { label: '&#24050;&#36864;&#27454;', value: 'refunded' },
];

function getStatusType(status: string) {
  const map: Record<string, 'danger' | 'info' | 'success' | 'warning'> = {
    pending: 'warning',
    completed: 'success',
    failed: 'danger',
    cancelled: 'info',
    refunded: 'danger',
  };
  return map[status] || 'info';
}

async function loadOptions() {
  const [clients, users] = await Promise.all([getAllClientApi(), getUserOptionsApi()]);
  clientOptions.value = (clients || []).map((item) => ({
    label: item.name,
    value: item.id,
  }));
  cashierOptions.value = (users || []).map((item) => ({
    label: item.name || item.username,
    value: item.id,
  }));
}

async function fetchPaymentList() {
  try {
    loading.value = true;
    const response = await getPosPaymentListApi({
      page: currentPage.value,
      pageSize: pageSize.value,
      order_number: orderNumber.value || undefined,
      client_id: clientId.value || undefined,
      cashier_id: cashierId.value || undefined,
      payment_method: paymentMethod.value || undefined,
      payment_status: paymentStatus.value || undefined,
      transaction_id: transactionId.value || undefined,
    });
    paymentList.value = response.items || [];
    total.value = response.total || 0;
  } finally {
    loading.value = false;
  }
}

function handleSearch() {
  currentPage.value = 1;
  fetchPaymentList();
}

async function handleRefresh() {
  await loadOptions();
  await fetchPaymentList();
}

async function handleDetail(row: PosPayment) {
  try {
    detailLoading.value = true;
    detailVisible.value = true;
    detailData.value = await getPosPaymentDetailApi(row.id);
  } finally {
    detailLoading.value = false;
  }
}

function handlePageChange(page: number) {
  currentPage.value = page;
  fetchPaymentList();
}

function handleSizeChange(size: number) {
  pageSize.value = size;
  currentPage.value = 1;
  fetchPaymentList();
}

onMounted(async () => {
  await handleRefresh();
});
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none">
      <div class="mb-4 flex flex-wrap items-center gap-3">
        <ElInput v-model="orderNumber" clearable placeholder="&#38144;&#21806;&#21333;&#21495;" style="width: 200px" />
        <ElInput v-model="transactionId" clearable placeholder="&#20132;&#26131;&#27969;&#27700;&#21495;" style="width: 220px" />
        <ElSelect v-model="clientId" clearable filterable placeholder="&#23458;&#25143;" style="width: 180px">
          <ElOption
            v-for="item in clientOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </ElSelect>
        <ElSelect v-model="cashierId" clearable filterable placeholder="&#25910;&#38134;&#21592;" style="width: 180px">
          <ElOption
            v-for="item in cashierOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </ElSelect>
        <ElSelect v-model="paymentMethod" clearable placeholder="&#25903;&#20184;&#26041;&#24335;" style="width: 160px">
          <ElOption
            v-for="item in methodOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </ElSelect>
        <ElSelect v-model="paymentStatus" clearable placeholder="&#25903;&#20184;&#29366;&#24577;" style="width: 160px">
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

      <ElTable v-loading="loading" :data="paymentList" stripe style="width: 100%">
        <ElTableColumn type="index" label="&#24207;&#21495;" width="60" />
        <ElTableColumn prop="order_number" label="&#38144;&#21806;&#21333;&#21495;" min-width="160" />
        <ElTableColumn prop="client_name" label="&#23458;&#25143;" min-width="140" />
        <ElTableColumn prop="cashier_name" label="&#25910;&#38134;&#21592;" min-width="120" />
        <ElTableColumn prop="payment_method_display" label="&#25903;&#20184;&#26041;&#24335;" min-width="120" />
        <ElTableColumn label="&#25903;&#20184;&#37329;&#39069;" width="120" align="right">
          <template #default="{ row }">{{ formatDetailAmount(row.payment_amount || 0) }}</template>
        </ElTableColumn>
        <ElTableColumn label="&#35746;&#21333;&#37329;&#39069;" width="120" align="right">
          <template #default="{ row }">{{ formatDetailAmount(row.order_total_amount || 0) }}</template>
        </ElTableColumn>
        <ElTableColumn label="&#25903;&#20184;&#29366;&#24577;" width="100" align="center">
          <template #default="{ row }">
            <ElTag :type="getStatusType(row.payment_status)">
              {{ row.payment_status_display }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="transaction_id" label="&#20132;&#26131;&#27969;&#27700;&#21495;" min-width="180" show-overflow-tooltip />
        <ElTableColumn prop="payment_time" label="&#25903;&#20184;&#26102;&#38388;" min-width="170" />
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

    <ElDialog v-model="detailVisible" title="POS &#20184;&#27454;&#35760;&#24405;&#35814;&#24773;" width="900px">
      <div v-loading="detailLoading">
        <ElDescriptions v-if="detailData" :column="2" border>
          <ElDescriptionsItem label="&#38144;&#21806;&#21333;&#21495;">{{ detailData.order_number }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#23458;&#25143;">{{ detailData.client_name || '-' }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#25910;&#38134;&#21592;">{{ detailData.cashier_name || '-' }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#25903;&#20184;&#26041;&#24335;">{{ detailData.payment_method_display }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#25903;&#20184;&#29366;&#24577;">{{ detailData.payment_status_display }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#25903;&#20184;&#26102;&#38388;">{{ formatDetailDate(detailData.payment_time) }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#25903;&#20184;&#37329;&#39069;">{{ formatDetailAmount(detailData.payment_amount || 0) }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#35746;&#21333;&#37329;&#39069;">{{ formatDetailAmount(detailData.order_total_amount || 0) }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#20132;&#26131;&#27969;&#27700;&#21495;">{{ detailData.transaction_id || '-' }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#22791;&#27880;">{{ detailData.remark || '-' }}</ElDescriptionsItem>
        </ElDescriptions>
      </div>
    </ElDialog>
  </Page>
</template>
