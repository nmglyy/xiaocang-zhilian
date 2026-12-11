<script lang="ts" setup>
import type {
  AccountSubject,
  Voucher,
  VoucherAttachment,
  VoucherEntry,
} from '#/api/core/erp-ledger';

import { computed, onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus, Refresh } from '@vben/icons';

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
  ElTable,
  ElTableColumn,
  ElTag,
  ElUpload,
} from 'element-plus';

import { getDeptTreeApi } from '#/api/core/dept';
import { getAllClientApi, getAllSupplierApi } from '#/api/core/erp-base';
import { uploadFile } from '#/api/core/file';
import {
  addVoucherAttachmentApi,
  approveLedgerVoucherApi,
  copyLedgerVoucherApi,
  createLedgerVoucherApi,
  deleteVoucherAttachmentApi,
  exportLedgerVouchersApi,
  getAllLedgerSubjectsApi,
  getLedgerVoucherDetailApi,
  getLedgerVoucherPrintApi,
  getLedgerVouchersApi,
  getNextVoucherNumberApi,
  getVoucherAttachmentsApi,
  importLedgerVouchersApi,
  postLedgerVoucherApi,
  redReverseLedgerVoucherApi,
  renumberLedgerVouchersApi,
  unapproveLedgerVoucherApi,
  unpostLedgerVoucherApi,
  updateLedgerVoucherApi,
  voidLedgerVoucherApi,
} from '#/api/core/erp-ledger';
import {
  getBusinessProjectsAllApi,
  mapBusinessProjectsToSelectOptions,
} from '#/api/core/erp-project';

defineOptions({ name: 'ErpLedgerVouchers' });

type EntryRow = {
  subject_id: string;
  summary: string;
  debit_amount: number;
  credit_amount: number;
  aux_customer_id: string;
  aux_customer_name: string;
  aux_supplier_id: string;
  aux_supplier_name: string;
  aux_dept_id: string;
  aux_dept_name: string;
  aux_project_id: string;
  aux_project_name: string;
};

function emptyEntry(): EntryRow {
  return {
    subject_id: '',
    summary: '',
    debit_amount: 0,
    credit_amount: 0,
    aux_customer_id: '',
    aux_customer_name: '',
    aux_supplier_id: '',
    aux_supplier_name: '',
    aux_dept_id: '',
    aux_dept_name: '',
    aux_project_id: '',
    aux_project_name: '',
  };
}

const STATUS_OPTIONS = [
  { label: '草稿', value: 'draft' },
  { label: '已审核', value: 'approved' },
  { label: '已过账', value: 'posted' },
  { label: '已作废', value: 'void' },
];

const SOURCE_OPTIONS = [
  { label: '手工', value: 'manual' },
  { label: '收款单', value: 'receipt' },
  { label: '付款单', value: 'payment' },
  { label: '其他收支', value: 'charge' },
  { label: '采购入库', value: 'purchase_in' },
  { label: '销售出库', value: 'sales_out' },
];

const loading = ref(false);
const rows = ref<Voucher[]>([]);
const filters = reactive({
  number: '',
  status: '',
  source_type: '',
  dateRange: null as [Date, Date] | null,
});

const detailVisible = ref(false);
const detailLoading = ref(false);
const detail = ref<Voucher | null>(null);
const detailAttachments = ref<VoucherAttachment[]>([]);
const attachUploading = ref(false);

const createVisible = ref(false);
const editingId = ref('');
const subjects = ref<AccountSubject[]>([]);
const clientOptions = ref<Array<{ id: string; name: string }>>([]);
const supplierOptions = ref<Array<{ id: string; name: string }>>([]);
const deptOptions = ref<Array<{ id: string; name: string }>>([]);
const projectOptions = ref<Array<{ id: string; name: string }>>([]);
const createForm = reactive({
  number: '',
  voucher_date: new Date(),
  summary: '',
  remark: '',
});
const entryRows = ref<EntryRow[]>([emptyEntry(), emptyEntry()]);

