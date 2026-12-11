<script lang="ts" setup>
import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Refresh } from '@vben/icons';

import {
  ElButton,
  ElMessage,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTabPane,
  ElTabs,
} from 'element-plus';

import {
  getBomCostRollupApi,
  getCostAnalysisReportApi,
  getCostVarianceReportApi,
  getEfficiencyYieldReportApi,
} from '#/api/core/erp-mfg-ext';
import { getAllGoodsApi } from '#/api/core/goods';

defineOptions({ name: 'ErpMfgAnalysis' });

const loading = ref(false);
const activeTab = ref('efficiency');
const efficiencyRows = ref<any[]>([]);
const costRows = ref<any[]>([]);
const varianceRows = ref<any[]>([]);
const rollup = ref<any>(null);
const productId = ref('');
const productOptions = ref<{ label: string; value: string }[]>([]);

async function load() {
  loading.value = true;
  try {
    const [eff, cost, variance] = await Promise.all([
      getEfficiencyYieldReportApi(),
      getCostAnalysisReportApi({ limit: 50 }),
      getCostVarianceReportApi({ limit: 50 }),
    ]);
    efficiencyRows.value = (eff as any) || [];
    costRows.value = (cost as any) || [];
    varianceRows.value = (variance as any) || [];
  } catch (error) {
    console.error(error);
    ElMessage.error('加载失败');
  } finally {
    loading.value = false;
  }
}

async function loadRollup() {
  if (!productId.value) {
    ElMessage.warning('请选择产品');
    return;
  }
  try {
    rollup.value = await getBomCostRollupApi({
      product_id: productId.value,
      quantity: 1,
    });
  } catch (error) {
    console.error(error);
  }
}

onMounted(async () => {
  const goods = await getAllGoodsApi({ can_produce: true }).catch(() => []);
  productOptions.value = (goods || []).map((g: any) => ({
    label: `${g.number} ${g.name}`,
    value: g.id,
  }));
  await load();
});
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <div class="flex flex-wrap items-center gap-2">
        <ElButton :icon="Refresh" @click="load">刷新</ElButton>
      </div>
      <ElTabs v-model="activeTab">
        <ElTabPane label="效率良率" name="efficiency">
          <ElTable v-loading="loading" :data="efficiencyRows" border stripe>
            <ElTableColumn
              prop="work_center_name"
              label="工作中心"
              min-width="140"
            />
            <ElTableColumn prop="std_hours" label="标准工时" width="110" />
            <ElTableColumn prop="actual_hours" label="实际工时" width="110" />
            <ElTableColumn prop="efficiency" label="效率" width="100" />
            <ElTableColumn prop="good_qty" label="合格" width="100" />
            <ElTableColumn prop="scrap_qty" label="不良" width="100" />
            <ElTableColumn prop="yield_rate" label="良率" width="100" />
          </ElTable>
        </ElTabPane>
        <ElTabPane label="成本分析" name="cost">
          <ElTable v-loading="loading" :data="costRows" border stripe>
            <ElTableColumn prop="work_order_number" label="工单" width="140" />
            <ElTableColumn prop="product_number" label="品号" width="120" />
            <ElTableColumn prop="product_name" label="品名" min-width="140" />
            <ElTableColumn prop="material_cost" label="料费" width="100" />
            <ElTableColumn prop="labor_cost" label="人工" width="100" />
            <ElTableColumn prop="overhead_cost" label="制费" width="100" />
            <ElTableColumn prop="total_cost" label="合计" width="110" />
            <ElTableColumn prop="unit_cost" label="单位成本" width="110" />
            <ElTableColumn prop="material_pct" label="料%" width="80" />
            <ElTableColumn prop="labor_pct" label="工%" width="80" />
            <ElTableColumn prop="overhead_pct" label="费%" width="80" />
          </ElTable>
        </ElTabPane>
        <ElTabPane label="标准差异" name="variance">
          <ElTable v-loading="loading" :data="varianceRows" border stripe>
            <ElTableColumn prop="work_order_number" label="工单" width="130" />
            <ElTableColumn prop="product_number" label="品号" width="110" />
            <ElTableColumn prop="std_unit_cost" label="标准单位" width="100" />
            <ElTableColumn
              prop="actual_unit_cost"
              label="实际单位"
              width="100"
            />
            <ElTableColumn prop="price_variance" label="价差" width="100" />
            <ElTableColumn prop="qty_variance" label="量差" width="100" />
            <ElTableColumn
              prop="efficiency_variance"
              label="效率差"
              width="100"
            />
            <ElTableColumn prop="total_variance" label="总差异" width="100" />
            <ElTableColumn prop="std_hours" label="标准工时" width="90" />
            <ElTableColumn prop="actual_hours" label="实际工时" width="90" />
          </ElTable>
        </ElTabPane>
        <ElTabPane label="BOM 料费卷算" name="rollup">
          <div class="flex flex-wrap items-center gap-2">
            <ElSelect
              v-model="productId"
              filterable
              clearable
              placeholder="选择产品"
              class="!w-80"
            >
              <ElOption
                v-for="g in productOptions"
                :key="g.value"
                :label="g.label"
                :value="g.value"
              />
            </ElSelect>
            <ElButton type="primary" @click="loadRollup">卷算</ElButton>
          </div>
          <div v-if="rollup" class="mb-2 text-sm">
            BOM {{ rollup.bom_number }} · 合计料费
            {{ rollup.total_material_cost }}
          </div>
          <ElTable :data="rollup?.lines || []" border stripe>
            <ElTableColumn prop="level" label="阶" width="60" />
            <ElTableColumn prop="material_number" label="料号" width="120" />
            <ElTableColumn prop="material_name" label="料名" min-width="140" />
            <ElTableColumn prop="quantity" label="用量" width="100" />
            <ElTableColumn prop="unit_cost" label="单价" width="100" />
            <ElTableColumn prop="amount" label="金额" width="110" />
            <ElTableColumn prop="price_source" label="来源" width="120" />
          </ElTable>
        </ElTabPane>
      </ElTabs>
    </div>
  </Page>
</template>
