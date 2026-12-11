<script lang="ts" setup>
import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus, Refresh } from '@vben/icons';

import {
  ElButton,
  ElDatePicker,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElOption,
  ElSelect,
  ElTable,
  ElTableColumn,
  ElTabPane,
  ElTabs,
} from 'element-plus';

import {
  createFixedAssetApi,
  createFixedAssetChangeApi,
  depreciateFixedAssetsApi,
  getDepreciationDetailApi,
  getFixedAssetChangesApi,
  getFixedAssetsApi,
} from '#/api/core/erp-ledger';

defineOptions({ name: 'ErpFixedAssets' });

const loading = ref(false);
const active = ref('assets');
const rows = ref<any[]>([]);
const changeRows = ref<any[]>([]);
const deprDetail = ref<Record<string, any> | null>(null);
const deprYear = ref(new Date().getFullYear());
const deprMonth = ref(new Date().getMonth() + 1);
const createVisible = ref(false);
const changeVisible = ref(false);
const form = reactive({
  code: '',
  name: '',
  category: '',
  entry_date: new Date(),
  original_value: 0,
  residual_rate: 5,
  useful_months: 60,
  dept_name: '',
});
const changeForm = reactive({
  asset_id: '',
  change_type: 'dispose',
  change_date: new Date(),
  amount: 0,
  dept_name: '',
  remark: '',
});

