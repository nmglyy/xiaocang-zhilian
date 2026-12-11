<script lang="ts" setup>
import type { Routing, RoutingOp, WorkCenter } from '#/api/core/erp-routing';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import {
  ElButton,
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
  createRoutingApi,
  deleteRoutingApi,
  getNextRoutingNumberApi,
  getRoutingDetailApi,
  getRoutingListApi,
  getWorkCenterAllApi,
  updateRoutingApi,
} from '#/api/core/erp-routing';
import { getAllGoodsApi } from '#/api/core/goods';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpRouting' });

type GoodsOption = { label: string; value: string };
type OpEdit = {
  seq: number;
  name: string;
  work_center_id: string;
  std_hours: number;
  is_outsource: boolean;
};

const goodsOptions = ref<GoodsOption[]>([]);
const centerOptions = ref<WorkCenter[]>([]);
const dialogVisible = ref(false);
const editingId = ref<string | null>(null);
const form = reactive({
  number: '',
  product_id: '',
  version: '1.0',
  is_active: true,
  remark: '',
});
const ops = ref<OpEdit[]>([
  { seq: 10, name: '', work_center_id: '', std_hours: 1, is_outsource: false },
]);

async function fetchRoutingList(params: any) {
  const list = await getRoutingListApi({
    page: params.page?.currentPage || 1,
    size: params.page?.pageSize || 20,
    number: params.form?.number || undefined,
  });
  const rows = list || [];
  return { items: rows, total: rows.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'number', title: '编号', width: 130 },
      {
        key: 'product',
        title: '产成品',
        minWidth: 180,
        slots: { default: 'cell-product' },
      },
      { key: 'version', title: '版本', width: 90 },
      {
        key: 'ops_count',
        title: '工序数',
        width: 90,
        align: 'right',
        slots: { default: 'cell-ops_count' },
      },
      {
        key: 'is_active',
        title: '启用',
        width: 80,
        align: 'center',
        slots: { default: 'cell-is_active' },
      },
      {
        key: 'actions',
        title: '操作',
        width: 140,
        fixed: true,
        align: 'center',
        slots: { default: 'cell-actions' },
      },
    ],
    border: true,
    stripe: true,
    showIndex: true,
    proxyConfig: {
      autoLoad: true,
      ajax: { query: fetchRoutingList },
    },
    pagerConfig: { enabled: true, pageSize: 20 },
    toolbarConfig: {
      search: true,
      refresh: true,
      zoom: true,
      custom: true,
    },
  },
  formOptions: {
    schema: [
      {
        fieldName: 'number',
        label: '编号',
        component: 'Input',
        componentProps: { placeholder: '请输入编号', clearable: true },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

async function loadOptions() {
  const [goods, centers] = await Promise.all([
    getAllGoodsApi({ can_produce: true }),
    getWorkCenterAllApi().catch(() => []),
  ]);
  goodsOptions.value = (goods || []).map((g: any) => ({
    label: `${g.number} ${g.name}`,
    value: g.id,
  }));
  centerOptions.value = centers || [];
}

async function openCreate() {
  editingId.value = null;
  Object.assign(form, {
    number: '',
    product_id: '',
    version: '1.0',
    is_active: true,
    remark: '',
  });
  ops.value = [
    {
      seq: 10,
      name: '',
      work_center_id: '',
      std_hours: 1,
      is_outsource: false,
    },
  ];
  try {
    form.number = (await getNextRoutingNumberApi()).number;
  } catch {
    /* ignore */
  }
  dialogVisible.value = true;
}

async function openEdit(row: Routing) {
  editingId.value = row.id;
  const detail = await getRoutingDetailApi(row.id);
  Object.assign(form, {
    number: detail.number,
    product_id: detail.product_id,
    version: detail.version || '1.0',
    is_active: detail.is_active,
    remark: detail.remark || '',
  });
  ops.value = (detail.ops || []).map((op: RoutingOp) => ({
    seq: Number(op.seq || 10),
    name: op.name,
    work_center_id: op.work_center_id || '',
    std_hours: Number(op.std_hours || 0),
    is_outsource: !!op.is_outsource,
  }));
  if (!ops.value.length) {
    ops.value = [
      {
        seq: 10,
        name: '',
        work_center_id: '',
        std_hours: 1,
        is_outsource: false,
      },
    ];
  }
  dialogVisible.value = true;
}

function addOp() {
  const last = ops.value[ops.value.length - 1];
  ops.value.push({
    seq: (last?.seq || 0) + 10,
    name: '',
    work_center_id: '',
    std_hours: 1,
    is_outsource: false,
  });
}

function removeOp(index: number) {
  if (ops.value.length <= 1) {
    ElMessage.warning('至少保留一道工序');
    return;
  }
  ops.value.splice(index, 1);
}

async function save() {
  if (!form.product_id) {
    ElMessage.warning('请选择产成品');
    return;
  }
  const payloadOps = ops.value
    .filter((o) => o.name)
    .map((o) => ({
      seq: Number(o.seq),
      name: o.name,
      work_center_id: o.work_center_id || undefined,
      std_hours: Number(o.std_hours || 0),
      is_outsource: !!o.is_outsource,
    }));
  if (!payloadOps.length) {
    ElMessage.warning('请至少填写一道工序');
    return;
  }
  const data = {
    number: form.number || undefined,
    product_id: form.product_id,
    version: form.version,
    is_active: form.is_active,
    remark: form.remark,
    ops: payloadOps,
  };
  if (editingId.value) {
    await updateRoutingApi(editingId.value, data);
    ElMessage.success('已更新');
  } else {
    await createRoutingApi(data);
    ElMessage.success('已创建');
  }
  dialogVisible.value = false;
  gridApi.reload();
}

async function remove(row: Routing) {
  await ElMessageBox.confirm(`删除工艺路线 ${row.number}？`, '提示', {
    type: 'warning',
  });
  await deleteRoutingApi(row.id);
  ElMessage.success('已删除');
  gridApi.reload();
}

onMounted(async () => {
  await loadOptions();
});
</script>

<template>
  <Page auto-content-height>
    <Grid>
      <template #toolbar-actions>
        <ElButton type="primary" :icon="Plus" @click="openCreate">新建</ElButton>
      </template>
      <template #cell-product="{ row }">
        {{ row.product_number }} {{ row.product_name }}
      </template>
      <template #cell-ops_count="{ row }">
        {{ row.ops_count || 0 }}
      </template>
      <template #cell-is_active="{ row }">
        <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
          {{ row.is_active ? '是' : '否' }}
        </ElTag>
      </template>
      <template #cell-actions="{ row }">
        <ElButton link type="primary" @click="openEdit(row)">编辑</ElButton>
        <ElButton link type="danger" @click="remove(row)">删除</ElButton>
      </template>
    </Grid>

    <ElDialog
      v-model="dialogVisible"
      :title="editingId ? '编辑工艺路线' : '新建工艺路线'"
      width="860px"
      destroy-on-close
    >
      <ElForm label-width="90px">
        <div class="grid grid-cols-2 gap-2">
          <ElFormItem label="编号"
            ><ElInput v-model="form.number"
          /></ElFormItem>
          <ElFormItem label="版本"
            ><ElInput v-model="form.version"
          /></ElFormItem>
          <ElFormItem label="产成品" required class="col-span-2">
            <ElSelect v-model="form.product_id" filterable class="w-full">
              <ElOption
                v-for="g in goodsOptions"
                :key="g.value"
                :label="g.label"
                :value="g.value"
              />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="启用"
            ><ElSwitch v-model="form.is_active"
          /></ElFormItem>
          <ElFormItem label="备注"
            ><ElInput v-model="form.remark"
          /></ElFormItem>
        </div>
      </ElForm>
      <ElTable :data="ops" border stripe class="mt-2">
        <ElTableColumn label="序" width="90">
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.seq"
              :min="1"
              :step="10"
              controls-position="right"
            />
          </template>
        </ElTableColumn>
        <ElTableColumn label="工序名称" min-width="140">
          <template #default="{ row }"><ElInput v-model="row.name" /></template>
        </ElTableColumn>
        <ElTableColumn label="工作中心" min-width="160">
          <template #default="{ row }">
            <ElSelect
              v-model="row.work_center_id"
              clearable
              filterable
              class="w-full"
            >
              <ElOption
                v-for="c in centerOptions"
                :key="c.id"
                :label="`${c.number} ${c.name}`"
                :value="c.id"
              />
            </ElSelect>
          </template>
        </ElTableColumn>
        <ElTableColumn label="标准工时" width="120">
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.std_hours"
              :min="0"
              :precision="4"
              controls-position="right"
            />
          </template>
        </ElTableColumn>
        <ElTableColumn label="外协" width="80" align="center">
          <template #default="{ row }"
            ><ElSwitch v-model="row.is_outsource"
          /></template>
        </ElTableColumn>
        <ElTableColumn label="" width="60">
          <template #default="{ $index }">
            <ElButton link type="danger" @click="removeOp($index)">删</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
      <div class="mt-2"><ElButton @click="addOp">加工序</ElButton></div>
      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" @click="save">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
