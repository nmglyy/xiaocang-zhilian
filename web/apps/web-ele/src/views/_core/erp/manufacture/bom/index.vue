<script lang="ts" setup>
import type {
  Bom,
  BomExplode,
  BomExplodeNode,
  BomItem,
} from '#/api/core/erp-manufacture';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import {
  ElButton,
  ElDatePicker,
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
  ElTree,
} from 'element-plus';

import {
  createBomApi,
  deleteBomApi,
  explodeBomApi,
  getBomDetailApi,
  getBomListApi,
  getNextBomNumberApi,
  obsoleteBomApi,
  releaseBomApi,
  updateBomApi,
} from '#/api/core/erp-manufacture';
import { getAllGoodsApi } from '#/api/core/goods';
import { requestClient } from '#/api/request';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'ErpBom' });

type GoodsOption = { label: string; value: string; unit_id?: string };
type EditItem = {
  material_id: string;
  unit_id: string;
  qty_per: number;
  loss_rate: number;
  substitute_material_id: string;
  substitute_unit_id: string;
  substitute_ratio: number;
};

const goodsOptions = ref<GoodsOption[]>([]);

const dialogVisible = ref(false);
const editingId = ref<string | null>(null);
const form = reactive({
  number: '',
  product_id: '',
  version: '1.0',
  is_active: true,
  remark: '',
});
const items = ref<EditItem[]>([
  {
    material_id: '',
    unit_id: '',
    qty_per: 1,
    loss_rate: 0,
    substitute_material_id: '',
    substitute_unit_id: '',
    substitute_ratio: 1,
  },
]);

const explodeVisible = ref(false);
const drawingsVisible = ref(false);
const drawingsTitle = ref('');
const linkedDrawings = ref<
  { doc_no: string; title: string; version: string; status: string; status_display?: string }[]
>([]);
const explodeTree = ref<any[]>([]);
const explodeTitle = ref('BOM 多阶展算');

async function fetchBomList(params: any) {
  const list = await getBomListApi({
    number: params.form?.number || undefined,
    page: params.page?.currentPage || 1,
    size: params.page?.pageSize || 20,
  });
  const rows = list || [];
  return { items: rows, total: rows.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'number', title: '编号', width: 140 },
      {
        key: 'product',
        title: '产成品',
        minWidth: 200,
        slots: { default: 'cell-product' },
      },
      { key: 'version', title: '版本', width: 90 },
      {
        key: 'items_count',
        title: '明细数',
        width: 90,
        align: 'right',
        slots: { default: 'cell-items_count' },
      },
      {
        key: 'is_active',
        title: '启用',
        width: 90,
        align: 'center',
        slots: { default: 'cell-is_active' },
      },
      {
        key: 'approval_status',
        title: '发布状态',
        width: 110,
        align: 'center',
        slots: { default: 'cell-approval_status' },
      },
      {
        key: 'effective_date',
        title: '生效/失效',
        width: 190,
        slots: { default: 'cell_dates' },
      },
      {
        key: 'actions',
        title: '操作',
        width: 380,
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
      ajax: { query: fetchBomList },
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
        label: 'BOM编号',
        component: 'Input',
        componentProps: { placeholder: '请输入编号', clearable: true },
      },
    ],
    showCollapseButton: false,
    submitOnChange: false,
  },
});

async function loadGoods() {
  const list = await getAllGoodsApi();
  goodsOptions.value = ((list || []) as any[])
    .filter((g) => g.goods_type !== 'service')
    .map((g) => ({
      label: `${g.number} ${g.name}`,
      value: g.id,
      unit_id: g.unit_id || g.unit?.id,
    }));
}

function emptyItem(): EditItem {
  return {
    material_id: '',
    unit_id: '',
    qty_per: 1,
    loss_rate: 0,
    substitute_material_id: '',
    substitute_unit_id: '',
    substitute_ratio: 1,
  };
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
  items.value = [emptyItem()];
  try {
    const next = await getNextBomNumberApi();
    form.number = next.number;
  } catch {
    /* ignore */
  }
  dialogVisible.value = true;
}

