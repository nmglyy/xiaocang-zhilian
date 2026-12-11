<script lang="ts" setup>
import type {
  CrmDedupeGroup,
  CrmLead,
  CrmLeadConvertInput,
  CrmLeadCreateInput,
  CrmStage,
} from '#/api/core/crm';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus, Search } from '@vben/icons';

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
  ElRadio,
  ElRadioGroup,
  ElSelect,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  convertCrmLeadApi,
  createCrmLeadApi,
  discardCrmLeadApi,
  getCrmDedupeCandidatesApi,
  getCrmLeadListApi,
  getCrmStageListApi,
  importCrmLeadsApi,
  mergeCrmLeadsApi,
} from '#/api/core/crm';

import CrmClientSelect from '../components/crm-client-select.vue';
import CrmDetailDrawer from '../components/crm-detail-drawer.vue';

defineOptions({ name: 'CrmLead' });

const detailVisible = ref(false);
const detailRecord = ref<CrmLead | null>(null);

const STATUS_LABELS: Record<string, string> = {
  open: '跟进中',
  converted: '已转化',
  discarded: '已废弃',
};

const SOURCE_LABELS: Record<string, string> = {
  manual: '手工录入',
  import: '导入',
  wecom: '企业微信',
  outbound: '外呼',
  referral: '转介绍',
  store: '门店',
  other: '其他',
};

const list = ref<CrmLead[]>([]);
const stages = ref<CrmStage[]>([]);
const loading = ref(false);
const total = ref(0);
const currentPage = ref(1);
const pageSize = ref(20);
const keyword = ref('');
const statusFilter = ref<string>();

const createVisible = ref(false);
const convertVisible = ref(false);
const importVisible = ref(false);
const saving = ref(false);
const currentLead = ref<CrmLead | null>(null);
const importText = ref('');
const importResult = ref<{ created?: number; skipped?: number; error_count?: number; errors?: any[] } | null>(null);

const createForm = reactive<CrmLeadCreateInput>({
  name: '',
  company: '',
  phone: '',
  email: '',
  source: 'manual',
  intent_category: '',
  budget: undefined,
  remark: '',
});

const convertForm = reactive({
  create_opportunity: true,
  opportunity_name: '',
  amount: undefined as number | undefined,
  stage_id: undefined as string | undefined,
  client_id: '',
  create_contact: true,
  contact_role: 'other',
  contact_as_primary: true,
});

const CONTACT_ROLE_LABELS: Record<string, string> = {
  decision: '决策人',
  buyer: '采购',
  finance: '财务',
  tech: '技术',
  other: '其他',
};

async function fetchList() {
  try {
    loading.value = true;
    const res = await getCrmLeadListApi({
      page: currentPage.value,
      pageSize: pageSize.value,
      keyword: keyword.value.trim() || undefined,
      status: statusFilter.value,
    });
    list.value = res.items || [];
    total.value = res.total || 0;
  } catch {
    ElMessage.error('加载线索失败');
  } finally {
    loading.value = false;
  }
}

async function fetchStages() {
  try {
    stages.value = (await getCrmStageListApi()) || [];
  } catch {
    stages.value = [];
  }
}

function openCreate() {
  Object.assign(createForm, {
    name: '',
    company: '',
    phone: '',
    email: '',
    source: 'manual',
    intent_category: '',
    budget: undefined,
    remark: '',
  });
  createVisible.value = true;
}

async function handleCreate() {
  if (!createForm.name.trim()) {
    ElMessage.warning('请填写线索名称');
    return;
  }
  try {
    saving.value = true;
    await createCrmLeadApi({
      ...createForm,
      name: createForm.name.trim(),
    });
    ElMessage.success('创建成功');
    createVisible.value = false;
    await fetchList();
  } catch {
    ElMessage.error('创建失败');
  } finally {
    saving.value = false;
  }
}

function openConvert(row: CrmLead) {
  currentLead.value = row;
  Object.assign(convertForm, {
    create_opportunity: true,
    opportunity_name: `${row.name} 商机`,
    amount: row.budget ? Number(row.budget) : undefined,
    stage_id: stages.value.find((s) => !s.is_won && !s.is_lost)?.id,
    client_id: row.client_id || '',
    create_contact: true,
    contact_role: 'other',
    contact_as_primary: true,
  });
  convertVisible.value = true;
}

function openDetail(row: CrmLead) {
  detailRecord.value = row;
  detailVisible.value = true;
}