function formatDate(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function normalizeList(data: any): any[] {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  return [];
}

async function loadData() {
  loading.value = true;
  try {
    rows.value = normalizeList(await getFixedAssetsApi({ page: 1, size: 100 }));
  } catch (error) {
    console.error(error);
  } finally {
    loading.value = false;
  }
}

async function loadChanges() {
  loading.value = true;
  try {
    changeRows.value = normalizeList(await getFixedAssetChangesApi());
  } catch (error) {
    console.error(error);
  } finally {
    loading.value = false;
  }
}

async function loadDepreciationDetail() {
  loading.value = true;
  try {
    deprDetail.value = await getDepreciationDetailApi(deprYear.value, deprMonth.value);
  } catch (error) {
    console.error(error);
  } finally {
    loading.value = false;
  }
}

async function submitCreate() {
  if (!form.code || !form.name) {
    ElMessage.warning('请填写编码和名称');
    return;
  }
  try {
    await createFixedAssetApi({
      ...form,
      entry_date: formatDate(form.entry_date as Date),
    });
    ElMessage.success('已新增固定资产');
    createVisible.value = false;
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

async function submitChange() {
  if (!changeForm.asset_id) {
    ElMessage.warning('请选择资产');
    return;
  }
  try {
    await createFixedAssetChangeApi({
      ...changeForm,
      change_date: formatDate(changeForm.change_date as Date),
    });
    ElMessage.success('变动已登记');
    changeVisible.value = false;
    await Promise.all([loadData(), loadChanges()]);
  } catch (error) {
    console.error(error);
  }
}

async function runDepreciate() {
  try {
    await depreciateFixedAssetsApi();
    ElMessage.success('折旧已计提');
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

async function onTabChange(name: string | number) {
  if (name === 'changes') await loadChanges();
  if (name === 'assets') await loadData();
  if (name === 'depr') await loadDepreciationDetail();
}

onMounted(loadData);
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <div class="flex gap-2">
        <ElButton type="primary" @click="active === 'assets' ? loadData() : loadChanges()">
          <Refresh class="mr-1 size-4" />
          刷新
        </ElButton>
        <ElButton type="success" @click="createVisible = true">
          <Plus class="mr-1 size-4" />
          新增
        </ElButton>
        <ElButton @click="changeVisible = true">登记变动</ElButton>
        <ElButton type="warning" @click="runDepreciate">计提本月折旧</ElButton>
      </div>

      <ElTabs v-model="active" @tab-change="onTabChange">
        <ElTabPane label="资产卡片" name="assets">
          <ElTable v-loading="loading" :data="rows" border stripe>
            <ElTableColumn prop="code" label="编码" width="120" />
            <ElTableColumn prop="name" label="名称" min-width="140" />
            <ElTableColumn prop="category" label="类别" width="100" />
            <ElTableColumn prop="entry_date" label="入账日" width="120" />
            <ElTableColumn label="原值" width="120" align="right">
              <template #default="{ row }">{{ Number(row.original_value || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="累计折旧" width="120" align="right">
              <template #default="{ row }">{{ Number(row.accumulated_depr || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="useful_months" label="使用月数" width="100" />
            <ElTableColumn prop="status" label="状态" width="90" />
          </ElTable>
        </ElTabPane>
        <ElTabPane label="变动记录" name="changes">
          <ElTable v-loading="loading" :data="changeRows" border stripe>
            <ElTableColumn prop="asset_code" label="编码" width="120" />
            <ElTableColumn prop="asset_name" label="名称" min-width="140" />
            <ElTableColumn prop="change_type" label="类型" width="100" />
            <ElTableColumn prop="change_date" label="日期" width="120" />
            <ElTableColumn label="金额" width="120" align="right">
              <template #default="{ row }">{{ Number(row.amount || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="dept_name" label="部门" width="120" />
            <ElTableColumn prop="voucher_id" label="凭证" width="220" show-overflow-tooltip />
          </ElTable>
        </ElTabPane>
        <ElTabPane label="折旧明细" name="depr">
          <div class="mb-2 flex flex-wrap items-center gap-2">
            <span class="text-sm">年</span>
            <ElInputNumber v-model="deprYear" :min="2000" :max="2100" controls-position="right" />
            <span class="text-sm">月</span>
            <ElInputNumber v-model="deprMonth" :min="1" :max="12" controls-position="right" />
            <ElButton type="primary" @click="loadDepreciationDetail">查询</ElButton>
            <span class="text-sm text-gray-500">
              本期折旧合计 {{ Number(deprDetail?.monthly_total || 0).toFixed(2) }}
              · 在用资产 {{ deprDetail?.asset_count || 0 }} 项
            </span>
          </div>
          <ElTable
            v-loading="loading"
            :data="deprDetail?.assets || []"
            border
            stripe
            class="mb-3"
          >
            <ElTableColumn prop="code" label="编码" width="120" />
            <ElTableColumn prop="name" label="名称" min-width="140" />
            <ElTableColumn prop="dept_name" label="部门" width="120" />
            <ElTableColumn label="原值" width="110" align="right">
              <template #default="{ row }">{{ Number(row.original_value || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="累计折旧" width="110" align="right">
              <template #default="{ row }">{{ Number(row.accum_depr || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="本月折旧" width="110" align="right">
              <template #default="{ row }">{{ Number(row.monthly_depr || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn prop="depr_expense_code" label="费用科目" width="110" />
          </ElTable>
          <div class="mb-1 text-sm font-medium">折旧凭证分录</div>
          <ElTable :data="deprDetail?.voucher_entries || []" border stripe size="small">
            <ElTableColumn prop="voucher_number" label="凭证号" width="140" />
            <ElTableColumn prop="voucher_date" label="日期" width="110" />
            <ElTableColumn label="科目" min-width="160">
              <template #default="{ row }">{{ row.subject_code }} {{ row.subject_name }}</template>
            </ElTableColumn>
            <ElTableColumn prop="summary" label="摘要" min-width="140" />
            <ElTableColumn label="借方" width="110" align="right">
              <template #default="{ row }">{{ Number(row.debit_amount || 0).toFixed(2) }}</template>
            </ElTableColumn>
            <ElTableColumn label="贷方" width="110" align="right">
              <template #default="{ row }">{{ Number(row.credit_amount || 0).toFixed(2) }}</template>
            </ElTableColumn>
          </ElTable>
        </ElTabPane>
      </ElTabs>
    </div>

    <ElDialog v-model="createVisible" title="新增固定资产" width="480px">
      <ElForm label-width="90px">
        <ElFormItem label="编码"><ElInput v-model="form.code" /></ElFormItem>
        <ElFormItem label="名称"><ElInput v-model="form.name" /></ElFormItem>
        <ElFormItem label="类别"><ElInput v-model="form.category" /></ElFormItem>
        <ElFormItem label="入账日">
          <ElDatePicker v-model="form.entry_date" type="date" style="width: 100%" />
        </ElFormItem>
        <ElFormItem label="原值">
          <ElInputNumber v-model="form.original_value" :min="0" :precision="2" style="width: 100%" />
        </ElFormItem>
        <ElFormItem label="残值率%">
          <ElInputNumber v-model="form.residual_rate" :min="0" :max="100" style="width: 100%" />
        </ElFormItem>
        <ElFormItem label="使用月数">
          <ElInputNumber v-model="form.useful_months" :min="1" style="width: 100%" />
        </ElFormItem>
        <ElFormItem label="使用部门"><ElInput v-model="form.dept_name" /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitCreate">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="changeVisible" title="固定资产变动" width="480px">
      <ElForm label-width="90px">
        <ElFormItem label="资产">
          <ElSelect v-model="changeForm.asset_id" filterable style="width: 100%">
            <ElOption
              v-for="a in rows"
              :key="a.id"
              :label="`${a.code} ${a.name}`"
              :value="a.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="变动类型">
          <ElSelect v-model="changeForm.change_type" style="width: 100%">
            <ElOption label="购入" value="purchase" />
            <ElOption label="清理" value="dispose" />
            <ElOption label="调拨" value="transfer" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="日期">
          <ElDatePicker v-model="changeForm.change_date" type="date" style="width: 100%" />
        </ElFormItem>
        <ElFormItem label="金额">
          <ElInputNumber v-model="changeForm.amount" :min="0" :precision="2" style="width: 100%" />
        </ElFormItem>
        <ElFormItem label="部门"><ElInput v-model="changeForm.dept_name" /></ElFormItem>
        <ElFormItem label="备注"><ElInput v-model="changeForm.remark" /></ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="changeVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitChange">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