const entryTotals = computed(() => {
  const debit = entryRows.value.reduce((s, r) => s + Number(r.debit_amount || 0), 0);
  const credit = entryRows.value.reduce((s, r) => s + Number(r.credit_amount || 0), 0);
  return { debit, credit, balanced: Math.abs(debit - credit) < 0.005 };
});

const needAnyAux = computed(() =>
  entryRows.value.some((r) => {
    const s = subjectOf(r.subject_id);
    return !!(
      s?.aux_customer ||
      s?.aux_supplier ||
      s?.aux_dept ||
      s?.aux_project
    );
  }),
);

function subjectOf(id: string) {
  return subjects.value.find((s) => s.id === id);
}

function flattenDepts(nodes: any[], out: Array<{ id: string; name: string }> = []) {
  for (const n of nodes || []) {
    if (n?.id) out.push({ id: String(n.id), name: n.name || n.title || String(n.id) });
    if (n?.children?.length) flattenDepts(n.children, out);
  }
  return out;
}

async function ensureAuxOptions() {
  if (
    clientOptions.value.length &&
    supplierOptions.value.length &&
    deptOptions.value.length &&
    projectOptions.value.length
  ) {
    return;
  }
  try {
    const [clients, suppliers, depts, projects] = await Promise.all([
      getAllClientApi().catch(() => []),
      getAllSupplierApi().catch(() => []),
      getDeptTreeApi().catch(() => []),
      getBusinessProjectsAllApi().catch(() => []),
    ]);
    clientOptions.value = (Array.isArray(clients) ? clients : []).map((c: any) => ({
      id: String(c.id),
      name: c.name || c.id,
    }));
    supplierOptions.value = (Array.isArray(suppliers) ? suppliers : []).map((s: any) => ({
      id: String(s.id),
      name: s.name || s.id,
    }));
    deptOptions.value = flattenDepts(Array.isArray(depts) ? depts : []);
    const mapped = mapBusinessProjectsToSelectOptions(
      Array.isArray(projects) ? projects : [],
    );
    projectOptions.value = mapped.options.map((o) => ({
      id: String(o.value),
      name: o.label,
    }));
  } catch (e) {
    console.error(e);
  }
}

function onAuxPick(
  row: EntryRow,
  kind: 'customer' | 'supplier' | 'dept' | 'project',
  id: string,
) {
  const map = {
    customer: clientOptions,
    supplier: supplierOptions,
    dept: deptOptions,
    project: projectOptions,
  }[kind];
  const hit = map.value.find((x) => x.id === id);
  if (kind === 'customer') {
    row.aux_customer_id = id;
    row.aux_customer_name = hit?.name || '';
  } else if (kind === 'supplier') {
    row.aux_supplier_id = id;
    row.aux_supplier_name = hit?.name || '';
  } else if (kind === 'dept') {
    row.aux_dept_id = id;
    row.aux_dept_name = hit?.name || '';
  } else {
    row.aux_project_id = id;
    row.aux_project_name = hit?.name || '';
  }
}

function validateAuxEntries(entries: EntryRow[]): string | null {
  for (const r of entries) {
    const s = subjectOf(r.subject_id);
    if (!s) continue;
    if (s.aux_customer && !r.aux_customer_id) {
      return `科目 ${s.code} 启用客户核算，请选择客户`;
    }
    if (s.aux_supplier && !r.aux_supplier_id) {
      return `科目 ${s.code} 启用供应商核算，请选择供应商`;
    }
    if (s.aux_dept && !r.aux_dept_id) {
      return `科目 ${s.code} 启用部门核算，请选择部门`;
    }
    if (s.aux_project && !r.aux_project_id) {
      return `科目 ${s.code} 启用项目核算，请选择项目`;
    }
  }
  return null;
}

