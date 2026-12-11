<script lang="ts" setup>
import type { CrmWecomGroupChat, CrmWecomGroupJoinWay } from '#/api/core/crm';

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
  createCrmWecomGroupJoinWayApi,
  deleteCrmWecomGroupJoinWayApi,
  getCrmWecomGroupChatListApi,
  getCrmWecomGroupJoinWayListApi,
  syncCrmWecomGroupJoinWayApi,
  updateCrmWecomGroupJoinWayApi,
} from '#/api/core/crm';

defineOptions({ name: 'CrmWecomGroupJoinWay' });

const list = ref<CrmWecomGroupJoinWay[]>([]);
const groups = ref<CrmWecomGroupChat[]>([]);
const loading = ref(false);
const dialogVisible = ref(false);
const saving = ref(false);
const editingId = ref('');

const form = reactive({
  name: '',
  state: '',
  scene: 2,
  chat_id_list: [] as string[],
  auto_create_room: false,
  room_base_name: '',
  room_base_id: 1,
  wecom_remark: '',
  is_active: true,
  remark: '',
  sync_wecom: true,
});

function resetForm() {
  Object.assign(form, {
    name: '',
    state: '',
    scene: 2,
    chat_id_list: [],
    auto_create_room: false,
    room_base_name: '',
    room_base_id: 1,
    wecom_remark: '',
    is_active: true,
    remark: '',
    sync_wecom: true,
  });
}

async function fetchGroups() {
  try {
    groups.value = (await getCrmWecomGroupChatListApi({ active_only: true })) || [];
  } catch {
    groups.value = [];
  }
}

async function fetchList() {
  try {
    loading.value = true;
    list.value = (await getCrmWecomGroupJoinWayListApi()) || [];
  } catch {
    list.value = [];
    ElMessage.error('加载群活码失败');
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  editingId.value = '';
  resetForm();
  dialogVisible.value = true;
}

function openEdit(row: CrmWecomGroupJoinWay) {
  editingId.value = row.id;
  Object.assign(form, {
    name: row.name,
    state: row.state || '',
    scene: row.scene === 1 ? 1 : 2,
    chat_id_list: [...(row.chat_id_list || [])],
    auto_create_room: !!row.auto_create_room,
    room_base_name: row.room_base_name || '',
    room_base_id: row.room_base_id || 1,
    wecom_remark: row.wecom_remark || '',
    is_active: row.is_active !== false,
    remark: row.remark || '',
    sync_wecom: true,
  });
  dialogVisible.value = true;
}

function buildPayload() {
  return {
    name: form.name.trim(),
    state: form.state.trim() || undefined,
    scene: form.scene,
    chat_id_list: [...form.chat_id_list],
    auto_create_room: form.auto_create_room,
    room_base_name: form.room_base_name.trim() || undefined,
    room_base_id: form.room_base_id,
    wecom_remark: form.wecom_remark.trim() || undefined,
    is_active: form.is_active,
    remark: form.remark.trim() || undefined,
    sync_wecom: form.sync_wecom,
  };
}

async function handleSave() {
  if (!form.name.trim()) {
    ElMessage.warning('请填写名称');
    return;
  }
  if (!form.chat_id_list.length) {
    ElMessage.warning('请至少选择 1 个客户群');
    return;
  }
  try {
    saving.value = true;
    const payload = buildPayload();
    if (editingId.value) {
      await updateCrmWecomGroupJoinWayApi(editingId.value, payload);
    } else {
      await createCrmWecomGroupJoinWayApi(payload);
    }
    ElMessage.success(form.sync_wecom ? '已保存并同步企微' : '已保存');
    dialogVisible.value = false;
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '保存失败');
  } finally {
    saving.value = false;
  }
}

async function handleSync(row: CrmWecomGroupJoinWay) {
  try {
    await syncCrmWecomGroupJoinWayApi(row.id);
    ElMessage.success('已同步');
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '同步失败');
  }
}

async function handleDelete(row: CrmWecomGroupJoinWay) {
  try {
    await ElMessageBox.confirm(`确定删除群活码「${row.name}」？`, '提示', {
      type: 'warning',
    });
    await deleteCrmWecomGroupJoinWayApi(row.id);
    ElMessage.success('已删除');
    await fetchList();
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error(e?.message || '删除失败');
  }
}

