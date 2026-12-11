<script lang="ts" setup>
import type { CrmWecomMaterial } from '#/api/core/crm';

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
  createCrmWecomMaterialApi,
  deleteCrmWecomMaterialApi,
  getCrmWecomMaterialListApi,
  updateCrmWecomMaterialApi,
} from '#/api/core/crm';

defineOptions({ name: 'CrmWecomMaterial' });

type MsgType = 'text' | 'link' | 'image';

const TYPE_LABEL: Record<MsgType, string> = {
  text: '文本',
  link: '链接',
  image: '图片',
};

const TYPE_TAG: Record<MsgType, 'info' | 'warning' | 'success'> = {
  text: 'info',
  link: 'warning',
  image: 'success',
};

const list = ref<CrmWecomMaterial[]>([]);
const loading = ref(false);
const dialogVisible = ref(false);
const saving = ref(false);
const editingId = ref('');

const form = reactive({
  name: '',
  msg_type: 'text' as MsgType,
  text: '',
  link_title: '',
  link_url: '',
  link_picurl: '',
  link_desc: '',
  image_url: '',
  is_active: true,
  remark: '',
});

function asMsgType(v: string | undefined | null): MsgType {
  if (v === 'link' || v === 'image') return v;
  return 'text';
}

function resetForm() {
  Object.assign(form, {
    name: '',
    msg_type: 'text',
    text: '',
    link_title: '',
    link_url: '',
    link_picurl: '',
    link_desc: '',
    image_url: '',
    is_active: true,
    remark: '',
  });
}

async function fetchList() {
  try {
    loading.value = true;
    list.value = (await getCrmWecomMaterialListApi()) || [];
  } catch {
    list.value = [];
    ElMessage.error('加载素材失败');
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  editingId.value = '';
  resetForm();
  dialogVisible.value = true;
}

function openEdit(row: CrmWecomMaterial) {
  editingId.value = row.id;
  Object.assign(form, {
    name: row.name,
    msg_type: asMsgType(row.msg_type),
    text: row.text || '',
    link_title: row.link_title || '',
    link_url: row.link_url || '',
    link_picurl: row.link_picurl || '',
    link_desc: row.link_desc || '',
    image_url: row.image_url || '',
    is_active: row.is_active !== false,
    remark: row.remark || '',
  });
  dialogVisible.value = true;
}

function buildPayload() {
  return {
    name: form.name.trim(),
    msg_type: form.msg_type,
    text: form.text.trim(),
    link_title: form.link_title.trim() || undefined,
    link_url: form.link_url.trim() || undefined,
    link_picurl: form.link_picurl.trim() || undefined,
    link_desc: form.link_desc.trim() || undefined,
    image_url: form.image_url.trim() || undefined,
    is_active: form.is_active,
    remark: form.remark.trim() || undefined,
  };
}

async function handleSave() {
  if (!form.name.trim()) {
    ElMessage.warning('请填写素材名称');
    return;
  }
  if (form.msg_type === 'text' && !form.text.trim()) {
    ElMessage.warning('请填写文本内容');
    return;
  }
  if (form.msg_type === 'link' && !form.link_url.trim()) {
    ElMessage.warning('请填写链接地址');
    return;
  }
  if (form.msg_type === 'image' && !form.image_url.trim()) {
    ElMessage.warning('请填写图片地址');
    return;
  }
  try {
    saving.value = true;
    const payload = buildPayload();
    if (editingId.value) {
      await updateCrmWecomMaterialApi(editingId.value, payload);
    } else {
      await createCrmWecomMaterialApi(payload);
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

async function handleDelete(row: CrmWecomMaterial) {
  try {
    await ElMessageBox.confirm(`确定删除素材「${row.name}」？`, '提示', {
      type: 'warning',
    });
    await deleteCrmWecomMaterialApi(row.id);
    ElMessage.success('已删除');
    await fetchList();
  } catch (e: any) {
    if (e !== 'cancel') {
      ElMessage.error(e?.message || '删除失败');
    }
  }
}

function summaryOf(row: CrmWecomMaterial) {
  const t = asMsgType(row.msg_type);
  if (t === 'link') return row.link_title || row.link_url || '-';
  if (t === 'image') return row.image_url || '-';
  return row.text || '-';
}

onMounted(fetchList);
</script>

<template>
  <Page
    title="企微素材"
    description="文本 / 链接 / 图片素材，可在活码欢迎语中引用"
  >
    <ElCard shadow="never">
      <div class="mb-4 flex gap-2">
        <ElButton type="primary" :icon="Plus" @click="openCreate">新建素材</ElButton>
        <ElButton @click="fetchList">刷新</ElButton>
      </div>

      <ElTable v-loading="loading" :data="list" stripe border>
        <ElTableColumn prop="name" label="名称" min-width="140" />
        <ElTableColumn label="类型" width="90" align="center">
          <template #default="{ row }">
            <ElTag size="small" :type="TYPE_TAG[asMsgType(row.msg_type)]">
              {{ TYPE_LABEL[asMsgType(row.msg_type)] }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="内容摘要" min-width="220" show-overflow-tooltip>
          <template #default="{ row }">
            {{ summaryOf(row) }}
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
      :title="editingId ? '编辑素材' : '新建素材'"
      width="560px"
      destroy-on-close
    >
      <ElForm label-width="100px">
        <ElFormItem label="名称" required>
          <ElInput v-model="form.name" />
        </ElFormItem>
        <ElFormItem label="类型" required>
          <ElSelect v-model="form.msg_type" style="width: 100%">
            <ElOption label="文本" value="text" />
            <ElOption label="链接" value="link" />
            <ElOption label="图片" value="image" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem v-if="form.msg_type === 'text'" label="文本内容" required>
          <ElInput v-model="form.text" type="textarea" :rows="4" />
        </ElFormItem>
        <template v-else-if="form.msg_type === 'link'">
          <ElFormItem label="链接标题">
            <ElInput v-model="form.link_title" />
          </ElFormItem>
          <ElFormItem label="链接地址" required>
            <ElInput v-model="form.link_url" placeholder="https://" />
          </ElFormItem>
          <ElFormItem label="封面图">
            <ElInput v-model="form.link_picurl" placeholder="可选图片 URL" />
          </ElFormItem>
          <ElFormItem label="描述">
            <ElInput v-model="form.link_desc" />
          </ElFormItem>
          <ElFormItem label="附带文本">
            <ElInput
              v-model="form.text"
              type="textarea"
              :rows="2"
              placeholder="可选，与链接一并发送"
            />
          </ElFormItem>
        </template>
        <template v-else>
          <ElFormItem label="图片地址" required>
            <ElInput
              v-model="form.image_url"
              placeholder="公网可访问的图片 URL（jpg/png，≤2MB）"
            />
          </ElFormItem>
          <ElFormItem label="附带文本">
            <ElInput
              v-model="form.text"
              type="textarea"
              :rows="2"
              placeholder="可选，与图片一并发送"
            />
          </ElFormItem>
        </template>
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
