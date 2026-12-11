<script lang="ts" setup>
import type { CrmWecomCorpTag } from '#/api/core/crm';

import { onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  compensateCrmWecomTagsApi,
  getCrmWecomCorpTagListApi,
  pullCrmWecomCorpTagsApi,
  updateCrmWecomCorpTagApi,
} from '#/api/core/crm';

defineOptions({ name: 'CrmWecomCorpTag' });

const list = ref<CrmWecomCorpTag[]>([]);
const loading = ref(false);
const pulling = ref(false);
const compensating = ref(false);
const dialogVisible = ref(false);
const saving = ref(false);
const editing = ref<CrmWecomCorpTag | null>(null);
const localName = ref('');
const isActive = ref(true);
const remark = ref('');

async function fetchList() {
  try {
    loading.value = true;
    list.value = (await getCrmWecomCorpTagListApi()) || [];
  } catch {
    list.value = [];
    ElMessage.error('加载标签失败');
  } finally {
    loading.value = false;
  }
}

async function handlePull() {
  try {
    pulling.value = true;
    const res = await pullCrmWecomCorpTagsApi();
    ElMessage.success(
      `拉取完成：新增 ${res?.created ?? 0}，更新 ${res?.updated ?? 0}，停用 ${res?.deactivated ?? 0}`,
    );
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '拉取失败（请检查 CorpId/CorpSecret 与客户联系权限）');
  } finally {
    pulling.value = false;
  }
}

async function handleCompensate() {
  try {
    compensating.value = true;
    const res: any = await compensateCrmWecomTagsApi({
      mode: 'merge_add',
      limit: 200,
      stale_hours: 24,
      only_stale: true,
    });
    const data = res?.data || res;
    ElMessage.success(
      `补偿完成：扫描 ${data?.scanned ?? 0}，变更 ${data?.changed ?? 0}，跳过 ${data?.skipped ?? 0}，失败 ${data?.failed ?? 0}`,
    );
  } catch (e: any) {
    ElMessage.error(e?.message || '补偿失败（需管理员）');
  } finally {
    compensating.value = false;
  }
}

function openEdit(row: CrmWecomCorpTag) {
  editing.value = row;
  localName.value = row.local_name || row.wecom_tag_name;
  isActive.value = row.is_active !== false;
  remark.value = row.remark || '';
  dialogVisible.value = true;
}

async function handleSave() {
  if (!editing.value) return;
  if (!localName.value.trim()) {
    ElMessage.warning('请填写本地标签名');
    return;
  }
  try {
    saving.value = true;
    await updateCrmWecomCorpTagApi(editing.value.id, {
      local_name: localName.value.trim(),
      is_active: isActive.value,
      remark: remark.value.trim() || undefined,
    });
    ElMessage.success('已保存映射');
    dialogVisible.value = false;
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '保存失败');
  } finally {
    saving.value = false;
  }
}

function formatTime(val?: string | null) {
  if (!val) return '-';
  return String(val).replace('T', ' ').slice(0, 16);
}

onMounted(fetchList);
</script>

<template>
  <Page
    title="企微标签"
    description="拉取企业客户标签并做本地映射；可补偿同步客户身上的企微标签到 CRM（rule/channel 来源受保护）"
  >
    <ElCard shadow="never">
      <div class="mb-4 flex flex-wrap gap-2">
        <ElButton type="primary" :loading="pulling" @click="handlePull">从企微拉取</ElButton>
        <ElButton type="warning" :loading="compensating" @click="handleCompensate">
          补偿同步客户标签
        </ElButton>
        <ElButton @click="fetchList">刷新</ElButton>
      </div>

      <ElTable v-loading="loading" :data="list" stripe border>
        <ElTableColumn prop="wecom_group_name" label="标签组" min-width="120" />
        <ElTableColumn prop="wecom_tag_name" label="企微标签" min-width="120" />
        <ElTableColumn prop="local_name" label="本地标签名" min-width="120" />
        <ElTableColumn label="状态" width="80" align="center">
          <template #default="{ row }">
            <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
              {{ row.is_active ? '启用' : '停用' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="最近拉取" width="150">
          <template #default="{ row }">
            {{ formatTime(row.last_synced_at) }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <ElButton link type="primary" size="small" @click="openEdit(row)">映射</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </ElCard>

    <ElDialog v-model="dialogVisible" title="编辑本地映射" width="480px" destroy-on-close>
      <ElForm label-width="110px">
        <ElFormItem label="企微标签">
          <span>{{ editing?.wecom_group_name }} / {{ editing?.wecom_tag_name }}</span>
        </ElFormItem>
        <ElFormItem label="本地标签名" required>
          <ElInput v-model="localName" placeholder="写入客户档案 tags 的名称" />
        </ElFormItem>
        <ElFormItem label="启用">
          <ElSwitch v-model="isActive" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="remark" type="textarea" :rows="2" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="handleSave">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