async function handleConvert() {
  if (!currentLead.value) return;
  try {
    saving.value = true;
    const payload: CrmLeadConvertInput = {
      create_opportunity: convertForm.create_opportunity,
      opportunity_name: convertForm.opportunity_name,
      amount: convertForm.amount,
      stage_id: convertForm.stage_id,
      client_id: convertForm.client_id || undefined,
      create_contact: convertForm.create_contact,
      contact_role: convertForm.contact_role,
      contact_as_primary: convertForm.contact_as_primary,
    };
    const result = await convertCrmLeadApi(currentLead.value.id, payload);
    ElMessage.success(
      result.contact_id
        ? `转化成功，已写入联系人`
        : `转化成功，客户 ID: ${result.client_id}`,
    );
    convertVisible.value = false;
    await fetchList();
  } catch {
    ElMessage.error('转化失败');
  } finally {
    saving.value = false;
  }
}

async function handleDiscard(row: CrmLead) {
  try {
    const { value } = await ElMessageBox.prompt('请输入废弃原因', '废弃线索', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      inputPattern: /\S+/,
      inputErrorMessage: '废弃原因不能为空',
      type: 'warning',
    });
    await discardCrmLeadApi(row.id, value);
    ElMessage.success('已废弃');
    await fetchList();
  } catch {
    // cancel or error
  }
}

function openImport() {
  importText.value = '姓名,公司,手机,邮箱,来源,备注\n张三,某某公司,13800000000,,import,示例';
  importResult.value = null;
  importVisible.value = true;
}

function parseImportRows(text: string): Record<string, unknown>[] {
  const lines = text
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean);
  if (!lines.length) return [];
  const header = lines[0]!.split(/[,，\t]/).map((h) => h.trim().toLowerCase());
  const mapKey = (h: string) => {
    if (['姓名', 'name', '线索', '联系人'].includes(h)) return 'name';
    if (['公司', 'company'].includes(h)) return 'company';
    if (['手机', '电话', 'phone', 'mobile'].includes(h)) return 'phone';
    if (['邮箱', 'email'].includes(h)) return 'email';
    if (['来源', 'source'].includes(h)) return 'source';
    if (['备注', 'remark'].includes(h)) return 'remark';
    if (['预算', 'budget'].includes(h)) return 'budget';
    return h;
  };
  const keys = header.map(mapKey);
  const hasHeader = keys.includes('name');
  const dataLines = hasHeader ? lines.slice(1) : lines;
  const fixedKeys = hasHeader ? keys : ['name', 'company', 'phone', 'email', 'source', 'remark'];
  return dataLines.map((line) => {
    const cols = line.split(/[,，\t]/).map((c) => c.trim());
    const row: Record<string, unknown> = {};
    fixedKeys.forEach((k, i) => {
      if (cols[i]) row[k] = cols[i];
    });
    if (!row.name && cols[0]) row.name = cols[0];
    return row;
  });
}

async function handleImport() {
  const rows = parseImportRows(importText.value);
  if (!rows.length) {
    ElMessage.warning('请粘贴至少一行线索数据');
    return;
  }
  try {
    saving.value = true;
    importResult.value = await importCrmLeadsApi(rows);
    ElMessage.success(
      `导入完成：新建 ${importResult.value?.created ?? 0}，跳过 ${importResult.value?.skipped ?? 0}`,
    );
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '导入失败');
  } finally {
    saving.value = false;
  }
}

function handleSearch() {
  currentPage.value = 1;
  fetchList();
}

function handlePageChange(page: number) {
  currentPage.value = page;
  fetchList();
}

function handleSizeChange(size: number) {
  pageSize.value = size;
  currentPage.value = 1;
  fetchList();
}

function statusType(status: string) {
  if (status === 'open') return 'primary';
  if (status === 'converted') return 'success';
  return 'info';
}

const dedupeVisible = ref(false);
const dedupeLoading = ref(false);
const dedupeGroups = ref<CrmDedupeGroup[]>([]);
const dedupeMaster = ref<Record<number, string>>({});

async function openDedupe() {
  dedupeVisible.value = true;
  dedupeLoading.value = true;
  try {
    const data = await getCrmDedupeCandidatesApi('lead');
    dedupeGroups.value = data.leads || [];
    dedupeMaster.value = {};
    dedupeGroups.value.forEach((g, i) => {
      dedupeMaster.value[i] = g.members[0]?.lead_id || '';
    });
  } catch {
    dedupeGroups.value = [];
    ElMessage.error('加载疑似重复失败');
  } finally {
    dedupeLoading.value = false;
  }
}

