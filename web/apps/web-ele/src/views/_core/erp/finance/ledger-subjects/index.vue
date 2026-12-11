<script lang="ts" setup>
import type { AccountSubject } from '#/api/core/erp-ledger';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus, Refresh } from '@vben/icons';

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
  ElUpload,
} from 'element-plus';

import {
  createLedgerSubjectApi,
  deleteLedgerSubjectApi,
  getLedgerSubjectsApi,
  importLedgerSubjectsApi,
  seedLedgerSubjectsApi,
  updateLedgerSubjectApi,
} from '#/api/core/erp-ledger';

defineOptions({ name: 'ErpLedgerSubjects' });

const TYPE_OPTIONS = [
  { label: '资产', value: 'asset' },
  { label: '负债', value: 'liability' },
  { label: '权益', value: 'equity' },
  { label: '收入', value: 'income' },
  { label: '费用', value: 'expense' },
];

const DIRECTION_OPTIONS = [
  { label: '借方', value: 'debit' },
  { label: '贷方', value: 'credit' },
];

const loading = ref(false);
const rows = ref<AccountSubject[]>([]);
const keyword = ref('');
const subjectType = ref('');

const dialogVisible = ref(false);
const editingId = ref<string | null>(null);
const form = reactive({
  code: '',
  name: '',
  subject_type: 'asset',
  balance_direction: 'debit',
  is_leaf: true,
  is_enabled: true,
  remark: '',
});

function normalizeList(data: any): AccountSubject[] {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  if (Array.isArray(data?.results)) return data.results;
  return [];
}

async function loadData() {
  loading.value = true;
  try {
    const data = await getLedgerSubjectsApi({
      name: keyword.value || undefined,
      subject_type: subjectType.value || undefined,
      page: 1,
      size: 200,
    });
    rows.value = normalizeList(data);
  } catch (error) {
    console.error(error);
    ElMessage.error('加载会计科目失败');
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  editingId.value = null;
  Object.assign(form, {
    code: '',
    name: '',
    subject_type: 'asset',
    balance_direction: 'debit',
    is_leaf: true,
    is_enabled: true,
    remark: '',
  });
  dialogVisible.value = true;
}

function openEdit(row: AccountSubject) {
  editingId.value = row.id;
  Object.assign(form, {
    code: row.code,
    name: row.name,
    subject_type: row.subject_type,
    balance_direction: row.balance_direction,
    is_leaf: row.is_leaf,
    is_enabled: row.is_enabled,
    remark: row.remark || '',
  });
  dialogVisible.value = true;
}

async function saveSubject() {
  if (!form.code.trim() || !form.name.trim()) {
    ElMessage.warning('请填写科目编码和名称');
    return;
  }
  try {
    if (editingId.value) {
      await updateLedgerSubjectApi(editingId.value, { ...form });
      ElMessage.success('科目已更新');
    } else {
      await createLedgerSubjectApi({ ...form });
      ElMessage.success('科目已创建');
    }
    dialogVisible.value = false;
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

async function removeSubject(row: AccountSubject) {
  if (row.is_system) {
    ElMessage.warning('系统预置科目不可删除');
    return;
  }
  try {
    await ElMessageBox.confirm(`确认删除科目 ${row.code} ${row.name}？`, '提示', {
      type: 'warning',
    });
    await deleteLedgerSubjectApi(row.id);
    ElMessage.success('已删除');
    await loadData();
  } catch (error: any) {
    if (error !== 'cancel') console.error(error);
  }
}

async function seedSubjects() {
  try {
    await seedLedgerSubjectsApi();
    ElMessage.success('预置科目已初始化');
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

async function onImportSubjects(file: File) {
  try {
    const result: any = await importLedgerSubjectsApi(file);
    ElMessage.success(
      `导入完成：成功 ${result?.success_count || 0}，失败 ${result?.error_count || 0}`,
    );
    await loadData();
  } catch (error) {
    console.error(error);
  }
  return false;
}

onMounted(loadData);
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <div class="flex flex-wrap items-center gap-2">
        <ElInput
          v-model="keyword"
          clearable
          placeholder="编码/名称"
          style="width: 200px"
          @keyup.enter="loadData"
        />
        <ElSelect
          v-model="subjectType"
          clearable
          placeholder="科目类型"
          style="width: 140px"
        >
          <ElOption
            v-for="item in TYPE_OPTIONS"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </ElSelect>
        <ElButton type="primary" @click="loadData">
          <Refresh class="mr-1 size-4" />
          查询
        </ElButton>
        <ElButton @click="seedSubjects">初始化预置科目</ElButton>
        <ElUpload
          :show-file-list="false"
          :before-upload="onImportSubjects"
          accept=".xlsx,.xls"
        >
          <ElButton>导入科目</ElButton>
        </ElUpload>
        <ElButton type="success" @click="openCreate">
          <Plus class="mr-1 size-4" />
          新增科目
        </ElButton>
      </div>

      <ElTable v-loading="loading" :data="rows" border stripe>
        <ElTableColumn prop="code" label="编码" width="120" />
        <ElTableColumn prop="name" label="名称" min-width="140" />
        <ElTableColumn label="类型" width="100">
          <template #default="{ row }">
            {{ row.subject_type_display || row.subject_type }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="余额方向" width="100">
          <template #default="{ row }">
            {{ row.balance_direction_display || row.balance_direction }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="末级" width="80" align="center">
          <template #default="{ row }">
            <ElTag :type="row.is_leaf ? 'success' : 'info'" size="small">
              {{ row.is_leaf ? '是' : '否' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="系统" width="80" align="center">
          <template #default="{ row }">
            <ElTag v-if="row.is_system" type="warning" size="small">预置</ElTag>
            <span v-else>-</span>
          </template>
        </ElTableColumn>
        <ElTableColumn label="启用" width="80" align="center">
          <template #default="{ row }">
            <ElTag :type="row.is_enabled ? 'success' : 'danger'" size="small">
              {{ row.is_enabled ? '是' : '否' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="160" fixed="right">
          <template #default="{ row }">
            <ElButton link type="primary" @click="openEdit(row)">编辑</ElButton>
            <ElButton
              link
              type="danger"
              :disabled="row.is_system"
              @click="removeSubject(row)"
            >
              删除
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </div>

    <ElDialog
      v-model="dialogVisible"
      :title="editingId ? '编辑科目' : '新增科目'"
      width="480px"
      destroy-on-close
    >
      <ElForm label-width="100px">
        <ElFormItem label="科目编码" required>
          <ElInput v-model="form.code" :disabled="!!editingId" />
        </ElFormItem>
        <ElFormItem label="科目名称" required>
          <ElInput v-model="form.name" />
        </ElFormItem>
        <ElFormItem label="科目类型" required>
          <ElSelect v-model="form.subject_type" class="w-full">
            <ElOption
              v-for="item in TYPE_OPTIONS"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="余额方向" required>
          <ElSelect v-model="form.balance_direction" class="w-full">
            <ElOption
              v-for="item in DIRECTION_OPTIONS"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="末级科目">
          <ElSwitch v-model="form.is_leaf" />
        </ElFormItem>
        <ElFormItem label="启用">
          <ElSwitch v-model="form.is_enabled" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="form.remark" type="textarea" :rows="2" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" @click="saveSubject">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
