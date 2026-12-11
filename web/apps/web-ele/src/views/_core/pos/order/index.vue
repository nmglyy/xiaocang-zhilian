<script lang="ts" setup>
import type { PosOrder } from '#/api/pos';

import { computed, onMounted, ref } from 'vue';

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

import { getAllClientApi, getAllWarehouseApi } from '#/api/core/erp-base';
import { getUserOptionsApi } from '#/api/core/user';
import { getPosOrderDetailApi, getPosOrderListApi } from '#/api/pos';
import {
  formatDetailAmount,
  formatDetailDate,
  formatDetailNumber,
} from '#/utils/erp-detail';

defineOptions({ name: 'PosOrderList' });

const loading = ref(false);
const detailLoading = ref(false);
const orderList = ref<PosOrder[]>([]);
const total = ref(0);
const currentPage = ref(1);
const pageSize = ref(20);
const detailVisible = ref(false);
const detailData = ref<PosOrder>();

const number = ref('');
const clientId = ref('');
const cashierId = ref('');
const warehouseId = ref('');
const orderStatus = ref('');

const clientOptions = ref<Array<{ label: string; value: string }>>([]);
const cashierOptions = ref<Array<{ label: string; value: string }>>([]);
const warehouseOptions = ref<Array<{ label: string; value: string }>>([]);

const statusOptions = [
  { label: '&#33609;&#31295;', value: 'draft' },
  { label: '&#24453;&#20184;&#27454;', value: 'pending' },
  { label: '&#24050;&#20184;&#27454;', value: 'paid' },
  { label: '&#24050;&#23436;&#25104;', value: 'completed' },
  { label: '&#24050;&#21462;&#28040;', value: 'cancelled' },
];

const totalQuantity = computed(() =>
  (detailData.value?.items || []).reduce(
    (sum, item) => sum + Number(item.quantity || 0),
    0,
  ),
);

function getStatusType(status: string) {
  const map: Record<string, 'danger' | 'info' | 'success' | 'warning'> = {
    draft: 'info',
    pending: 'warning',
    paid: 'success',
    completed: 'success',
    cancelled: 'danger',
  };
  return map[status] || 'info';
}

async function loadOptions() {
  const [clients, users, warehouses] = await Promise.all([
    getAllClientApi(),
    getUserOptionsApi(),
    getAllWarehouseApi(),
  ]);
  clientOptions.value = (clients || []).map((item) => ({
    label: item.name,
    value: item.id,
  }));
  cashierOptions.value = (users || []).map((item) => ({
    label: item.name || item.username,
    value: item.id,
  }));
  warehouseOptions.value = (warehouses || []).map((item) => ({
    label: item.name,
    value: item.id,
  }));
}

async function fetchOrderList() {
  try {
    loading.value = true;
    const response = await getPosOrderListApi({
      page: currentPage.value,
      pageSize: pageSize.value,
      number: number.value || undefined,
      client_id: clientId.value || undefined,
      cashier_id: cashierId.value || undefined,
      warehouse_id: warehouseId.value || undefined,
      order_status: orderStatus.value || undefined,
    });
    orderList.value = response.items || [];
    total.value = response.total || 0;
  } finally {
    loading.value = false;
  }
}

function handleSearch() {
  currentPage.value = 1;
  fetchOrderList();
}

async function handleRefresh() {
  await loadOptions();
  await fetchOrderList();
}

async function handleDetail(row: PosOrder) {
  try {
    detailLoading.value = true;
    detailVisible.value = true;
    detailData.value = await getPosOrderDetailApi(row.id);
  } finally {
    detailLoading.value = false;
  }
}

function handlePageChange(page: number) {
  currentPage.value = page;
  fetchOrderList();
}

function handleSizeChange(size: number) {
  pageSize.value = size;
  currentPage.value = 1;
  fetchOrderList();
}

