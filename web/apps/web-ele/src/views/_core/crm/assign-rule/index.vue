<script lang="ts" setup>
import type { CrmAssignRule } from '#/api/core/crm';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import {
  ElButton,
  ElCard,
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
  createCrmAssignRuleApi,
  deleteCrmAssignRuleApi,
  getCrmAssignRuleListApi,
  updateCrmAssignRuleApi,
} from '#/api/core/crm';

import CrmUserSelect from '../components/crm-user-select.vue';

defineOptions({ name: 'CrmAssignRule' });

type Strategy = 'fixed' | 'round_robin' | 'to_public';

const STRATEGY_LABEL: Record<Strategy, string> = {
  fixed: '指定负责人',
  round_robin: '成员轮询',
  to_public: '直接进公海',
};

const list = ref<CrmAssignRule[]>([]);
const loading = ref(false);
const dialogVisible = ref(false);
const saving = ref(false);
const editingId = ref('');

const form = reactive({
  name: '',
  priority: 100,
  is_active: true,
  match_source: 'wecom',
  match_contact_way_code: '',
  match_lead_tag: '',
  strategy: 'fixed' as Strategy,
  assignee_user_ids: [] as string[],
  remark: '',
});

function resetForm() {
  Object.assign(form, {
    name: '',
    priority: 100,
    is_active: true,
    match_source: 'wecom',
    match_contact_way_code: '',
    match_lead_tag: '',
    strategy: 'fixed',
    assignee_user_ids: [],
    remark: '',
  });
}

async function fetchList() {
  try {
    loading.value = true;
    list.value = (await getCrmAssignRuleListApi()) || [];
  } catch {
    list.value = [];
    ElMessage.error('加载分配规则失败');
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  editingId.value = '';
  resetForm();
  dialogVisible.value = true;
}

function openEdit(row: CrmAssignRule) {
  editingId.value = row.id;
  Object.assign(form, {
    name: row.name,
    priority: row.priority ?? 100,
    is_active: row.is_active !== false,
    match_source: row.match_source || '',
    match_contact_way_code: row.match_contact_way_code || '',
    match_lead_tag: row.match_lead_tag || '',
    strategy: (['fixed', 'round_robin', 'to_public'].includes(row.strategy)
      ? row.strategy
      : 'fixed') as Strategy,
    assignee_user_ids: [...(row.assignee_user_ids || [])],
    remark: row.remark || '',
  });
  dialogVisible.value = true;
}

function buildPayload() {
  return {
    name: form.name.trim(),
    priority: form.priority,
    is_active: form.is_active,
    match_source: form.match_source.trim(),
    match_contact_way_code: form.match_contact_way_code.trim(),
    match_lead_tag: form.match_lead_tag.trim(),
    strategy: form.strategy,
    assignee_user_ids:
      form.strategy === 'to_public' ? [] : [...form.assignee_user_ids],
    remark: form.remark.trim() || undefined,
  };
}

async function handleSave() {
  if (!form.name.trim()) {
    ElMessage.warning('请填写规则名称');
    return;
  }
  if (form.strategy !== 'to_public' && !form.assignee_user_ids.length) {
    ElMessage.warning('请选择至少一个负责人');
    return;
  }
  try {
    saving.value = true;
    const payload = buildPayload();
    if (editingId.value) {
      await updateCrmAssignRuleApi(editingId.value, payload);
    } else {
      await createCrmAssignRuleApi(payload);
    }
    ElMessage.success('已保存');
    dialogVisible.value = false;
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '保存失败');
  } finally {
    saving.value = false;
  }
}

async function handleDelete(row: CrmAssignRule) {
  try {
    await ElMessageBox.confirm(`确定删除规则「${row.name}」？`, '提示', {
      type: 'warning',
    });
    await deleteCrmAssignRuleApi(row.id);
    ElMessage.success('已删除');
    await fetchList();
  } catch (e: any) {
    if (e !== 'cancel') {
      ElMessage.error(e?.message || '删除失败');
    }
  }
}

function matchSummary(row: CrmAssignRule) {
  const parts: string[] = [];
  if (row.match_source) parts.push(`来源=${row.match_source}`);
  if (row.match_contact_way_code) parts.push(`活码=${row.match_contact_way_code}`);
  if (row.match_lead_tag) parts.push(`标签=${row.match_lead_tag}`);
  return parts.length ? parts.join(' · ') : '不限（全部新客）';
}

onMounted(fetchList);
</script>

<template>
  <Page
    title="分配规则"
    description="新客按来源/活码/标签匹配后：指定人、轮询或进公海（数字越小越先匹配）"
  >
    <ElCard shadow="never">
      <div class="mb-4 flex gap-2">
        <ElButton type="primary" :icon="Plus" @click="openCreate">新建规则</ElButton>
        <ElButton @click="fetchList">刷新</ElButton>
      </div>

      <ElTable v-loading="loading" :data="list" stripe border>
        <ElTableColumn prop="priority" label="优先级" width="80" align="center" />
        <ElTableColumn prop="name" label="名称" min-width="120" />
        <ElTableColumn label="匹配条件" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">{{ matchSummary(row) }}</template>
        </ElTableColumn>
        <ElTableColumn label="策略" width="120" align="center">
          <template #default="{ row }">
            <ElTag size="small">
              {{ STRATEGY_LABEL[row.strategy as Strategy] || row.strategy }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="负责人数" width="90" align="center">
          <template #default="{ row }">
            {{ (row.assignee_user_ids || []).length }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="状态" width="80" align="center">
          <template #default="{ row }">
            <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
              {{ row.is_active ? '启用' : '停用' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="140" fixed="right">
          <template #default="{ row }">
            <ElButton link type="primary" size="small" @click="openEdit(row)">编辑</ElButton>
            <ElButton link type="danger" size="small" @click="handleDelete(row)">删除</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </ElCard>

    <ElDialog
      v-model="dialogVisible"
      :title="editingId ? '编辑分配规则' : '新建分配规则'"
      width="560px"
      destroy-on-close
    >
      <ElForm label-width="110px">
        <ElFormItem label="名称" required>
          <ElInput v-model="form.name" />
        </ElFormItem>
        <ElFormItem label="优先级">
          <ElInputNumber v-model="form.priority" :min="0" :max="9999" class="!w-full" />
        </ElFormItem>
        <ElFormItem label="匹配来源">
          <ElInput v-model="form.match_source" placeholder="空=不限；企微填 wecom" />
        </ElFormItem>
        <ElFormItem label="匹配活码编码">
          <ElInput v-model="form.match_contact_way_code" placeholder="空=不限" />
        </ElFormItem>
        <ElFormItem label="匹配线索标签">
          <ElInput v-model="form.match_lead_tag" placeholder="空=不限；对应活码 lead_tag" />
        </ElFormItem>
        <ElFormItem label="策略" required>
          <ElSelect v-model="form.strategy" style="width: 100%">
            <ElOption label="指定负责人" value="fixed" />
            <ElOption label="成员轮询" value="round_robin" />
            <ElOption label="直接进公海" value="to_public" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem
          v-if="form.strategy !== 'to_public'"
          label="负责人"
          required
        >
          <CrmUserSelect
            v-model="form.assignee_user_ids"
            multiple
            placeholder="选择系统用户"
          />
        </ElFormItem>
        <ElFormItem label="启用">
          <ElSwitch v-model="form.is_active" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="form.remark" type="textarea" :rows="2" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="handleSave">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
