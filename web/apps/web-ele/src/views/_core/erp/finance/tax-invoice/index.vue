<script lang="ts" setup>
import type { TaxInvoice } from '#/api/core/erp-invoice';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus, Refresh } from '@vben/icons';

import {
  ElButton,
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

import {
  certifyTaxInvoiceApi,
  createTaxInvoiceApi,
  deleteTaxInvoiceApi,
  getTaxInvoiceListApi,
  getVatSummaryApi,
  matchTaxInvoiceApi,
  recognizeTaxInvoiceOcrApi,
  updateTaxInvoiceStatusApi,
} from '#/api/core/erp-invoice';
import { createVoucherFromTaxInvoiceApi } from '#/api/core/erp-ledger';
import { getPurchaseInListApi } from '#/api/core/erp-purchase';
import { getSalesOutListApi } from '#/api/core/sales';
import {
  getBusinessProjectsAllApi,
  mapBusinessProjectsToSelectOptions,
} from '#/api/core/erp-project';
import { uploadFile } from '#/api/core/file';

defineOptions({ name: 'ErpTaxInvoice' });

const loading = ref(false);
const ocrLoading = ref(false);
const rows = ref<TaxInvoice[]>([]);
const total = ref(0);
const page = ref(1);
const pageSize = ref(20);
const filters = reactive({
  direction: '',
  status: '',
  invoice_no: '',
});

const dialogVisible = ref(false);
const summaryPeriod = ref(new Date().toISOString().slice(0, 7));
const summary = ref<Record<string, any> | null>(null);
const attachmentIds = ref<string[]>([]);
const attachmentNames = ref<Record<string, string>>({});
const projectOptions = ref<Array<{ label: string; value: string }>>([]);
// S120 审计#32：来源单选择器——替换裸 ID 输入（手填内部 ID 极易错挂，
// 错挂会污染勾稽与申报口径）
const purchaseInOptions = ref<Array<{ label: string; value: string }>>([]);
const salesOutOptions = ref<Array<{ label: string; value: string }>>([]);
const projectNameById = ref<Record<string, string>>({});

const form = reactive({
  direction: 'output' as 'output' | 'input',
  invoice_type: 'normal',
  invoice_code: '',
  invoice_no: '',
  invoice_date: new Date().toISOString().slice(0, 10),
  buyer_name: '',
  buyer_tax_no: '',
  seller_name: '',
  seller_tax_no: '',
  tax_rate: 13,
  amount: 0,
  tax_amount: 0,
  total_amount: 0,
  remark: '',
  purchase_in_id: '',
  sales_out_id: '',
  project_id: '',
  project_name: '',
  items: [
    {
      goods_name: '',
      quantity: 1,
      price: 0,
      amount: 0,
      tax_rate: 13,
      tax_amount: 0,
    },
  ],
});

function money(v: any) {
  return Number(v || 0).toFixed(2);
}

function recalc() {
  let amount = 0;
  let tax = 0;
  for (const item of form.items) {
    item.amount = Number(item.quantity || 0) * Number(item.price || 0);
    item.tax_amount = (item.amount * Number(item.tax_rate || 0)) / 100;
    amount += item.amount;
    tax += item.tax_amount;
  }
  form.amount = Number(amount.toFixed(2));
  form.tax_amount = Number(tax.toFixed(2));
  form.total_amount = Number((amount + tax).toFixed(2));
}

async function loadData() {
  loading.value = true;
  try {
    const res: any = await getTaxInvoiceListApi({
      page: page.value,
      pageSize: pageSize.value,
      direction: filters.direction || undefined,
      status: filters.status || undefined,
      invoice_no: filters.invoice_no || undefined,
    });
    rows.value = res.items || res.data || res || [];
    total.value = res.total ?? res.count ?? rows.value.length;
  } catch (e) {
    console.error(e);
    ElMessage.error('加载发票失败');
  } finally {
    loading.value = false;
  }
}

function resetForm() {
  form.direction = 'output';
  form.invoice_type = 'normal';
  form.invoice_code = '';
  form.invoice_no = '';
  form.invoice_date = new Date().toISOString().slice(0, 10);
  form.buyer_name = '';
  form.buyer_tax_no = '';
  form.seller_name = '';
  form.seller_tax_no = '';
  form.tax_rate = 13;
  form.remark = '';
  form.purchase_in_id = '';
  form.sales_out_id = '';
  form.project_id = '';
  form.project_name = '';
  form.items = [
    {
      goods_name: '',
      quantity: 1,
      price: 0,
      amount: 0,
      tax_rate: 13,
      tax_amount: 0,
    },
  ];
  attachmentIds.value = [];
  attachmentNames.value = {};
  recalc();
}

function onProjectChange(id?: string) {
  form.project_id = id || '';
  form.project_name = id ? projectNameById.value[id] || '' : '';
}

async function loadProjects() {
  try {
    const projects = await getBusinessProjectsAllApi().catch(() => []);
    const mapped = mapBusinessProjectsToSelectOptions(
      Array.isArray(projects) ? projects : [],
    );
    projectOptions.value = mapped.options;
    projectNameById.value = mapped.nameById;
  } catch {
    projectOptions.value = [];
  }
}

// S120 审计#32：加载出入库单选项（前 200 条，label 带单号/往来户/金额）
async function loadSourceOptions() {
  try {
    const outs: any = await getSalesOutListApi({ page: 1, page_size: 200 });
    const outRows = Array.isArray(outs) ? outs : (outs?.items ?? outs?.results ?? []);
    salesOutOptions.value = outRows.map((r: any) => ({
      label: `${r.number}｜${r.client_name ?? r.client?.name ?? ''}｜${r.total_amount ?? ''}`,
      value: String(r.id),
    }));
  } catch {
    salesOutOptions.value = [];
  }
  try {
    const ins: any = await getPurchaseInListApi({ page: 1, page_size: 200 });
    const inRows = Array.isArray(ins) ? ins : (ins?.items ?? ins?.results ?? []);
    purchaseInOptions.value = inRows.map((r: any) => ({
      label: `${r.number}｜${r.supplier_name ?? r.supplier?.name ?? ''}｜${r.total_amount ?? ''}`,
      value: String(r.id),
    }));
  } catch {
    purchaseInOptions.value = [];
  }
}

function openCreate() {
  resetForm();
  loadSourceOptions();
  dialogVisible.value = true;
}

async function handleUpload(option: any) {
  const file = option.file as File;
  try {
    const res: any = await uploadFile(file, { source: 'tax-invoice' });
    const id = String(res?.id || res?.data?.id || '');
    if (!id) {
      ElMessage.error('上传失败：未返回文件 ID');
      option.onError?.(new Error('no file id'));
      return;
    }
    attachmentIds.value = [...attachmentIds.value, id];
    attachmentNames.value = { ...attachmentNames.value, [id]: file.name };
    option.onSuccess?.(res);
    ElMessage.success(`已上传：${file.name}`);
  } catch (e) {
    console.error(e);
    option.onError?.(e);
  }
}

function removeAttachment(fileId: string) {
  attachmentIds.value = attachmentIds.value.filter((id) => id !== fileId);
  const next = { ...attachmentNames.value };
  delete next[fileId];
  attachmentNames.value = next;
}

async function runOcr(fileId: string) {
  ocrLoading.value = true;
  try {
    const res: any = await recognizeTaxInvoiceOcrApi(fileId);
    const fields = res?.fields || res?.data?.fields || {};
    if (fields.invoice_type) form.invoice_type = String(fields.invoice_type);
    if (fields.invoice_code) form.invoice_code = String(fields.invoice_code);
    if (fields.invoice_no) form.invoice_no = String(fields.invoice_no);
    if (fields.invoice_date) form.invoice_date = String(fields.invoice_date);
    if (fields.buyer_name) form.buyer_name = String(fields.buyer_name);
    if (fields.buyer_tax_no) form.buyer_tax_no = String(fields.buyer_tax_no);
    if (fields.seller_name) form.seller_name = String(fields.seller_name);
    if (fields.seller_tax_no) form.seller_tax_no = String(fields.seller_tax_no);
    if (fields.tax_rate != null) form.tax_rate = Number(fields.tax_rate);
    if (fields.amount != null) form.amount = Number(fields.amount);
    if (fields.tax_amount != null) form.tax_amount = Number(fields.tax_amount);
    if (fields.total_amount != null) form.total_amount = Number(fields.total_amount);

    const items = Array.isArray(fields.items) ? fields.items : [];
    if (items.length > 0) {
      form.items = items.map((it: any) => ({
        goods_name: String(it.goods_name || ''),
        unit_name: it.unit_name ? String(it.unit_name) : undefined,
        quantity: Number(it.quantity ?? 1),
        price: Number(it.price ?? 0),
        amount: Number(it.amount ?? 0),
        tax_rate: Number(it.tax_rate ?? fields.tax_rate ?? 13),
        tax_amount: Number(it.tax_amount ?? 0),
      }));
      recalc();
    }

    ElMessage.success(`识别完成（${res?.engine || 'ocr'}），请核对后保存`);
  } catch (e: any) {
    console.error(e);
    ElMessage.error(e?.message || '识别失败，请确认 OCR 服务已启动');
  } finally {
    ocrLoading.value = false;
  }
}

async function submit() {
  if (!form.invoice_no || !form.buyer_name || !form.seller_name) {
    ElMessage.warning('请填写发票号码、购方、销方');
    return;
  }
  recalc();
  try {
    await createTaxInvoiceApi({
      ...form,
      purchase_in_id: form.purchase_in_id || undefined,
      sales_out_id: form.sales_out_id || undefined,
      project_id: form.project_id || undefined,
      project_name: form.project_name || undefined,
      attachment_ids: attachmentIds.value,
    });
    ElMessage.success('创建成功');
    dialogVisible.value = false;
    await loadData();
  } catch (e) {
    console.error(e);
  }
}

async function loadSummary() {
  try {
    summary.value = await getVatSummaryApi(summaryPeriod.value);
  } catch (e: any) {
    ElMessage.error(e?.message || '汇总失败');
  }
}

async function matchRow(row: TaxInvoice, force = false) {
  try {
    const res: any = await matchTaxInvoiceApi(row.id, force);
    const warn = (res?.warnings || []).join('；');
    ElMessage.success(warn ? `勾稽通过。${warn}` : '勾稽通过');
    await loadData();
  } catch (e: any) {
    if (!force && String(e?.message || '').includes('差额')) {
      try {
        await ElMessageBox.confirm(`${e.message}。是否强制勾稽？`, '票单差异', { type: 'warning' });
        await matchRow(row, true);
      } catch {
        /* cancel */
      }
      return;
    }
    ElMessage.error(e?.message || '勾稽失败');
  }
}

async function createVoucher(row: TaxInvoice) {
  try {
    await ElMessageBox.confirm(`确认由发票 ${row.invoice_no} 生成记账凭证？`, '生成凭证', {
      type: 'warning',
    });
    await createVoucherFromTaxInvoiceApi(row.id);
    ElMessage.success('凭证已生成');
  } catch (error: any) {
    if (error !== 'cancel') console.error(error);
  }
}

async function certifyRow(row: TaxInvoice) {
  try {
    const { value } = await ElMessageBox.prompt('认证所属期 YYYY-MM', '进项认证', {
      inputValue: summaryPeriod.value,
      inputPattern: /^\d{4}-\d{2}$/,
      inputErrorMessage: '格式应为 YYYY-MM',
    });
    await certifyTaxInvoiceApi(row.id, value);
    ElMessage.success('已认证并生成结转凭证');
    await loadData();
  } catch (e: any) {
    if (e === 'cancel' || e === 'close') return;
    ElMessage.error(e?.message || '认证失败');
  }
}

async function setStatus(row: TaxInvoice, status: string) {
  try {
    await updateTaxInvoiceStatusApi(row.id, status);
    ElMessage.success('状态已更新');
    await loadData();
  } catch (e) {
    console.error(e);
  }
}

async function removeRow(row: TaxInvoice) {
  await ElMessageBox.confirm('确认删除该发票？', '提示', { type: 'warning' });
  await deleteTaxInvoiceApi(row.id);
  ElMessage.success('已删除');
  await loadData();
}

onMounted(() => {
  loadData();
  loadProjects();
});
</script>

<template>
  <Page auto-content-height>
    <div class="mb-3 flex flex-wrap items-center gap-2">
      <ElSelect v-model="filters.direction" clearable placeholder="进销方向" style="width: 140px">
        <ElOption label="销项" value="output" />
        <ElOption label="进项" value="input" />
      </ElSelect>
      <ElSelect v-model="filters.status" clearable placeholder="状态" style="width: 140px">
        <ElOption label="草稿" value="draft" />
        <ElOption label="已登记" value="registered" />
        <ElOption label="已勾稽" value="matched" />
        <ElOption label="已认证" value="certified" />
        <ElOption label="已作废" value="void" />
      </ElSelect>
      <ElInput
        v-model="filters.invoice_no"
        clearable
        placeholder="发票号码"
        style="width: 180px"
      />
      <ElButton type="primary" @click="loadData">
        <Refresh class="mr-1 size-4" />
        查询
      </ElButton>
      <ElButton type="primary" @click="openCreate">
        <Plus class="mr-1 size-4" />
        新建发票
      </ElButton>
      <ElInput v-model="summaryPeriod" placeholder="YYYY-MM" style="width: 120px" />
      <ElButton @click="loadSummary">申报底稿</ElButton>
    </div>
    <div
      v-if="summary"
      class="mb-3 grid grid-cols-2 gap-2 text-sm md:grid-cols-4"
    >
      <div>销项计提 {{ summary.output_accrued }}</div>
      <div>销项发票税额 {{ summary.output_invoice_tax }}（差 {{ summary.output_diff }}）</div>
      <div>已认证进项 {{ summary.input_certified_invoice }}</div>
      <div>应交增值税匡算 {{ summary.vat_payable_estimate }}</div>
    </div>

    <ElTable v-loading="loading" :data="rows" border stripe>
      <ElTableColumn prop="number" label="内部单号" min-width="120" />
      <ElTableColumn prop="invoice_no" label="发票号码" min-width="120" />
      <ElTableColumn label="方向" width="90">
        <template #default="{ row }">
          <ElTag :type="row.direction === 'output' ? 'success' : 'warning'">
            {{ row.direction_display || row.direction }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn prop="invoice_date" label="开票日期" width="120" />
      <ElTableColumn prop="project_name" label="项目" min-width="120" show-overflow-tooltip />
      <ElTableColumn prop="buyer_name" label="购方" min-width="140" show-overflow-tooltip />
      <ElTableColumn prop="seller_name" label="销方" min-width="140" show-overflow-tooltip />
      <ElTableColumn label="不含税" width="110" align="right">
        <template #default="{ row }">{{ money(row.amount) }}</template>
      </ElTableColumn>
      <ElTableColumn label="税额" width="100" align="right">
        <template #default="{ row }">{{ money(row.tax_amount) }}</template>
      </ElTableColumn>
      <ElTableColumn label="价税合计" width="110" align="right">
        <template #default="{ row }">{{ money(row.total_amount) }}</template>
      </ElTableColumn>
      <ElTableColumn label="附件" width="80" align="center">
        <template #default="{ row }">
          <ElTag v-if="(row.attachments || []).length" type="info" size="small">
            {{ (row.attachments || []).length }}
          </ElTag>
          <span v-else class="text-gray-400">-</span>
        </template>
      </ElTableColumn>
      <ElTableColumn label="状态" width="110">
        <template #default="{ row }">
          <ElTag>{{ row.status_display || row.status }}</ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn label="勾稽" width="90">
        <template #default="{ row }">{{ row.match_status || '-' }}</template>
      </ElTableColumn>
      <ElTableColumn label="操作" width="340" fixed="right">
        <template #default="{ row }">
          <ElButton
            v-if="row.status === 'draft'"
            link
            type="primary"
            @click="setStatus(row, 'registered')"
          >
            登记
          </ElButton>
          <ElButton
            v-if="!['void', 'certified'].includes(row.status)"
            link
            type="primary"
            @click="matchRow(row)"
          >
            勾稽
          </ElButton>
          <ElButton
            v-if="row.status !== 'void'"
            link
            type="success"
            @click="createVoucher(row)"
          >
            生凭证
          </ElButton>
          <ElButton
            v-if="row.direction === 'input' && row.invoice_type === 'special' && row.status !== 'certified' && row.status !== 'void'"
            link
            type="success"
            @click="certifyRow(row)"
          >
            认证
          </ElButton>
          <ElButton
            v-if="row.status !== 'void'"
            link
            type="warning"
            @click="setStatus(row, 'void')"
          >
            作废
          </ElButton>
          <ElButton
            v-if="row.status === 'draft' || row.status === 'void'"
            link
            type="danger"
            @click="removeRow(row)"
          >
            删除
          </ElButton>
        </template>
      </ElTableColumn>
    </ElTable>

    <ElDialog v-model="dialogVisible" title="新建税务发票" width="900px" destroy-on-close>
      <ElForm label-width="100px">
        <ElFormItem label="发票附件">
          <div class="w-full">
            <ElUpload
              drag
              :http-request="handleUpload"
              :show-file-list="false"
              accept=".pdf,.jpg,.jpeg,.png,.webp,.bmp"
              multiple
            >
              <div class="el-upload__text">
                拖拽或点击上传 PDF / 图片
                <em>（可识别预填）</em>
              </div>
            </ElUpload>
            <div v-if="attachmentIds.length" class="mt-2 space-y-1">
              <div
                v-for="id in attachmentIds"
                :key="id"
                class="flex items-center justify-between rounded border px-3 py-2 text-sm"
              >
                <span class="truncate">{{ attachmentNames[id] || id }}</span>
                <div class="ml-2 shrink-0">
                  <ElButton
                    link
                    type="primary"
                    :loading="ocrLoading"
                    @click="runOcr(id)"
                  >
                    识别填单
                  </ElButton>
                  <ElButton link type="danger" @click="removeAttachment(id)">
                    移除
                  </ElButton>
                </div>
              </div>
            </div>
            <div class="mt-1 text-xs text-[var(--el-text-color-secondary)]">
              电子 PDF 优先抽文本；扫描件/图片走 RapidOCR HTTP（deploy/ocr）
            </div>
          </div>
        </ElFormItem>

        <div class="grid grid-cols-2 gap-2">
          <ElFormItem label="方向">
            <ElSelect v-model="form.direction" style="width: 100%">
              <ElOption label="销项发票" value="output" />
              <ElOption label="进项发票" value="input" />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="发票种类">
            <ElSelect v-model="form.invoice_type" style="width: 100%">
              <ElOption label="增值税普通发票" value="normal" />
              <ElOption label="增值税专用发票" value="special" />
              <ElOption label="电子发票" value="electronic" />
              <ElOption label="其他" value="other" />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="核算项目">
            <ElSelect
              v-model="form.project_id"
              clearable
              filterable
              placeholder="可选，关联出入库时自动继承"
              style="width: 100%"
              @change="onProjectChange"
            >
              <ElOption
                v-for="opt in projectOptions"
                :key="opt.value"
                :label="opt.label"
                :value="opt.value"
              />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="采购入库单">
            <ElSelect
              v-model="form.purchase_in_id"
              clearable
              filterable
              placeholder="进项勾稽用，选择采购入库单"
              style="width: 100%"
            >
              <ElOption
                v-for="opt in purchaseInOptions"
                :key="opt.value"
                :label="opt.label"
                :value="opt.value"
              />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="销售出库单">
            <ElSelect
              v-model="form.sales_out_id"
              clearable
              filterable
              placeholder="销项勾稽用，选择销售出库单"
              style="width: 100%"
            >
              <ElOption
                v-for="opt in salesOutOptions"
                :key="opt.value"
                :label="opt.label"
                :value="opt.value"
              />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="发票代码">
            <ElInput v-model="form.invoice_code" />
          </ElFormItem>
          <ElFormItem label="发票号码" required>
            <ElInput v-model="form.invoice_no" />
          </ElFormItem>
          <ElFormItem label="开票日期" required>
            <ElInput v-model="form.invoice_date" placeholder="YYYY-MM-DD" />
          </ElFormItem>
          <ElFormItem label="税率(%)">
            <ElInputNumber v-model="form.tax_rate" :min="0" :precision="2" style="width: 100%" />
          </ElFormItem>
          <ElFormItem label="购方名称" required>
            <ElInput v-model="form.buyer_name" />
          </ElFormItem>
          <ElFormItem label="购方税号">
            <ElInput v-model="form.buyer_tax_no" />
          </ElFormItem>
          <ElFormItem label="销方名称" required>
            <ElInput v-model="form.seller_name" />
          </ElFormItem>
          <ElFormItem label="销方税号">
            <ElInput v-model="form.seller_tax_no" />
          </ElFormItem>
        </div>

        <ElFormItem label="明细">
          <ElTable :data="form.items" border size="small">
            <ElTableColumn label="品名" min-width="160">
              <template #default="{ row }">
                <ElInput v-model="row.goods_name" @change="recalc" />
              </template>
            </ElTableColumn>
            <ElTableColumn label="数量" width="110">
              <template #default="{ row }">
                <ElInputNumber
                  v-model="row.quantity"
                  :min="0"
                  :precision="4"
                  controls-position="right"
                  @change="recalc"
                />
              </template>
            </ElTableColumn>
            <ElTableColumn label="单价" width="120">
              <template #default="{ row }">
                <ElInputNumber
                  v-model="row.price"
                  :min="0"
                  :precision="4"
                  controls-position="right"
                  @change="recalc"
                />
              </template>
            </ElTableColumn>
            <ElTableColumn label="税率%" width="100">
              <template #default="{ row }">
                <ElInputNumber
                  v-model="row.tax_rate"
                  :min="0"
                  :precision="2"
                  controls-position="right"
                  @change="recalc"
                />
              </template>
            </ElTableColumn>
            <ElTableColumn label="金额" width="100" align="right">
              <template #default="{ row }">{{ money(row.amount) }}</template>
            </ElTableColumn>
            <ElTableColumn label="税额" width="100" align="right">
              <template #default="{ row }">{{ money(row.tax_amount) }}</template>
            </ElTableColumn>
          </ElTable>
        </ElFormItem>

        <div class="text-right text-sm text-gray-600">
          不含税 {{ money(form.amount) }} / 税额 {{ money(form.tax_amount) }} / 价税合计
          {{ money(form.total_amount) }}
        </div>
        <ElFormItem label="备注" class="mt-3">
          <ElInput v-model="form.remark" type="textarea" :rows="2" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="dialogVisible = false">取消</ElButton>
        <ElButton type="primary" @click="submit">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
