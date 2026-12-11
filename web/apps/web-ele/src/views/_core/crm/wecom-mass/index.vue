<script lang="ts" setup>
import type { CrmWecomGroupChat, CrmWecomMassTask } from '#/api/core/crm';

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
  createCrmWecomMassTaskApi,
  deleteCrmWecomMassTaskApi,
  getCrmWecomGroupChatListApi,
  getCrmWecomMassTaskListApi,
  submitCrmWecomMassTaskApi,
} from '#/api/core/crm';

import CrmUserSelect from '../components/crm-user-select.vue';

defineOptions({ name: 'CrmWecomMassTask' });

const STATUS_LABEL: Record<string, string> = {
  draft: '草稿',
  submitted: '已提交',
  failed: '失败',
};

const list = ref<CrmWecomMassTask[]>([]);
const groups = ref<CrmWecomGroupChat[]>([]);
const loading = ref(false);
const dialogVisible = ref(false);
const saving = ref(false);

const form = reactive({
  name: '',
  chat_type: 'single' as 'single' | 'group',
  sender_userid: '' as string,
  text: '',
  link_title: '',
  link_url: '',
  link_picurl: '',
  link_desc: '',
  external_text: '',
  chat_id_list: [] as string[],
  submit: true,
});

function resetForm() {
  Object.assign(form, {
    name: '',
    chat_type: 'single',
    sender_userid: '',
    text: '',
    link_title: '',
    link_url: '',
    link_picurl: '',
    link_desc: '',
    external_text: '',
    chat_id_list: [],
    submit: true,
  });
}

function parseExternalIds(raw: string) {
  return raw
    .split(/[\s,，;；\n]+/)
    .map((x) => x.trim())
    .filter(Boolean);
}

async function fetchList() {
  try {
    loading.value = true;
    list.value = (await getCrmWecomMassTaskListApi()) || [];
  } catch {
    list.value = [];
    ElMessage.error('加载群发任务失败');
  } finally {
    loading.value = false;
  }
}

async function fetchGroups() {
  try {
    groups.value = (await getCrmWecomGroupChatListApi({ active_only: true })) || [];
  } catch {
    groups.value = [];
  }
}

function openCreate() {
  resetForm();
  dialogVisible.value = true;
}

async function handleSave() {
  if (!form.name.trim()) {
    ElMessage.warning('请填写任务名称');
    return;
  }
  if (!form.text.trim() && !form.link_url.trim()) {
    ElMessage.warning('请填写文本或链接');
    return;
  }
  const external = parseExternalIds(form.external_text);
  if (form.chat_type === 'single' && !external.length) {
    ElMessage.warning('请填写外部联系人 userid');
    return;
  }
  if (form.chat_type === 'group' && !form.chat_id_list.length) {
    ElMessage.warning('请选择客户群');
    return;
  }
  try {
    saving.value = true;
    await createCrmWecomMassTaskApi({
      name: form.name.trim(),
      chat_type: form.chat_type,
      sender_userid: (form.sender_userid || '').trim() || undefined,
      text: form.text.trim() || undefined,
      link_title: form.link_title.trim() || undefined,
      link_url: form.link_url.trim() || undefined,
      link_picurl: form.link_picurl.trim() || undefined,
      link_desc: form.link_desc.trim() || undefined,
      external_userids: form.chat_type === 'single' ? external : [],
      chat_id_list: form.chat_type === 'group' ? [...form.chat_id_list] : [],
      submit: form.submit,
    });
    ElMessage.success(form.submit ? '已提交企微群发' : '已保存草稿');
    dialogVisible.value = false;
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '保存失败');
  } finally {
    saving.value = false;
  }
}

async function handleSubmit(row: CrmWecomMassTask) {
  try {
    await submitCrmWecomMassTaskApi(row.id);
    ElMessage.success('已提交');
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '提交失败');
  }
}

async function handleDelete(row: CrmWecomMassTask) {
  try {
    await ElMessageBox.confirm(`确定删除「${row.name}」？`, '提示', { type: 'warning' });
    await deleteCrmWecomMassTaskApi(row.id);
    ElMessage.success('已删除');
    await fetchList();
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error(e?.message || '删除失败');
  }
}

onMounted(async () => {
  await Promise.all([fetchList(), fetchGroups()]);
});
</script>

<template>
  <Page title="群发助手" description="客户群发 / 客户群群发（企微 add_msg_template）">
    <ElCard shadow="never">
      <div class="mb-4 flex gap-2">
        <ElButton type="primary" :icon="Plus" @click="openCreate">新建群发</ElButton>
        <ElButton @click="fetchList">刷新</ElButton>
      </div>
      <ElTable v-loading="loading" :data="list" stripe border>
        <ElTableColumn prop="name" label="名称" min-width="120" />
        <ElTableColumn label="类型" width="110" align="center">
          <template #default="{ row }">
            {{ row.chat_type === 'group' ? '客户群' : '客户' }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="状态" width="90" align="center">
          <template #default="{ row }">
            <ElTag
              size="small"
              :type="
                row.status === 'submitted'
                  ? 'success'
                  : row.status === 'failed'
                    ? 'danger'
                    : 'info'
              "
            >
              {{ STATUS_LABEL[row.status || ''] || row.status }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="msgid" label="msgid" min-width="120" show-overflow-tooltip />
        <ElTableColumn label="摘要" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">{{ row.text || row.link_url || '-' }}</template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="160" fixed="right">
          <template #default="{ row }">
            <ElButton
              v-if="row.status !== 'submitted'"
              link
              type="primary"
              size="small"
              @click="handleSubmit(row)"
            >
              提交
            </ElButton>
            <ElButton link type="danger" size="small" @click="handleDelete(row)">删除</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </ElCard>

    <ElDialog v-model="dialogVisible" title="新建群发" width="560px" destroy-on-close>
      <ElForm label-width="110px">
        <ElFormItem label="名称" required>
          <ElInput v-model="form.name" />
        </ElFormItem>
        <ElFormItem label="类型" required>
          <ElSelect v-model="form.chat_type" style="width: 100%">
            <ElOption label="客户群发" value="single" />
            <ElOption label="客户群群发" value="group" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="执行员工">
          <CrmUserSelect
            v-model="form.sender_userid"
            value-field="wecom_userid"
            only-wecom-bound
            placeholder="可选；不填则由成员自行选择"
          />
        </ElFormItem>
        <ElFormItem v-if="form.chat_type === 'single'" label="外部联系人" required>
          <ElInput
            v-model="form.external_text"
            type="textarea"
            :rows="3"
            placeholder="external_userid，逗号或换行分隔"
          />
        </ElFormItem>
        <ElFormItem v-else label="客户群" required>
          <ElSelect
            v-model="form.chat_id_list"
            multiple
            filterable
            collapse-tags
            style="width: 100%"
          >
            <ElOption
              v-for="g in groups"
              :key="g.chat_id"
              :label="g.name || g.chat_id"
              :value="g.chat_id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="文本">
          <ElInput v-model="form.text" type="textarea" :rows="3" />
        </ElFormItem>
        <ElFormItem label="链接标题">
          <ElInput v-model="form.link_title" />
        </ElFormItem>
        <ElFormItem label="链接地址">
          <ElInput v-model="form.link_url" placeholder="https://" />
        </ElFormItem>
        <ElFormItem label="立即提交">
          <ElSwitch v-model="form.submit" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="handleSave">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
