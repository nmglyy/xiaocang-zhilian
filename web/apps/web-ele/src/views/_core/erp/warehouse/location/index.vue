<script lang="ts" setup>
import { onMounted, reactive, ref } from 'vue';

import {
  ElButton,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
  ElTabPane,
  ElTabs,
} from 'element-plus';

import { getAllWarehouseApi } from '#/api/core/erp-base';
import {
  createLocationApi,
  deleteLocationApi,
  listLocationStockApi,
  type LocationStockRow,
  updateLocationApi,
  type StorageLocationRow,
} from '#/api/core/erp-wms';

interface WarehouseOption {
  id: string;
  name: string;
}

const TYPE_TEXT: Record<string, string> = {
  defective: '不良品位',
  picking: '拣货位',
  staging: '暂存位',
  storage: '存储位',
};

const TYPE_TAG: Record<string, string> = {
  defective: 'danger',
  picking: 'warning',
  staging: 'info',
  storage: 'success',
};

const activeTab = ref('archive');
const rows = ref<StorageLocationRow[]>([]);
const warehouses = ref<WarehouseOption[]>([]);
const loading = ref(false);
const filterWarehouseId = ref('');

const dialogVisible = ref(false);
const editingId = ref<null | string>(null);
const form = reactive({
  warehouse_id: '',
  code: '',
  name: '',
  location_type: 'storage',
  is_active: true,
  remark: '',
});

const stockRows = ref<LocationStockRow[]>([]);
const stockLoading = ref(false);

async function loadWarehouses() {
  try {
    warehouses.value = (await getAllWarehouseApi()) || [];
  } catch (error) {
    console.error(error);
  }
}

async function load() {
  loading.value = true;
  try {
    const res: any = await listLocationsApi(
      filterWarehouseId.value ? { warehouse_id: filterWarehouseId.value } : undefined,
    );
    rows.value = res.items || res || [];
  } catch (error) {
    console.error(error);
  } finally {
    loading.value = false;
  }
}

async function loadStock() {
  stockLoading.value = true;
  try {
    const res = await listLocationStockApi(
      filterWarehouseId.value ? { warehouse_id: filterWarehouseId.value } : undefined,
    );
    stockRows.value = res.items || [];
  } catch (error) {
    console.error(error);
  } finally {
    stockLoading.value = false;
  }
}

function openCreate() {
  editingId.value = null;
  Object.assign(form, {
    warehouse_id: filterWarehouseId.value || '',
    code: '',
    name: '',
    location_type: 'storage',
    is_active: true,
    remark: '',
  });
  dialogVisible.value = true;
}

function openEdit(row: StorageLocationRow) {
  editingId.value = row.id;
  Object.assign(form, {
    warehouse_id: row.warehouse_id,
    code: row.code,
    name: row.name || '',
    location_type: row.location_type || 'storage',
    is_active: row.is_active,
    remark: row.remark || '',
  });
  dialogVisible.value = true;
}

async function submit() {
  if (!form.warehouse_id || !form.code) {
    ElMessage.warning('仓库与库位编码必填');
    return;
  }
  try {
    if (editingId.value) {
      await updateLocationApi(editingId.value, { ...form });
      ElMessage.success('已更新');
    } else {
      await createLocationApi({ ...form });
      ElMessage.success('已创建');
    }
    dialogVisible.value = false;
    await load();
  } catch (error) {
    console.error(error);
  }
}

async function remove(row: StorageLocationRow) {
  try {
    await ElMessageBox.confirm(`删除库位 ${row.code}？`, '提示', { type: 'warning' });
  } catch {
    return;
  }
  try {
    await deleteLocationApi(row.id);
    ElMessage.success('已删除');
    await load();
  } catch (error) {
    console.error(error);
  }
}

function warehouseName(id: string) {
  return warehouses.value.find((w) => w.id === id)?.name || id.slice(0, 8);
}

function onTabChange(name: string | number) {
  if (name === 'stock') loadStock();
}