async function openEdit(row: Bom) {
  editingId.value = row.id;
  const detail = await getBomDetailApi(row.id);
  Object.assign(form, {
    number: detail.number,
    product_id: detail.product_id,
    version: detail.version || '1.0',
    is_active: detail.is_active,
    remark: detail.remark || '',
  });
  items.value = (detail.items || []).map((it: BomItem) => {
    const sub = it.substitute || it.substitutes?.[0];
    return {
      material_id: it.material_id,
      unit_id: it.unit_id,
      qty_per: Number(it.qty_per || 0),
      loss_rate: Number(it.loss_rate || 0),
      substitute_material_id: sub?.material_id || '',
      substitute_unit_id: sub?.unit_id || '',
      substitute_ratio: Number(sub?.ratio || 1),
    };
  });
  if (!items.value.length) items.value = [emptyItem()];
  dialogVisible.value = true;
}

function onMaterialChange(row: EditItem) {
  const goods = goodsOptions.value.find((g) => g.value === row.material_id);
  if (goods?.unit_id) row.unit_id = goods.unit_id;
}

function onSubstituteChange(row: EditItem) {
  const goods = goodsOptions.value.find(
    (g) => g.value === row.substitute_material_id,
  );
  if (goods?.unit_id) row.substitute_unit_id = goods.unit_id;
}

function addItem() {
  items.value.push(emptyItem());
}

function removeItem(index: number) {
  if (items.value.length <= 1) {
    ElMessage.warning('至少保留一行物料');
    return;
  }
  items.value.splice(index, 1);
}

function mapExplodeNodes(nodes: BomExplodeNode[]): any[] {
  return (nodes || []).map((n) => ({
    label: `L${n.level} ${n.material_number || ''} ${n.material_name || ''} × ${n.quantity}`,
    children: mapExplodeNodes(n.children || []),
  }));
}

async function openExplode(row: Bom) {
  try {
    const data: BomExplode = await explodeBomApi(row.id, 1);
    explodeTitle.value = `展算 ${data.bom_number} / ${data.product_number} ${data.product_name}`;
    explodeTree.value = mapExplodeNodes(data.children || []);
    explodeVisible.value = true;
  } catch (error) {
    console.error(error);
  }
}

async function openDrawings(row: Bom) {
  drawingsTitle.value = `图纸 ${row.number} / ${row.product_number || ''}`;
  const list =
    (await requestClient.get<any[]>('/api/core/drawing', {
      params: { product_id: row.product_id, bom_id: row.id },
    })) || [];
  const byProduct =
    list.length > 0
      ? list
      : (await requestClient.get<any[]>('/api/core/drawing', {
          params: { product_id: row.product_id },
        })) || [];
  linkedDrawings.value = byProduct.filter(
    (d) => d.status === 'released' || d.status === 'draft',
  );
  drawingsVisible.value = true;
}

async function saveBom() {
  if (!form.product_id) {
    ElMessage.warning('请选择产成品');
    return;
  }
  const product = goodsOptions.value.find((g) => g.value === form.product_id);
  const payloadItems = items.value
    .filter((it) => it.material_id && Number(it.qty_per) > 0)
    .map((it, idx) => {
      const g = goodsOptions.value.find((x) => x.value === it.material_id);
      const subGoods = goodsOptions.value.find(
        (x) => x.value === it.substitute_material_id,
      );
      const base: any = {
        material_id: it.material_id,
        unit_id: it.unit_id || g?.unit_id || product?.unit_id || '',
        qty_per: Number(it.qty_per),
        loss_rate: Number(it.loss_rate || 0),
        sort: idx + 1,
      };
      if (it.substitute_material_id) {
        base.substitute = {
          material_id: it.substitute_material_id,
          unit_id: it.substitute_unit_id || subGoods?.unit_id || '',
          priority: 1,
          ratio: Number(it.substitute_ratio || 1),
        };
      }
      return base;
    });
  if (!payloadItems.length || payloadItems.some((it) => !it.unit_id)) {
    ElMessage.warning('请完善物料与单位');
    return;
  }
  if (payloadItems.some((it) => it.substitute && !it.substitute.unit_id)) {
    ElMessage.warning('请完善替代料单位');
    return;
  }
  if (form.is_active) {
    try {
      const gate = await requestClient.get<{
        ok: boolean;
        warnings?: string[];
      }>(`/api/core/plm/structure-gate/${form.product_id}`, {
        params: editingId.value ? { bom_id: editingId.value } : undefined,
      });
      if (gate && !gate.ok && (gate.warnings || []).length) {
        await ElMessageBox.confirm(
          `${(gate.warnings || []).join('\n')}\n\n仍要启用并保存该 BOM？`,
          '结构门禁提示',
          { type: 'warning', confirmButtonText: '仍要保存', cancelButtonText: '取消' },
        );
      }
    } catch (e: any) {
      if (e === 'cancel' || e?.action === 'cancel') return;
      // 门禁接口失败不阻断保存
    }
  }
  try {
    const data = {
      number: form.number || undefined,
      product_id: form.product_id,
      version: form.version,
      is_active: form.is_active,
      remark: form.remark,
      items: payloadItems,
    };
    if (editingId.value) {
      await updateBomApi(editingId.value, data);
      ElMessage.success('BOM 已更新');
    } else {
      await createBomApi(data);
      ElMessage.success('BOM 已创建');
    }
    dialogVisible.value = false;
    gridApi.reload();
  } catch (error) {
    console.error(error);
  }
}

