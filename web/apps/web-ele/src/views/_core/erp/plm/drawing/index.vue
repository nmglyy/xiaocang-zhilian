<script lang="ts" setup>
import { computed, onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import {
  ElButton,
  ElDialog,
  ElForm,
  ElFormItem,
  ElImageViewer,
  ElInput,
  ElMessage,
  ElMessageBox,
  ElOption,
  ElSelect,
  ElTag,
  ElUpload,
} from 'element-plus';

import { getBomListApi } from '#/api/core/erp-manufacture';
import { getBusinessProjectsAllApi } from '#/api/core/erp-project';
import {
  getFileProxy,
  getFileStreamUrl,
  uploadFile,
} from '#/api/core/file';
import { getAllGoodsApi } from '#/api/core/goods';
import { requestClient } from '#/api/request';
import StepViewer from '#/components/plm/StepViewer.vue';
import { useZqTable } from '#/components/zq-table';

defineOptions({ name: 'PlmDrawing' });

interface DrawingDoc {
  id: string;
  doc_no: string;
  title: string;
  version: string;
  product_id: string;
  product_number?: string;
  product_name?: string;
  bom_id?: string;
  bom_number?: string;
  bom_version?: string;
  project_id?: string;
  project_code?: string;
  project_name?: string;
  file_id?: string;
  file_name?: string;
  status: string;
  status_display?: string;
  reject_reason?: string;
  remark?: string;
}

const IMAGE_EXTS = new Set(['png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'svg']);
const STEP_EXTS = new Set(['step', 'stp']);
const PDF_EXTS = new Set(['pdf']);

const visible = ref(false);
const uploading = ref(false);
const previewVisible = ref(false);
const previewTitle = ref('');
const previewKind = ref<'image' | 'pdf' | 'step' | 'other'>('other');
const previewUrl = ref('');
const previewObjectUrl = ref('');
const stepBuffer = ref<ArrayBuffer | null>(null);
const imageViewerVisible = ref(false);

const goodsOptions = ref<{ label: string; value: string }[]>([]);
const bomOptions = ref<{ label: string; value: string; product_id: string }[]>(
  [],
);
const projectOptions = ref<{ label: string; value: string }[]>([]);
const form = reactive({
  doc_no: '',
  title: '',
  version: '1.0',
  product_id: '',
  bom_id: '',
  project_id: '',
  file_id: '',
  file_name: '',
  remark: '',
});

function fileExt(name?: string) {
  if (!name) return '';
  const i = name.lastIndexOf('.');
  return i >= 0 ? name.slice(i + 1).toLowerCase() : '';
}

function detectKind(name?: string): 'image' | 'pdf' | 'step' | 'other' {
  const ext = fileExt(name);
  if (IMAGE_EXTS.has(ext)) return 'image';
  if (PDF_EXTS.has(ext)) return 'pdf';
  if (STEP_EXTS.has(ext)) return 'step';
  return 'other';
}

const formFileKind = computed(() => detectKind(form.file_name));

async function fetchList(params: any) {
  const list =
    (await requestClient.get<DrawingDoc[]>('/api/core/drawing', {
      params: { status: params.form?.status || undefined },
    })) || [];
  const q = (params.form?.keyword || '').trim().toLowerCase();
  const rows = q
    ? list.filter(
        (r) =>
          String(r.doc_no || '')
            .toLowerCase()
            .includes(q) ||
          String(r.title || '')
            .toLowerCase()
            .includes(q) ||
          String(r.product_number || '')
            .toLowerCase()
            .includes(q),
      )
    : list;
  return { items: rows, total: rows.length };
}

const [Grid, gridApi] = useZqTable({
  gridOptions: {
    columns: [
      { key: 'doc_no', title: '图号', width: 130 },
      { key: 'title', title: '标题', minWidth: 140 },
      { key: 'version', title: '版本', width: 80 },
      { key: 'product_number', title: '产品', width: 120 },
      {
        key: 'bom',
        title: '关联BOM',
        minWidth: 140,
        slots: { default: 'cell-bom' },
      },
      {
        key: 'project',
        title: '项目',
        minWidth: 120,
        slots: { default: 'cell-project' },
      },
      { key: 'file_name', title: '文件', minWidth: 140 },
      {
        key: 'status',
        title: '状态',
        width: 100,
        align: 'center',
        slots: { default: 'cell-status' },
      },
      {
        key: 'actions',
        title: '操作',
        width: 320,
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
      ajax: { query: fetchList },
    },
  },
  formOptions: {
    schema: [
      {
        fieldName: 'keyword',
        label: '关键字',
        component: 'Input',
        componentProps: { placeholder: '图号/标题/产品', clearable: true },
      },
      {
        fieldName: 'status',
        label: '状态',
        component: 'Select',
        componentProps: {
          clearable: true,
          options: [
            { label: '草稿', value: 'draft' },
            { label: '待审签', value: 'pending_review' },
            { label: '已发放', value: 'released' },
            { label: '已作废', value: 'obsolete' },
          ],
        },
      },
    ],
  },
});

function statusType(s: string) {
  if (s === 'released') return 'success';
  if (s === 'pending_review') return 'warning';
  if (s === 'obsolete') return 'info';
  return '';
}

function clearPreviewUrls() {
  if (previewObjectUrl.value) {
    URL.revokeObjectURL(previewObjectUrl.value);
    previewObjectUrl.value = '';
  }
  previewUrl.value = '';
  stepBuffer.value = null;
}

function openCreate() {
  Object.assign(form, {
    doc_no: '',
    title: '',
    version: '1.0',
    product_id: '',
    bom_id: '',
    project_id: '',
    file_id: '',
    file_name: '',
    remark: '',
  });
  visible.value = true;
}

async function handleUpload(options: any) {
  const file = options.file as File;
  if (!file) return;
  uploading.value = true;
  try {
    const res: any = await uploadFile(file, { source: 'plm-drawing' });
    const id = String(res?.id || res?.data?.id || '');
    const name = String(
      res?.name || res?.file_name || res?.data?.name || file.name || '',
    );
    if (!id) {
      ElMessage.error('上传成功但未返回文件 ID');
      return;
    }
    form.file_id = id;
    form.file_name = name;
    if (!form.title) form.title = name.replace(/\.[^.]+$/, '');
    ElMessage.success('文件已上传');
  } catch (e) {
    console.error(e);
    ElMessage.error('上传失败');
  } finally {
    uploading.value = false;
  }
}

function clearFile() {
  form.file_id = '';
  form.file_name = '';
}

async function openPreview(row: DrawingDoc) {
  if (!row.file_id) {
    ElMessage.warning('尚未挂接文件');
    return;
  }
  clearPreviewUrls();
  previewTitle.value = `${row.doc_no} · ${row.file_name || row.title}`;
  const kind = detectKind(row.file_name);
  previewKind.value = kind;
  previewVisible.value = true;

  if (kind === 'image') {
    previewUrl.value = getFileStreamUrl(row.file_id);
    imageViewerVisible.value = true;
    return;
  }

  if (kind === 'pdf') {
    previewUrl.value = getFileStreamUrl(row.file_id);
    return;
  }

  if (kind === 'step') {
    try {
      const blob: any = await getFileProxy(row.file_id);
      const ab =
        blob instanceof ArrayBuffer
          ? blob
          : await (blob as Blob).arrayBuffer();
      stepBuffer.value = ab;
    } catch (e) {
      console.error(e);
      ElMessage.error('加载 STEP 失败');
      previewVisible.value = false;
    }
    return;
  }

  ElMessage.info('该格式暂不支持在线预览，请下载后用本地软件打开（如 DWG）');
  previewVisible.value = false;
  window.open(getFileStreamUrl(row.file_id), '_blank');
}

async function submit() {
  if (!form.title || !form.product_id) {
    ElMessage.warning('请填写标题并选择产品');
    return;
  }
  await requestClient.post('/api/core/drawing', {
    ...form,
    bom_id: form.bom_id || undefined,
    project_id: form.project_id || undefined,
    file_id: form.file_id || undefined,
    file_name: form.file_name || undefined,
    remark: form.remark || undefined,
    doc_no: form.doc_no || undefined,
  });
  ElMessage.success('已创建');
  visible.value = false;
  gridApi.reload();
}

async function submitReview(row: DrawingDoc) {
  await requestClient.post(`/api/core/drawing/${row.id}/submit`);
  ElMessage.success('已提交审签');
  gridApi.reload();
}

async function approveRow(row: DrawingDoc) {
  await requestClient.post(`/api/core/drawing/${row.id}/approve`);
  ElMessage.success('已审签发放');
  gridApi.reload();
}

async function rejectRow(row: DrawingDoc) {
  const { value } = await ElMessageBox.prompt('驳回原因（可选）', '驳回审签', {
    confirmButtonText: '驳回',
    cancelButtonText: '取消',
    inputPlaceholder: '原因',
  }).catch(() => ({ value: null }));
  if (value === null) return;
  await requestClient.post(`/api/core/drawing/${row.id}/reject`, {
    reason: value || undefined,
  });
  ElMessage.success('已驳回');
  gridApi.reload();
}

async function obsoleteRow(row: DrawingDoc) {
  await requestClient.post(`/api/core/drawing/${row.id}/obsolete`);
  ElMessage.success('已作废');
  gridApi.reload();
}

function onPreviewClose() {
  previewVisible.value = false;
  imageViewerVisible.value = false;
  clearPreviewUrls();
}

onMounted(async () => {
  const goods = (await getAllGoodsApi()) || [];
  goodsOptions.value = goods.map((g: any) => ({
    label: `${g.number} ${g.name}`,
    value: g.id,
  }));
  const boms = (await getBomListApi()) || [];
  bomOptions.value = (boms as any[]).map((b) => ({
    label: `${b.number} v${b.version}`,
    value: b.id,
    product_id: b.product_id,
  }));
  const projects = (await getBusinessProjectsAllApi().catch(() => [])) || [];
  projectOptions.value = (projects as any[]).map((p) => ({
    label: `${p.code || ''} ${p.name || ''}`.trim(),
    value: p.id,
  }));
});
</script>

<template>
  <Page
    title="图纸文档"
    description="支持上传 STEP/PDF/图片；STEP 可在线 3D 预览，DWG 请下载本地打开"
  >
    <template #extra>
      <ElButton type="primary" :icon="Plus" @click="openCreate">新建</ElButton>
    </template>
    <Grid>
      <template #cell-bom="{ row }">
        <span v-if="row.bom_number">{{ row.bom_number }} v{{ row.bom_version }}</span>
        <span v-else class="text-muted">—</span>
      </template>
      <template #cell-project="{ row }">
        <span v-if="row.project_name">{{ row.project_code }} {{ row.project_name }}</span>
        <span v-else class="text-muted">—</span>
      </template>
      <template #cell-status="{ row }">
        <ElTag :type="statusType(row.status)" size="small">
          {{ row.status_display || row.status }}
        </ElTag>
      </template>
      <template #cell-actions="{ row }">
        <ElButton
          v-if="row.file_id"
          link
          type="primary"
          @click="openPreview(row)"
        >
          预览
        </ElButton>
        <ElButton
          v-if="row.status === 'draft'"
          link
          type="primary"
          @click="submitReview(row)"
        >
          提交审签
        </ElButton>
        <ElButton
          v-if="row.status === 'pending_review'"
          link
          type="success"
          @click="approveRow(row)"
        >
          发放
        </ElButton>
        <ElButton
          v-if="row.status === 'pending_review'"
          link
          type="warning"
          @click="rejectRow(row)"
        >
          驳回
        </ElButton>
        <ElButton
          v-if="row.status !== 'obsolete'"
          link
          type="danger"
          @click="obsoleteRow(row)"
        >
          作废
        </ElButton>
      </template>
    </Grid>

    <ElDialog v-model="visible" title="新建图纸文档" width="560px" destroy-on-close>
      <ElForm label-width="90px">
        <ElFormItem label="图号">
          <ElInput v-model="form.doc_no" placeholder="空则自动编号" />
        </ElFormItem>
        <ElFormItem label="标题" required>
          <ElInput v-model="form.title" />
        </ElFormItem>
        <ElFormItem label="版本">
          <ElInput v-model="form.version" />
        </ElFormItem>
        <ElFormItem label="产品" required>
          <ElSelect
            v-model="form.product_id"
            filterable
            class="w-full"
            placeholder="选择产成品"
          >
            <ElOption
              v-for="g in goodsOptions"
              :key="g.value"
              :label="g.label"
              :value="g.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="关联BOM">
          <ElSelect
            v-model="form.bom_id"
            filterable
            clearable
            class="w-full"
            placeholder="可选"
          >
            <ElOption
              v-for="b in bomOptions.filter(
                (x) => !form.product_id || x.product_id === form.product_id,
              )"
              :key="b.value"
              :label="b.label"
              :value="b.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="研发项目">
          <ElSelect
            v-model="form.project_id"
            filterable
            clearable
            class="w-full"
            placeholder="可选，挂业务项目"
          >
            <ElOption
              v-for="p in projectOptions"
              :key="p.value"
              :label="p.label"
              :value="p.value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="图纸文件">
          <div class="upload-box">
            <ElUpload
              :show-file-list="false"
              :http-request="handleUpload"
              accept=".step,.stp,.pdf,.png,.jpg,.jpeg,.gif,.webp,.dwg,.dxf"
              :disabled="uploading"
            >
              <ElButton :loading="uploading" type="primary" plain>
                {{ uploading ? '上传中…' : '选择并上传' }}
              </ElButton>
            </ElUpload>
            <div v-if="form.file_id" class="file-meta">
              <span>{{ form.file_name || form.file_id }}</span>
              <ElTag size="small" class="ml">{{ formFileKind }}</ElTag>
              <ElButton link type="danger" @click="clearFile">清除</ElButton>
            </div>
            <div class="hint">
              推荐 STEP（在线 3D）/ PDF / 图片；DWG 可存档下载，暂不在线看图
            </div>
          </div>
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="form.remark" type="textarea" :rows="2" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="visible = false">取消</ElButton>
        <ElButton type="primary" @click="submit">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="previewVisible"
      :title="previewTitle"
      width="860px"
      top="5vh"
      destroy-on-close
      @closed="onPreviewClose"
    >
      <StepViewer v-if="previewKind === 'step'" :buffer="stepBuffer" height="520px" />
      <iframe
        v-else-if="previewKind === 'pdf' && previewUrl"
        class="pdf-frame"
        :src="previewUrl"
        title="pdf-preview"
      />
      <div v-else-if="previewKind === 'image'" class="text-muted">
        图片已在查看器中打开
      </div>
      <div v-else class="text-muted">不支持该格式在线预览</div>
    </ElDialog>

    <ElImageViewer
      v-if="imageViewerVisible && previewUrl"
      :url-list="[previewUrl]"
      @close="imageViewerVisible = false"
    />
  </Page>
</template>

<style scoped>
.w-full {
  width: 100%;
}
.text-muted {
  color: var(--el-text-color-secondary);
}
.upload-box {
  width: 100%;
}
.file-meta {
  margin-top: 8px;
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.hint {
  margin-top: 6px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.ml {
  margin-left: 4px;
}
.pdf-frame {
  width: 100%;
  height: 70vh;
  border: 1px solid var(--el-border-color);
  border-radius: 6px;
}
</style>