function groupName(chatId: string) {
  const g = groups.value.find((x) => x.chat_id === chatId);
  return g?.name || chatId;
}

onMounted(async () => {
  await Promise.all([fetchGroups(), fetchList()]);
});
</script>

<template>
  <Page title="群活码" description="配置客户群入群二维码；需先同步客户群">
    <ElCard shadow="never">
      <div class="mb-4 flex gap-2">
        <ElButton type="primary" :icon="Plus" @click="openCreate">新建群活码</ElButton>
        <ElButton @click="fetchList">刷新</ElButton>
      </div>

      <ElTable v-loading="loading" :data="list" stripe border>
        <ElTableColumn prop="name" label="名称" min-width="120" />
        <ElTableColumn prop="state" label="State" width="120" show-overflow-tooltip />
        <ElTableColumn label="客户群" min-width="180">
          <template #default="{ row }">
            <div class="flex flex-wrap gap-1">
              <ElTag
                v-for="cid in row.chat_id_list || []"
                :key="cid"
                size="small"
                type="info"
              >
                {{ groupName(cid) }}
              </ElTag>
            </div>
          </template>
        </ElTableColumn>
        <ElTableColumn label="二维码" width="90" align="center">
          <template #default="{ row }">
            <a
              v-if="row.qr_code"
              :href="row.qr_code"
              target="_blank"
              rel="noopener"
              class="text-primary"
            >
              打开
            </a>
            <span v-else class="text-gray-400">-</span>
          </template>
        </ElTableColumn>
        <ElTableColumn label="状态" width="80" align="center">
          <template #default="{ row }">
            <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
              {{ row.is_active ? '启用' : '停用' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <ElButton link type="primary" size="small" @click="openEdit(row)">编辑</ElButton>
            <ElButton link type="primary" size="small" @click="handleSync(row)">同步</ElButton>
            <ElButton link type="danger" size="small" @click="handleDelete(row)">删除</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </ElCard>

    <ElDialog
      v-model="dialogVisible"
      :title="editingId ? '编辑群活码' : '新建群活码'"
      width="560px"
      destroy-on-close
    >
      <ElForm label-width="120px">
        <ElFormItem label="名称" required>
          <ElInput v-model="form.name" />
        </ElFormItem>
        <ElFormItem label="渠道 State">
          <ElInput v-model="form.state" placeholder="空则用名称；须唯一" />
        </ElFormItem>
        <ElFormItem label="客户群" required>
          <ElSelect
            v-model="form.chat_id_list"
            multiple
            filterable
            collapse-tags
            collapse-tags-tooltip
            placeholder="最多 5 个"
            style="width: 100%"
          >
            <ElOption
              v-for="g in groups"
              :key="g.chat_id"
              :label="`${g.name || g.chat_id}（${g.member_count ?? 0}人）`"
              :value="g.chat_id"
              :disabled="
                form.chat_id_list.length >= 5 && !form.chat_id_list.includes(g.chat_id)
              "
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="群满自动建群">
          <ElSwitch v-model="form.auto_create_room" />
        </ElFormItem>
        <template v-if="form.auto_create_room">
          <ElFormItem label="建群名前缀">
            <ElInput v-model="form.room_base_name" placeholder="如：VIP客户群" />
          </ElFormItem>
          <ElFormItem label="起始序号">
            <ElInputNumber v-model="form.room_base_id" :min="1" class="!w-full" />
          </ElFormItem>
        </template>
        <ElFormItem label="企微备注">
          <ElInput v-model="form.wecom_remark" maxlength="30" show-word-limit />
        </ElFormItem>
        <ElFormItem label="本地备注">
          <ElInput v-model="form.remark" type="textarea" :rows="2" />
        </ElFormItem>
        <ElFormItem label="启用">
          <ElSwitch v-model="form.is_active" />
        </ElFormItem>
        <ElFormItem label="同步企微">
          <ElSwitch v-model="form.sync_wecom" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="handleSave">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