const releaseVisible = ref(false);
const releaseTarget = ref<Bom | null>(null);
const releaseForm = reactive({
  effective_date: '',
  expiry_date: '',
  supersede_others: true,
});

function statusText(status?: string) {
  return status === 'draft' ? '草稿' : status === 'obsolete' ? '已停用' : '已发布';
}

function statusTagType(status?: string) {
  return status === 'draft' ? 'info' : status === 'obsolete' ? 'danger' : 'success';
}

function openRelease(row: Bom) {
  releaseTarget.value = row;
  releaseForm.effective_date = '';
  releaseForm.expiry_date = '';
  releaseForm.supersede_others = true;
  releaseVisible.value = true;
}

async function submitRelease() {
  const row = releaseTarget.value;
  if (!row) return;
  try {
    await releaseBomApi(row.id, {
      effective_date: releaseForm.effective_date || undefined,
      expiry_date: releaseForm.expiry_date || undefined,
      supersede_others: releaseForm.supersede_others,
    });
    ElMessage.success('已发布');
    releaseVisible.value = false;
    gridApi.reload();
  } catch (error: any) {
    console.error(error);
  }
}

async function stopBom(row: Bom) {
  try {
    await ElMessageBox.confirm(
      `停用 BOM ${row.number} v${row.version}？停用后 MRP/工单不再选用该版本。`,
      '提示',
      { type: 'warning' },
    );
    await obsoleteBomApi(row.id);
    ElMessage.success('已停用');
    gridApi.reload();
  } catch (error: any) {
    if (error !== 'cancel') console.error(error);
  }
}

async function removeBom(row: Bom) {
  try {
    await ElMessageBox.confirm(`确认删除 BOM ${row.number}？`, '提示', {
      type: 'warning',
    });
    await deleteBomApi(row.id);
    ElMessage.success('已删除');
    gridApi.reload();
  } catch (error: any) {
    if (error !== 'cancel') console.error(error);
  }
}

