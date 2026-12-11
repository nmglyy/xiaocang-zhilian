<script lang="ts" setup>
import type { CrmWecomMomentTask } from '#/api/core/crm';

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
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  createCrmWecomMomentTaskApi,
  deleteCrmWecomMomentTaskApi,
  getCrmWecomMomentTaskListApi,
  submitCrmWecomMomentTaskApi,
} from '#/api/core/crm';

import CrmUserSelect from '../components/crm-user-select.vue';

defineOptions({ name: 'CrmWecomMomentTask' });

const STATUS_LABEL: Record<string, string> = {
  draft: '草稿',
  submitted: '已提交',
  failed: '失败',
};

const list = ref<CrmWecomMomentTask[]>([]);
const loading = ref(false);
const dialogVisible = ref(false);
const saving = ref(false);

const form = reactive({
  name: '',
  text: '',
  link_title: '',
  link_url: '',
  sender_userids: [] as string[],
  submit: true,
});

function resetForm() {
  Object.assign(form, {
    name: '',
    text: '',
    link_title: '',
    link_url: '',
    sender_userids: [],
    submit: true,
  });
}

async function fetchList() {
  try {
    loading.value = true;
    list.value = (await getCrmWecomMomentTaskListApi()) || [];
  } catch {
    list.value = [];
    ElMessage.error('加载朋友圈任务失败');
  } finally {
    loading.value = false;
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
    ElMessage.warning('请填写文案或链接');
    return;
  }
  if (!form.sender_userids.length) {
    ElMessage.warning('请选择发表员工');
    return;
  }
  try {
    saving.value = true;
    await createCrmWecomMomentTaskApi({
      name: form.name.trim(),
      text: form.text.trim() || undefined,
      link_title: form.link_title.trim() || undefined,
      link_url: form.link_url.trim() || undefined,
      sender_userids: [...form.sender_userids],
      submit: form.submit,
    });
    ElMessage.success(form.submit ? '已提交朋友圈任务' : '已保存草稿');
    dialogVisible.value = false;
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '保存失败');
  } finally {
    saving.value = false;
  }
}

async function handleSubmit(row: CrmWecomMomentTask) {
  try {
    await submitCrmWecomMomentTaskApi(row.id);
    ElMessage.success('已提交');
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '提交失败');
  }
}

async function handleDelete(row: CrmWecomMomentTask) {
  try {
    await ElMessageBox.confirm(`确定删除「${row.name}」？`, '提示', { type: 'warning' });
    await deleteCrmWecomMomentTaskApi(row.id);
    ElMessage.success('已删除');
    await fetchList();
  } catch (e: any) {
    if (e !== 'cancel') ElMessage.error(e?.message || '删除失败');
  }
}

onMounted(fetchList);
</script>

<template>
  <Page title="朋友圈任务" description="下发企微客户朋友圈内容给员工发表（add_moment_task）">
    <ElCard shadow="never">
      <div class="mb-4 flex gap-2">
        <ElButton type="primary" :icon="Plus" @click="openCreate">新建任务</ElButton>
        <ElButton @click="fetchList">刷新</ElButton>
      </div>
      <ElTable v-loading="loading" :data="list" stripe border>
        <ElTableColumn prop="name" label="名称" min-width="120" />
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
        <ElTableColumn prop="jobid" label="jobid" min-width="120" show-overflow-tooltip />
        <ElTableColumn label="文案" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">{{ row.text || row.link_url || '-' }}</template>
        </ElTableColumn>
        <ElTableColumn label="员工数" width="80" align="center">
          <template #default="{ row }">{{ (row.sender_userids || []).length }}</template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="150" fixed="right">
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

    <ElDialog v-model="dialogVisible" title="新建朋友圈任务" width="560px" destroy-on-close>
      <ElForm label-width="100px">
        <ElFormItem label="名称" required>
          <ElInput v-model="form.name" />
        </ElFormItem>
        <ElFormItem label="发表员工" required>
          <CrmUserSelect
            v-model="form.sender_userids"
            multiple
            value-field="wecom_userid"
            only-wecom-bound
            placeholder="选择企微员工"
          />
        </ElFormItem>
        <ElFormItem label="文案">
          <ElInput v-model="form.text" type="textarea" :rows="4" />
        </ElFormItem>
        <ElFormItem label="链接标题">
          <ElInput v-model="form.link_title" />
        </ElFormItem>
        <ElFormItem label="链接地址">
          <ElInput v-model="form.link_url" placeholder="可选；将拼入文案发送" />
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