onMounted(async () => {
  await handleRefresh();
});
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none">
      <div class="mb-4 flex flex-wrap items-center gap-3">
        <ElInput v-model="number" clearable placeholder="&#38144;&#21806;&#21333;&#21495;" style="width: 220px" />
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
        <ElSelect v-model="warehouseId" clearable filterable placeholder="&#20179;&#24211;" style="width: 180px">
          <ElOption
            v-for="item in warehouseOptions"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </ElSelect>
        <ElSelect v-model="orderStatus" clearable placeholder="&#29366;&#24577;" style="width: 160px">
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

      <ElTable v-loading="loading" :data="orderList" stripe style="width: 100%">
        <ElTableColumn type="index" label="&#24207;&#21495;" width="60" />
        <ElTableColumn prop="number" label="&#38144;&#21806;&#21333;&#21495;" min-width="160" />
        <ElTableColumn prop="order_date" label="&#38144;&#21806;&#26102;&#38388;" min-width="170" />
        <ElTableColumn prop="client_name" label="&#23458;&#25143;" min-width="140" />
        <ElTableColumn prop="cashier_name" label="&#25910;&#38134;&#21592;" min-width="120" />
        <ElTableColumn prop="warehouse_name" label="&#20179;&#24211;" min-width="120" />
        <ElTableColumn prop="item_count" label="&#21830;&#21697;&#25968;" width="90" align="right" />
        <ElTableColumn label="&#35746;&#21333;&#37329;&#39069;" width="120" align="right">
          <template #default="{ row }">
            {{ formatDetailAmount(row.total_amount || 0) }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="&#25903;&#20184;&#37329;&#39069;" width="120" align="right">
          <template #default="{ row }">
            {{ formatDetailAmount(row.payment_amount || 0) }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="&#36864;&#27454;&#37329;&#39069;" width="120" align="right">
          <template #default="{ row }">
            {{ formatDetailAmount(row.refunded_amount || 0) }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="payment_methods" label="&#25903;&#20184;&#26041;&#24335;" min-width="160" show-overflow-tooltip />
        <ElTableColumn label="&#29366;&#24577;" width="100" align="center">
          <template #default="{ row }">
            <ElTag :type="getStatusType(row.order_status)">
              {{ row.order_status_display }}
            </ElTag>
          </template>
        </ElTableColumn>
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

    <ElDialog v-model="detailVisible" title="POS &#38144;&#21806;&#21333;&#35814;&#24773;" width="1100px">
      <div v-loading="detailLoading" class="space-y-4">
        <ElDescriptions v-if="detailData" :column="3" border>
          <ElDescriptionsItem label="&#38144;&#21806;&#21333;&#21495;">{{ detailData.number }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#29366;&#24577;">{{ detailData.order_status_display }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#38144;&#21806;&#26102;&#38388;">{{ formatDetailDate(detailData.order_date) }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#23458;&#25143;">{{ detailData.client_name || '-' }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#25910;&#38134;&#21592;">{{ detailData.cashier_name || '-' }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#20179;&#24211;">{{ detailData.warehouse_name || '-' }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#20248;&#24800;&#21048;">{{ detailData.coupon_name || '-' }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#25903;&#20184;&#26041;&#24335;">{{ detailData.payment_methods || '-' }}</ElDescriptionsItem>
          <ElDescriptionsItem label="&#22791;&#27880;">{{ detailData.remark || '-' }}</ElDescriptionsItem>
        </ElDescriptions>

        <div v-if="detailData" class="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <div class="rounded-xl border border-gray-200 p-4">
            &#35746;&#21333;&#37329;&#39069;&#65306;{{ formatDetailAmount(detailData.total_amount || 0) }}
          </div>
          <div class="rounded-xl border border-gray-200 p-4">
            &#25903;&#20184;&#37329;&#39069;&#65306;{{ formatDetailAmount(detailData.payment_amount || 0) }}
          </div>
          <div class="rounded-xl border border-gray-200 p-4">
            &#36864;&#27454;&#37329;&#39069;&#65306;{{ formatDetailAmount(detailData.refunded_amount || 0) }}
          </div>
          <div class="rounded-xl border border-gray-200 p-4">
            &#21830;&#21697;&#25968;&#37327;&#65306;{{ formatDetailNumber(totalQuantity) }}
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
          <ElTableColumn label="&#21333;&#20215;" width="120" align="right">
            <template #default="{ row }">{{ formatDetailAmount(row.unit_price || 0) }}</template>
          </ElTableColumn>
          <ElTableColumn label="&#37329;&#39069;" width="120" align="right">
            <template #default="{ row }">{{ formatDetailAmount(row.total_amount || 0) }}</template>
          </ElTableColumn>
          <ElTableColumn prop="remark" label="&#22791;&#27880;" min-width="160" />
        </ElTable>

        <ElTable v-if="detailData?.payments?.length" :data="detailData.payments || []" border stripe>
          <ElTableColumn type="index" label="&#25903;&#20184;&#24207;&#21495;" width="80" align="center" />
          <ElTableColumn prop="payment_method_display" label="&#25903;&#20184;&#26041;&#24335;" min-width="120" />
          <ElTableColumn label="&#25903;&#20184;&#37329;&#39069;" width="120" align="right">
            <template #default="{ row }">{{ formatDetailAmount(row.payment_amount || 0) }}</template>
          </ElTableColumn>
          <ElTableColumn prop="payment_status_display" label="&#25903;&#20184;&#29366;&#24577;" min-width="120" />
          <ElTableColumn prop="transaction_id" label="&#20132;&#26131;&#27969;&#27700;&#21495;" min-width="180" />
          <ElTableColumn prop="payment_time" label="&#25903;&#20184;&#26102;&#38388;" min-width="170" />
        </ElTable>
      </div>
    </ElDialog>
  </Page>
</template>