onMounted(async () => {
  await loadGoods();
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
      <template #cell-items_count="{ row }">
        {{ row.items_count || 0 }}
      </template>
      <template #cell-is_active="{ row }">
        <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
          {{ row.is_active ? '是' : '否' }}
        </ElTag>
      </template>
      <template #cell-approval_status="{ row }">
        <ElTag :type="statusTagType(row.approval_status)" size="small">
          {{ statusText(row.approval_status) }}
        </ElTag>
      </template>
      <template #cell_dates="{ row }">
        <span class="text-xs">
          {{ row.effective_date || '不限' }} ~ {{ row.expiry_date || '不限' }}
        </span>
      </template>
      <template #cell-actions="{ row }">
        <ElButton link type="primary" @click="openEdit(row)">编辑</ElButton>
        <ElButton link type="success" @click="openExplode(row)">展算</ElButton>
        <ElButton v-if="row.approval_status !== 'released'" link type="warning" @click="openRelease(row)">
          发布
        </ElButton>
        <ElButton v-if="row.approval_status !== 'obsolete'" link type="danger" @click="stopBom(row)">
          停用
        </ElButton>
        <ElButton link @click="openDrawings(row)">图纸</ElButton>
        <ElButton link type="danger" plain @click="removeBom(row)">删除</ElButton>
      </template>
    </Grid>

    <ElDialog
      v-model="dialogVisible"
      :title="editingId ? '编辑BOM' : '新建BOM'"
      width="980px"
      destroy-on-close
    >
      <ElForm label-width="90px">
        <div class="grid grid-cols-2 gap-2">
          <ElFormItem label="编号">
            <ElInput v-model="form.number" />
          </ElFormItem>
          <ElFormItem label="版本">
            <ElInput v-model="form.version" />
          </ElFormItem>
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
          <ElFormItem label="启用">
            <ElSwitch v-model="form.is_active" />
          </ElFormItem>
          <ElFormItem label="备注">
            <ElInput v-model="form.remark" />
          </ElFormItem>
        </div>
      </ElForm>

      <ElTable :data="items" border stripe class="mt-2">
        <ElTableColumn label="物料" min-width="180">
          <template #default="{ row }">
            <ElSelect
              v-model="row.material_id"
              filterable
              class="w-full"
              @change="onMaterialChange(row)"
            >
              <ElOption
                v-for="g in goodsOptions"
                :key="g.value"
                :label="g.label"
                :value="g.value"
              />
            </ElSelect>
          </template>
        </ElTableColumn>
        <ElTableColumn label="单位用量" width="120">
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.qty_per"
              :min="0"
              :precision="4"
              controls-position="right"
              class="w-full"
            />
          </template>
        </ElTableColumn>
        <ElTableColumn label="损耗%" width="100">
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.loss_rate"
              :min="0"
              :precision="2"
              controls-position="right"
              class="w-full"
            />
          </template>
        </ElTableColumn>
        <ElTableColumn label="替代料" min-width="180">
          <template #default="{ row }">
            <ElSelect
              v-model="row.substitute_material_id"
              filterable
              clearable
              class="w-full"
              placeholder="可选"
              @change="onSubstituteChange(row)"
            >
              <ElOption
                v-for="g in goodsOptions"
                :key="g.value"
                :label="g.label"
                :value="g.value"
              />
            </ElSelect>
          </template>
        </ElTableColumn>
        <ElTableColumn label="替代比例" width="110">
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.substitute_ratio"
              :min="0.0001"
              :precision="4"
              controls-position="right"
              class="w-full"
            />
          </template>
        </ElTableColumn>
        <ElTableColumn label="" width="60">
          <template #default="{ $index }">
            <ElButton link type="danger" @click="removeItem($index)">删</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
      <div class="mt-2">
        <ElButton @click="addItem">加一行</ElButton>
      </div>

      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" @click="saveBom">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="explodeVisible"
      :title="explodeTitle"
      width="640px"
      destroy-on-close
    >
      <ElTree :data="explodeTree" default-expand-all />
      <div
        v-if="!explodeTree.length"
        class="text-muted-foreground py-6 text-center text-sm"
      >
        无下层结构
      </div>
    </ElDialog>

    <ElDialog
      v-model="drawingsVisible"
      :title="drawingsTitle"
      width="640px"
      destroy-on-close
    >
      <ElTable :data="linkedDrawings" border stripe size="small" empty-text="暂无关联图纸">
        <ElTableColumn prop="doc_no" label="图号" width="120" />
        <ElTableColumn prop="title" label="标题" min-width="140" />
        <ElTableColumn prop="version" label="版本" width="80" />
        <ElTableColumn label="状态" width="100">
          <template #default="{ row }">
            <ElTag
              :type="row.status === 'released' ? 'success' : 'warning'"
              size="small"
            >
              {{ row.status_display || row.status }}
            </ElTag>
          </template>
        </ElTableColumn>
      </ElTable>
    </ElDialog>

    <ElDialog
      v-model="releaseVisible"
      :title="`发布 BOM ${releaseTarget?.number || ''} v${releaseTarget?.version || ''}`"
      width="520px"
      destroy-on-close
    >
      <ElForm label-width="110px">
        <ElFormItem label="生效日期">
          <ElDatePicker
            v-model="releaseForm.effective_date"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="空 = 立即生效"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="失效日期">
          <ElDatePicker
            v-model="releaseForm.expiry_date"
            type="date"
            value-format="YYYY-MM-DD"
            placeholder="空 = 不限"
            class="w-full"
          />
        </ElFormItem>
        <ElFormItem label="停用旧版本">
          <ElSwitch v-model="releaseForm.supersede_others" />
          <span class="ml-2 text-xs text-gray-500">
            开启后同产品其他已发布版本自动置为已停用
          </span>
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="releaseVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitRelease">确认发布</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