function formatDate(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function normalizeList(data: any): Voucher[] {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  if (Array.isArray(data?.results)) return data.results;
  return [];
}

function money(v: number | string | undefined) {
  return Number(v || 0).toFixed(2);
}

function statusType(status: string) {
  if (status === 'posted') return 'success';
  if (status === 'approved') return 'warning';
  if (status === 'void') return 'danger';
  return 'info';
}

async function approveVoucher(row: Voucher) {
  try {
    await approveLedgerVoucherApi(row.id);
    ElMessage.success('已审核');
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

async function unapproveVoucher(row: Voucher) {
  try {
    await unapproveLedgerVoucherApi(row.id);
    ElMessage.success('已反审核');
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

async function postVoucher(row: Voucher) {
  try {
    await postLedgerVoucherApi(row.id);
    ElMessage.success('已记账');
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

async function unpostVoucher(row: Voucher) {
  try {
    await ElMessageBox.confirm(`确认对凭证 ${row.number} 反记账？`, '提示', {
      type: 'warning',
    });
    await unpostLedgerVoucherApi(row.id);
    ElMessage.success('已反记账');
    await loadData();
  } catch (error: any) {
    if (error !== 'cancel') console.error(error);
  }
}

async function exportVouchers() {
  try {
    const now = new Date();
    const data = await exportLedgerVouchersApi(now.getFullYear(), now.getMonth() + 1);
    if (data?.file_url) {
      window.open(data.file_url, '_blank');
    } else {
      ElMessage.success('导出完成');
    }
  } catch (error) {
    console.error(error);
  }
}

async function printDetail() {
  if (!detail.value?.id) {
    window.print();
    return;
  }
  try {
    const data = await getLedgerVoucherPrintApi(detail.value.id);
    const rowsHtml = (data.entries || [])
      .map(
        (e: any) =>
          `<tr><td class="sum">${e.summary || ''}</td>` +
          `<td class="subj">${e.subject_full || `${e.subject_code || ''} ${e.subject_name || ''}`}</td>` +
          `<td class="amt">${e.debit_amount || ''}</td>` +
          `<td class="amt">${e.credit_amount || ''}</td></tr>`,
      )
      .join('');
    const html = `<!doctype html><html><head><meta charset="utf-8"/><title>记账凭证 ${data.number}</title>
<style>
@page{size:A4 landscape;margin:12mm}
body{font-family:"SimSun","Songti SC",serif;color:#111;padding:8px 16px}
.sheet{border:2px solid #222;padding:10px 14px}
h1{text-align:center;font-size:22px;letter-spacing:6px;margin:4px 0 10px;font-weight:700}
.head{display:flex;justify-content:space-between;font-size:13px;margin-bottom:8px}
table{width:100%;border-collapse:collapse;table-layout:fixed}
th,td{border:1px solid #222;padding:6px 8px;font-size:13px;height:28px}
th{background:#f7f7f7;font-weight:600}
.sum{width:22%}.subj{width:46%}.amt{width:16%;text-align:right;font-variant-numeric:tabular-nums}
.foot{display:flex;justify-content:space-between;margin-top:14px;font-size:13px}
.cn{margin-top:8px;font-size:13px}
</style></head><body><div class="sheet">
<h1>${data.company_name || data.book_name || ''}记账凭证</h1>
<div class="head">
  <span>凭证字号：${data.voucher_word || '记'}字第 ${data.number || ''} 号</span>
  <span>日期：${data.voucher_date || ''}</span>
  <span>附件：${data.attachment_count || 0} 张</span>
</div>
<table>
<thead><tr><th class="sum">摘要</th><th class="subj">会计科目</th><th class="amt">借方金额</th><th class="amt">贷方金额</th></tr></thead>
<tbody>${rowsHtml}
<tr><td colspan="2"><strong>合计</strong>　${data.total_debit_cn || ''}</td>
<td class="amt"><strong>${data.total_debit || ''}</strong></td>
<td class="amt"><strong>${data.total_credit || ''}</strong></td></tr>
</tbody></table>
<div class="cn">金额大写：${data.total_debit_cn || ''}</div>
<div class="foot">
  <span>主管：　　　　</span>
  <span>审核：${data.approved_by || '　　　　'}</span>
  <span>记账：${data.posted_by || '　　　　'}</span>
  <span>制单：${data.prepared_by || '　　　　'}</span>
</div>
</div>
<script>window.onload=()=>window.print()<\/script></body></html>`;
    const w = window.open('', '_blank');
    if (w) {
      w.document.write(html);
      w.document.close();
    }
  } catch (error) {
    console.error(error);
    window.print();
  }
}

async function copyVoucher(row: Voucher) {
  try {
    await copyLedgerVoucherApi(row.id);
    ElMessage.success('已复制为草稿凭证');
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

async function renumberVouchers() {
  const now = new Date();
  try {
    await ElMessageBox.confirm(
      `将按日期重排 ${now.getFullYear()}年${now.getMonth() + 1}月「记」字凭证号，确认继续？`,
      '断号整理',
      { type: 'warning' },
    );
    const result: any = await renumberLedgerVouchersApi(
      now.getFullYear(),
      now.getMonth() + 1,
    );
    ElMessage.success(`整理完成：共 ${result?.total || 0} 张，改号 ${result?.changed || 0} 张`);
    await loadData();
  } catch (error: any) {
    if (error !== 'cancel') console.error(error);
  }
}

async function onImportVouchers(file: File) {
  try {
    const result: any = await importLedgerVouchersApi(file);
    ElMessage.success(
      `导入完成：成功 ${result?.success_count || 0}，失败 ${result?.error_count || 0}`,
    );
    await loadData();
  } catch (error) {
    console.error(error);
  }
  return false;
}

async function openEdit(row: Voucher) {
  if (row.status !== 'draft') {
    ElMessage.warning('仅草稿可编辑');
    return;
  }
  try {
    const detailData = await getLedgerVoucherDetailApi(row.id);
    const subjectList = subjects.value.length
      ? subjects.value
      : await getAllLedgerSubjectsApi(true);
    subjects.value = subjectList;
    await ensureAuxOptions();
    editingId.value = row.id;
    createForm.number = detailData.number;
    createForm.voucher_date = new Date(detailData.voucher_date);
    createForm.summary = detailData.summary || '';
    createForm.remark = detailData.remark || '';
    entryRows.value = (detailData.entries || []).map((e) => ({
      ...emptyEntry(),
      subject_id: e.subject_id,
      summary: e.summary || '',
      debit_amount: Number(e.debit_amount || 0),
      credit_amount: Number(e.credit_amount || 0),
      aux_customer_id: e.aux_customer_id || '',
      aux_customer_name: e.aux_customer_name || '',
      aux_supplier_id: e.aux_supplier_id || '',
      aux_supplier_name: e.aux_supplier_name || '',
      aux_dept_id: e.aux_dept_id || '',
      aux_dept_name: e.aux_dept_name || '',
      aux_project_id: e.aux_project_id || '',
      aux_project_name: e.aux_project_name || '',
    }));
    if (entryRows.value.length < 2) {
      entryRows.value.push(emptyEntry());
    }
    createVisible.value = true;
  } catch (error) {
    console.error(error);
  }
}

async function redReverse(row: Voucher) {
  try {
    await ElMessageBox.confirm(`确认对凭证 ${row.number} 做红字冲销？`, '提示', {
      type: 'warning',
    });
    await redReverseLedgerVoucherApi(row.id);
    ElMessage.success('已生成红字冲销凭证');
    await loadData();
  } catch (error: any) {
    if (error !== 'cancel') console.error(error);
  }
}

async function loadData() {
  loading.value = true;
  try {
    const params: Record<string, any> = {
      number: filters.number || undefined,
      status: filters.status || undefined,
      source_type: filters.source_type || undefined,
      page: 1,
      size: 100,
    };
    if (filters.dateRange?.[0] && filters.dateRange?.[1]) {
      params.start_date = formatDate(filters.dateRange[0]);
      params.end_date = formatDate(filters.dateRange[1]);
    }
    const data = await getLedgerVouchersApi(params);
    rows.value = normalizeList(data);
  } catch (error) {
    console.error(error);
    ElMessage.error('加载凭证失败');
  } finally {
    loading.value = false;
  }
}

async function loadDetailAttachments(voucherId: string) {
  try {
    const data: any = await getVoucherAttachmentsApi(voucherId);
    detailAttachments.value = Array.isArray(data) ? data : data?.items || [];
  } catch (error) {
    console.error(error);
    detailAttachments.value = [];
  }
}

async function openDetail(row: Voucher) {
  detailVisible.value = true;
  detailLoading.value = true;
  detailAttachments.value = [];
  try {
    detail.value = await getLedgerVoucherDetailApi(row.id);
    await loadDetailAttachments(row.id);
  } catch (error) {
    console.error(error);
    ElMessage.error('加载凭证详情失败');
  } finally {
    detailLoading.value = false;
  }
}

async function onUploadAttachment(option: any) {
  const voucherId = detail.value?.id;
  if (!voucherId) {
    option.onError?.(new Error('no voucher'));
    return;
  }
  const file = option.file as File;
  attachUploading.value = true;
  try {
    const res: any = await uploadFile(file, { source: 'voucher' });
    const fileId = String(res?.id || res?.data?.id || '');
    if (!fileId) {
      ElMessage.error('上传失败：未返回文件 ID');
      option.onError?.(new Error('no file id'));
      return;
    }
    await addVoucherAttachmentApi(voucherId, {
      file_id: fileId,
      name: file.name,
    });
    await loadDetailAttachments(voucherId);
    if (detail.value) {
      detail.value.attachment_count = detailAttachments.value.length;
    }
    option.onSuccess?.(res);
    ElMessage.success(`已添加附件：${file.name}`);
  } catch (e) {
    console.error(e);
    option.onError?.(e);
  } finally {
    attachUploading.value = false;
  }
}

async function removeDetailAttachment(att: VoucherAttachment) {
  const voucherId = detail.value?.id;
  if (!voucherId) return;
  try {
    await ElMessageBox.confirm(`确认删除附件「${att.name}」？`, '提示', {
      type: 'warning',
    });
    await deleteVoucherAttachmentApi(voucherId, att.id);
    await loadDetailAttachments(voucherId);
    if (detail.value) {
      detail.value.attachment_count = detailAttachments.value.length;
    }
    ElMessage.success('附件已删除');
  } catch (error: any) {
    if (error !== 'cancel') console.error(error);
  }
}

async function voidVoucher(row: Voucher) {
  try {
    await ElMessageBox.confirm(`确认作废凭证 ${row.number}？`, '提示', {
      type: 'warning',
    });
    await voidLedgerVoucherApi(row.id);
    ElMessage.success('凭证已作废');
    await loadData();
  } catch (error: any) {
    if (error !== 'cancel') console.error(error);
  }
}

async function openCreate() {
  editingId.value = '';
  createForm.number = '';
  createForm.voucher_date = new Date();
  createForm.summary = '';
  createForm.remark = '';
  entryRows.value = [emptyEntry(), emptyEntry()];
  try {
    const [next, subjectList] = await Promise.all([
      getNextVoucherNumberApi(),
      getAllLedgerSubjectsApi(true),
    ]);
    createForm.number = next.number;
    subjects.value = subjectList;
    await ensureAuxOptions();
  } catch (error) {
    console.error(error);
  }
  createVisible.value = true;
}

function addEntry() {
  entryRows.value.push(emptyEntry());
}

function removeEntry(index: number) {
  if (entryRows.value.length <= 2) {
    ElMessage.warning('至少保留两行分录');
    return;
  }
  entryRows.value.splice(index, 1);
}

async function submitCreate() {
  if (!entryTotals.value.balanced) {
    ElMessage.warning('借贷不平衡，无法保存');
    return;
  }
  const entries = entryRows.value.filter(
    (r) => r.subject_id && (Number(r.debit_amount) > 0 || Number(r.credit_amount) > 0),
  );
  if (entries.length < 2) {
    ElMessage.warning('请至少填写两行有效分录');
    return;
  }
  const auxErr = validateAuxEntries(entries);
  if (auxErr) {
    ElMessage.warning(auxErr);
    return;
  }
  const payload = {
    number: createForm.number || undefined,
    voucher_date: formatDate(createForm.voucher_date),
    summary: createForm.summary,
    remark: createForm.remark,
    entries: entries.map((r) => ({
      subject_id: r.subject_id,
      summary: r.summary || createForm.summary,
      debit_amount: Number(r.debit_amount || 0),
      credit_amount: Number(r.credit_amount || 0),
      aux_customer_id: r.aux_customer_id || undefined,
      aux_customer_name: r.aux_customer_name || undefined,
      aux_supplier_id: r.aux_supplier_id || undefined,
      aux_supplier_name: r.aux_supplier_name || undefined,
      aux_dept_id: r.aux_dept_id || undefined,
      aux_dept_name: r.aux_dept_name || undefined,
      aux_project_id: r.aux_project_id || undefined,
      aux_project_name: r.aux_project_name || undefined,
    })),
  };
  try {
    if (editingId.value) {
      await updateLedgerVoucherApi(editingId.value, payload);
      ElMessage.success('草稿已更新');
    } else {
      await createLedgerVoucherApi(payload);
      ElMessage.success('凭证已保存为草稿');
    }
    createVisible.value = false;
    editingId.value = '';
    await loadData();
  } catch (error) {
    console.error(error);
  }
}

onMounted(loadData);
</script>

<template>
  <Page auto-content-height>
    <div class="flex flex-col gap-3 p-3">
      <div class="flex flex-wrap items-center gap-2">
        <ElInput
          v-model="filters.number"
          clearable
          placeholder="凭证号"
          style="width: 160px"
          @keyup.enter="loadData"
        />
        <ElSelect
          v-model="filters.status"
          clearable
          placeholder="状态"
          style="width: 120px"
        >
          <ElOption
            v-for="item in STATUS_OPTIONS"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </ElSelect>
        <ElSelect
          v-model="filters.source_type"
          clearable
          placeholder="来源"
          style="width: 140px"
        >
          <ElOption
            v-for="item in SOURCE_OPTIONS"
            :key="item.value"
            :label="item.label"
            :value="item.value"
          />
        </ElSelect>
        <ElDatePicker
          v-model="filters.dateRange"
          type="daterange"
          value-format=""
          start-placeholder="开始日期"
          end-placeholder="结束日期"
        />
        <ElButton type="primary" @click="loadData">
          <Refresh class="mr-1 size-4" />
          查询
        </ElButton>
        <ElButton type="success" @click="openCreate">
          <Plus class="mr-1 size-4" />
          手工凭证
        </ElButton>
        <ElButton @click="exportVouchers">导出本月</ElButton>
        <ElButton @click="renumberVouchers">断号整理</ElButton>
        <ElUpload
          :show-file-list="false"
          :before-upload="onImportVouchers"
          accept=".xlsx,.xls"
        >
          <ElButton>导入凭证</ElButton>
        </ElUpload>
      </div>

      <ElTable v-loading="loading" :data="rows" border stripe>
        <ElTableColumn prop="number" label="凭证号" width="140" />
        <ElTableColumn prop="voucher_date" label="日期" width="120" />
        <ElTableColumn prop="summary" label="摘要" min-width="160" show-overflow-tooltip />
        <ElTableColumn label="来源" width="110">
          <template #default="{ row }">
            {{ row.source_type_display || row.source_type }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="source_number" label="来源单号" width="140" />
        <ElTableColumn label="借方" width="110" align="right">
          <template #default="{ row }">{{ money(row.total_debit) }}</template>
        </ElTableColumn>
        <ElTableColumn label="贷方" width="110" align="right">
          <template #default="{ row }">{{ money(row.total_credit) }}</template>
        </ElTableColumn>
        <ElTableColumn label="状态" width="100" align="center">
          <template #default="{ row }">
            <ElTag :type="statusType(row.status)" size="small">
              {{ row.status_display || row.status }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="420" fixed="right">
          <template #default="{ row }">
            <ElButton link type="primary" @click="openDetail(row)">详情</ElButton>
            <ElButton link type="primary" @click="copyVoucher(row)">复制</ElButton>
            <ElButton
              v-if="row.status === 'draft'"
              link
              type="primary"
              @click="openEdit(row)"
            >
              编辑
            </ElButton>
            <ElButton
              v-if="row.status === 'draft'"
              link
              type="warning"
              @click="approveVoucher(row)"
            >
              审核
            </ElButton>
            <ElButton
              v-if="row.status === 'approved'"
              link
              type="info"
              @click="unapproveVoucher(row)"
            >
              反审
            </ElButton>
            <ElButton
              v-if="row.status === 'draft' || row.status === 'approved'"
              link
              type="success"
              @click="postVoucher(row)"
            >
              记账
            </ElButton>
            <ElButton
              v-if="row.status === 'posted'"
              link
              type="info"
              @click="unpostVoucher(row)"
            >
              反记账
            </ElButton>
            <ElButton
              v-if="row.status === 'posted'"
              link
              type="warning"
              @click="redReverse(row)"
            >
              红冲
            </ElButton>
            <ElButton
              link
              type="danger"
              :disabled="row.status === 'void'"
              @click="voidVoucher(row)"
            >
              作废
            </ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </div>

    <ElDialog v-model="detailVisible" title="凭证详情" width="760px" destroy-on-close>
      <div v-loading="detailLoading" class="flex flex-col gap-3">
        <div v-if="detail" class="grid grid-cols-2 gap-2 text-sm">
          <div>凭证号：{{ detail.number }}</div>
          <div>日期：{{ detail.voucher_date }}</div>
          <div>状态：{{ detail.status_display || detail.status }}</div>
          <div>来源：{{ detail.source_type_display || detail.source_type }}</div>
          <div class="col-span-2">摘要：{{ detail.summary || '-' }}</div>
          <div>借方合计：{{ money(detail.total_debit) }}</div>
          <div>贷方合计：{{ money(detail.total_credit) }}</div>
          <div>附件数：{{ detail.attachment_count || detailAttachments.length || 0 }}</div>
        </div>
        <ElTable :data="(detail?.entries || []) as VoucherEntry[]" border size="small">
          <ElTableColumn label="科目" min-width="180">
            <template #default="{ row }">
              {{ row.subject_code }} {{ row.subject_name }}
            </template>
          </ElTableColumn>
          <ElTableColumn prop="summary" label="摘要" min-width="140" />
          <ElTableColumn label="借方" width="120" align="right">
            <template #default="{ row }">{{ money(row.debit_amount) }}</template>
          </ElTableColumn>
          <ElTableColumn label="贷方" width="120" align="right">
            <template #default="{ row }">{{ money(row.credit_amount) }}</template>
          </ElTableColumn>
        </ElTable>
        <div class="border-t border-[var(--el-border-color-lighter)] pt-3">
          <div class="mb-2 flex items-center justify-between">
            <span class="text-sm font-medium">附件</span>
            <ElUpload
              :show-file-list="false"
              :http-request="onUploadAttachment"
              :disabled="!detail?.id || detail.status === 'void' || attachUploading"
            >
              <ElButton size="small" type="primary" :loading="attachUploading">
                上传附件
              </ElButton>
            </ElUpload>
          </div>
          <div v-if="detailAttachments.length" class="space-y-1">
            <div
              v-for="att in detailAttachments"
              :key="att.id"
              class="flex items-center justify-between gap-2 rounded border border-[var(--el-border-color-lighter)] px-2 py-1 text-sm"
            >
              <span class="truncate">{{ att.name }}</span>
              <ElButton
                link
                type="danger"
                size="small"
                :disabled="detail?.status === 'void'"
                @click="removeDetailAttachment(att)"
              >
                删除
              </ElButton>
            </div>
          </div>
          <div v-else class="text-sm text-[var(--el-text-color-secondary)]">暂无附件</div>
        </div>
      </div>
      <template #footer>
        <ElButton @click="printDetail">打印</ElButton>
        <ElButton type="primary" @click="detailVisible = false">关闭</ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="createVisible"
      :title="editingId ? '编辑草稿凭证' : '手工记账凭证'"
      width="1100px"
      destroy-on-close
    >
      <ElForm label-width="90px" class="mb-3">
        <div class="grid grid-cols-2 gap-2">
          <ElFormItem label="凭证号">
            <ElInput v-model="createForm.number" />
          </ElFormItem>
          <ElFormItem label="凭证日期" required>
            <ElDatePicker v-model="createForm.voucher_date" type="date" class="w-full" />
          </ElFormItem>
          <ElFormItem label="摘要" class="col-span-2">
            <ElInput v-model="createForm.summary" />
          </ElFormItem>
        </div>
      </ElForm>

      <ElTable :data="entryRows" border size="small">
        <ElTableColumn label="科目" min-width="200">
          <template #default="{ row }">
            <ElSelect v-model="row.subject_id" filterable clearable class="w-full">
              <ElOption
                v-for="s in subjects"
                :key="s.id"
                :label="`${s.code} ${s.name}`"
                :value="s.id"
              />
            </ElSelect>
          </template>
        </ElTableColumn>
        <ElTableColumn label="摘要" min-width="120">
          <template #default="{ row }">
            <ElInput v-model="row.summary" />
          </template>
        </ElTableColumn>
        <ElTableColumn v-if="needAnyAux" label="辅助核算" min-width="200">
          <template #default="{ row }">
            <div class="flex flex-col gap-1">
              <ElSelect
                v-if="subjectOf(row.subject_id)?.aux_customer"
                :model-value="row.aux_customer_id"
                filterable
                clearable
                placeholder="客户*"
                class="w-full"
                @update:model-value="(v: string) => onAuxPick(row, 'customer', v || '')"
              >
                <ElOption
                  v-for="c in clientOptions"
                  :key="c.id"
                  :label="c.name"
                  :value="c.id"
                />
              </ElSelect>
              <ElSelect
                v-if="subjectOf(row.subject_id)?.aux_supplier"
                :model-value="row.aux_supplier_id"
                filterable
                clearable
                placeholder="供应商*"
                class="w-full"
                @update:model-value="(v: string) => onAuxPick(row, 'supplier', v || '')"
              >
                <ElOption
                  v-for="c in supplierOptions"
                  :key="c.id"
                  :label="c.name"
                  :value="c.id"
                />
              </ElSelect>
              <ElSelect
                v-if="subjectOf(row.subject_id)?.aux_dept"
                :model-value="row.aux_dept_id"
                filterable
                clearable
                placeholder="部门*"
                class="w-full"
                @update:model-value="(v: string) => onAuxPick(row, 'dept', v || '')"
              >
                <ElOption
                  v-for="c in deptOptions"
                  :key="c.id"
                  :label="c.name"
                  :value="c.id"
                />
              </ElSelect>
              <ElSelect
                v-if="subjectOf(row.subject_id)?.aux_project"
                :model-value="row.aux_project_id"
                filterable
                clearable
                placeholder="项目*"
                class="w-full"
                @update:model-value="(v: string) => onAuxPick(row, 'project', v || '')"
              >
                <ElOption
                  v-for="c in projectOptions"
                  :key="c.id"
                  :label="c.name"
                  :value="c.id"
                />
              </ElSelect>
            </div>
          </template>
        </ElTableColumn>
        <ElTableColumn label="借方" width="130">
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.debit_amount"
              :min="0"
              :precision="2"
              controls-position="right"
              class="w-full"
            />
          </template>
        </ElTableColumn>
        <ElTableColumn label="贷方" width="130">
          <template #default="{ row }">
            <ElInputNumber
              v-model="row.credit_amount"
              :min="0"
              :precision="2"
              controls-position="right"
              class="w-full"
            />
          </template>
        </ElTableColumn>
        <ElTableColumn label="" width="60">
          <template #default="{ $index }">
            <ElButton link type="danger" @click="removeEntry($index)">删</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>

      <div class="mt-2 flex items-center justify-between text-sm">
        <ElButton @click="addEntry">加一行</ElButton>
        <div>
          借方 {{ money(entryTotals.debit) }} /
          贷方 {{ money(entryTotals.credit) }}
          <ElTag
            class="ml-2"
            :type="entryTotals.balanced ? 'success' : 'danger'"
            size="small"
          >
            {{ entryTotals.balanced ? '平衡' : '不平衡' }}
          </ElTag>
        </div>
      </div>

      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submitCreate">保存草稿</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