async function handleMergeGroup(index: number) {
  const group = dedupeGroups.value[index];
  const masterId = dedupeMaster.value[index];
  if (!group || !masterId) return;
  const slaves = group.members.map((m) => m.lead_id || '').filter((id) => id && id !== masterId);
  try {
    await mergeCrmLeadsApi(masterId, slaves);
    ElMessage.success('已合并线索');
    await openDedupe();
    await fetchList();
  } catch {
    ElMessage.error('合并失败（仅管理员可操作）');
  }
}

onMounted(async () => {
  await Promise.all([fetchList(), fetchStages()]);
});
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none">
      <div class="mb-4 flex flex-wrap items-center gap-3">
        <ElSelect
          v-model="statusFilter"
          clearable
          placeholder="状态"
          style="width: 120px"
          @change="handleSearch"
        >
          <ElOption
            v-for="(label, value) in STATUS_LABELS"
            :key="value"
            :label="label"
            :value="value"
          />
        </ElSelect>
        <ElInput
          v-model="keyword"
          clearable
          placeholder="姓名 / 公司 / 手机"
          style="width: 220px"
          :prefix-icon="Search"
          @keyup.enter="handleSearch"
        />
        <ElButton type="primary" @click="handleSearch">查询</ElButton>
        <ElButton @click="openDedupe">疑似重复</ElButton>
        <ElButton @click="openImport">批量导入</ElButton>
        <ElButton :icon="Plus" type="primary" @click="openCreate">新建线索</ElButton>
      </div>

      <ElTable v-loading="loading" :data="list" stripe style="width: 100%">
        <ElTableColumn type="index" label="序号" width="60" />
        <ElTableColumn prop="name" label="线索名称" min-width="120">
          <template #default="{ row }">
            <ElButton link type="primary" @click="openDetail(row)">
              {{ row.name }}
            </ElButton>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="company" label="公司" min-width="120" />
        <ElTableColumn prop="phone" label="手机号" min-width="120" />
        <ElTableColumn label="来源" width="110">
          <template #default="{ row }">
            {{ SOURCE_LABELS[row.source] || row.source }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="状态" width="100" align="center">
          <template #default="{ row }">
            <ElTag :type="statusType(row.status)">
              {{ STATUS_LABELS[row.status] || row.status }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="budget" label="预算" width="100" align="right" />
        <ElTableColumn prop="owner_name" label="负责人" min-width="100" />
        <ElTableColumn prop="remark" label="备注" min-width="120" show-overflow-tooltip />
        <ElTableColumn label="操作" fixed="right" width="200" align="center">
          <template #default="{ row }">
            <ElButton link type="primary" @click="openDetail(row)">详情</ElButton>
            <template v-if="row.status === 'open'">
              <ElButton link type="primary" @click="openConvert(row)">转化</ElButton>
              <ElButton link type="danger" @click="handleDiscard(row)">废弃</ElButton>
            </template>
          </template>
        </ElTableColumn>
      </ElTable>

      <div class="mt-4 flex justify-end">
        <el-pagination
          :current-page="currentPage"
          :page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="total"
          background
          layout="total, sizes, prev, pager, next, jumper"
          @current-change="handlePageChange"
          @size-change="handleSizeChange"
        />
      </div>
    </ElCard>

    <ElDialog v-model="createVisible" title="新建线索" width="520px" destroy-on-close>
      <ElForm label-width="90px">
        <ElFormItem label="名称" required>
          <ElInput v-model="createForm.name" placeholder="联系人 / 线索名" />
        </ElFormItem>
        <ElFormItem label="公司">
          <ElInput v-model="createForm.company" />
        </ElFormItem>
        <ElFormItem label="手机">
          <ElInput v-model="createForm.phone" />
        </ElFormItem>
        <ElFormItem label="邮箱">
          <ElInput v-model="createForm.email" />
        </ElFormItem>
        <ElFormItem label="来源">
          <ElSelect v-model="createForm.source" style="width: 100%">
            <ElOption
              v-for="(label, value) in SOURCE_LABELS"
              :key="value"
              :label="label"
              :value="value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="意向品类">
          <ElInput v-model="createForm.intent_category" />
        </ElFormItem>
        <ElFormItem label="预算">
          <ElInputNumber v-model="createForm.budget" :min="0" :precision="2" style="width: 100%" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="createForm.remark" type="textarea" :rows="2" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="createVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="handleCreate">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="convertVisible" title="转化线索" width="520px" destroy-on-close>
      <ElForm label-width="110px">
        <ElFormItem label="合并客户">
          <CrmClientSelect
            v-model="convertForm.client_id"
            placeholder="留空则新建客户"
          />
        </ElFormItem>
        <ElFormItem label="创建商机">
          <ElSwitch v-model="convertForm.create_opportunity" />
        </ElFormItem>
        <ElFormItem label="写入联系人">
          <ElSwitch v-model="convertForm.create_contact" />
        </ElFormItem>
        <template v-if="convertForm.create_contact">
          <ElFormItem label="联系人角色">
            <ElSelect v-model="convertForm.contact_role" style="width: 100%">
              <ElOption
                v-for="(label, value) in CONTACT_ROLE_LABELS"
                :key="value"
                :label="label"
                :value="value"
              />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="设为主联系人">
            <ElSwitch v-model="convertForm.contact_as_primary" />
          </ElFormItem>
        </template>
        <template v-if="convertForm.create_opportunity">
          <ElFormItem label="商机名称">
            <ElInput v-model="convertForm.opportunity_name" />
          </ElFormItem>
          <ElFormItem label="预计金额">
            <ElInputNumber
              v-model="convertForm.amount"
              :min="0"
              :precision="2"
              style="width: 100%"
            />
          </ElFormItem>
          <ElFormItem label="商机阶段">
            <ElSelect v-model="convertForm.stage_id" clearable style="width: 100%">
              <ElOption
                v-for="s in stages.filter((x) => !x.is_won && !x.is_lost)"
                :key="s.id"
                :label="s.name"
                :value="s.id"
              />
            </ElSelect>
          </ElFormItem>
        </template>
      </ElForm>
      <template #footer>
        <ElButton @click="convertVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="saving" @click="handleConvert">确认转化</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="importVisible" title="批量导入线索" width="640px" destroy-on-close>
      <p class="mb-2 text-sm text-gray-500">
        每行一条，支持 CSV / 逗号 / Tab。首行可为表头（姓名,公司,手机,邮箱,来源,备注）。
      </p>
      <ElInput
        v-model="importText"
        type="textarea"
        :rows="10"
        placeholder="姓名,公司,手机,邮箱,来源,备注"
      />
      <div v-if="importResult" class="mt-3 text-sm">
        新建 {{ importResult.created ?? 0 }}，跳过 {{ importResult.skipped ?? 0 }}，错误
        {{ importResult.error_count ?? importResult.errors?.length ?? 0 }}
        <div
          v-if="importResult.errors?.length"
          class="mt-2 max-h-28 overflow-auto text-red-500"
        >
          <div v-for="(err, idx) in importResult.errors.slice(0, 10)" :key="idx">
            第 {{ err.row }} 行：{{ err.reason || err.phone }}
          </div>
        </div>
      </div>
      <template #footer>
        <ElButton @click="importVisible = false">关闭</ElButton>
        <ElButton type="primary" :loading="saving" @click="handleImport">开始导入</ElButton>
      </template>
    </ElDialog>

    <CrmDetailDrawer
      v-model="detailVisible"
      entity-type="lead"
      :record="detailRecord"
      @refreshed="fetchList"
    />

    <ElDialog v-model="dedupeVisible" title="疑似重复线索" width="640px" destroy-on-close>
      <div v-loading="dedupeLoading">
        <div v-if="!dedupeGroups.length" class="py-6 text-center text-gray-400">暂无疑似重复</div>
        <div v-for="(group, index) in dedupeGroups" :key="group.key" class="mb-4">
          <div class="mb-2 text-sm font-medium">同手机号：{{ group.key }}</div>
          <ElRadioGroup v-model="dedupeMaster[index]" class="flex flex-col items-start gap-2">
            <ElRadio v-for="m in group.members" :key="m.lead_id" :value="m.lead_id">
              {{ m.name }} / {{ m.company || '-' }} / {{ m.status }}
            </ElRadio>
          </ElRadioGroup>
          <ElButton class="mt-2" type="primary" size="small" @click="handleMergeGroup(index)">
            合并到所选主线索
          </ElButton>
        </div>
      </div>
    </ElDialog>
  </Page>
</template>