onMounted(async () => {
  await loadWarehouses();
  await load();
});
</script>

<template>
  <Page title="库位档案" description="仓库内库位编码与类型管理；库位库存为辅助维度，主库存以库存查询为准。">
    <div class="mb-3 flex items-center gap-2">
      <ElSelect
        v-model="filterWarehouseId"
        placeholder="全部仓库"
        clearable
        class="w-52"
        size="small"
        @change="load"
      >
        <ElOption
          v-for="w in warehouses"
          :key="w.id"
          :label="w.name"
          :value="w.id"
        />
      </ElSelect>
      <ElButton size="small" type="primary" @click="openCreate">新建库位</ElButton>
    </div>

    <ElTabs v-model="activeTab" @tab-change="onTabChange">
      <ElTabPane label="库位档案" name="archive">
        <ElTable :data="rows" border size="small" v-loading="loading">
          <ElTableColumn label="仓库" width="140">
            <template #default="{ row }">{{ warehouseName(row.warehouse_id) }}</template>
          </ElTableColumn>
          <ElTableColumn prop="code" label="库位编码" width="140" />
          <ElTableColumn prop="name" label="名称" min-width="140">
            <template #default="{ row }">{{ row.name || '-' }}</template>
          </ElTableColumn>
          <ElTableColumn label="类型" width="110" align="center">
            <template #default="{ row }">
              <ElTag :type="TYPE_TAG[row.location_type] || 'info'" size="small">
                {{ TYPE_TEXT[row.location_type] || row.location_type }}
              </ElTag>
            </template>
          </ElTableColumn>
          <ElTableColumn label="启用" width="80" align="center">
            <template #default="{ row }">
              <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
                {{ row.is_active ? '是' : '否' }}
              </ElTag>
            </template>
          </ElTableColumn>
          <ElTableColumn prop="remark" label="备注" min-width="140">
            <template #default="{ row }">{{ row.remark || '-' }}</template>
          </ElTableColumn>
          <ElTableColumn label="操作" width="140" fixed="right">
            <template #default="{ row }">
              <ElButton link type="primary" size="small" @click="openEdit(row)">编辑</ElButton>
              <ElButton link type="danger" size="small" @click="remove(row)">删除</ElButton>
            </template>
          </ElTableColumn>
        </ElTable>
      </ElTabPane>

      <ElTabPane label="库位库存" name="stock">
        <ElTable :data="stockRows" border size="small" v-loading="stockLoading">
          <ElTableColumn label="仓库" width="140">
            <template #default="{ row }">{{ row.warehouse_name }}</template>
          </ElTableColumn>
          <ElTableColumn prop="location_code" label="库位" width="120" />
          <ElTableColumn prop="goods_number" label="商品编号" width="140" />
          <ElTableColumn prop="goods_name" label="商品名称" min-width="180" />
          <ElTableColumn prop="quantity" label="库位数量" width="120" align="right" />
        </ElTable>
      </ElTabPane>
    </ElTabs>

    <ElDialog
      v-model="dialogVisible"
      :title="editingId ? '编辑库位' : '新建库位'"
      width="480px"
      destroy-on-close
    >
      <ElForm label-width="90px">
        <ElFormItem label="仓库" required>
          <ElSelect v-model="form.warehouse_id" class="w-full">
            <ElOption
              v-for="w in warehouses"
              :key="w.id"
              :label="w.name"
              :value="w.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="库位编码" required>
          <ElInput v-model="form.code" placeholder="如 A-01-01" />
        </ElFormItem>
        <ElFormItem label="名称">
          <ElInput v-model="form.name" />
        </ElFormItem>
        <ElFormItem label="类型">
          <ElSelect v-model="form.location_type" class="w-full">
            <ElOption label="存储位" value="storage" />
            <ElOption label="拣货位" value="picking" />
            <ElOption label="暂存位" value="staging" />
            <ElOption label="不良品位" value="defective" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="启用">
          <ElSwitch v-model="form.is_active" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="form.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submit">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
