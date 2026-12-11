<script lang="ts" setup>
import type { CrmWecomContactWay, CrmWecomMaterial } from '#/api/core/crm';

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
  ElOption,
  ElSelect,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  batchActiveCrmWecomContactWayApi,
  copyCrmWecomContactWayApi,
  createCrmWecomContactWayApi,
  getCrmWecomContactWayListApi,
  getCrmWecomMaterialListApi,
  syncCrmWecomContactWayApi,
  updateCrmWecomContactWayApi,
} from '#/api/core/crm';

import CrmUserSelect from '../components/crm-user-select.vue';

defineOptions({ name: 'CrmWecomContactWay' });

const list = ref<CrmWecomContactWay[]>([]);
const materials = ref<CrmWecomMaterial[]>([]);
const selectedRows = ref<CrmWecomContactWay[]>([]);
const loading = ref(false);
const batching = ref(false);
const dialogVisible = ref(false);
const saving = ref(false);
const editingId = ref('');

const form = reactive({
  name: '',
  code: '',
  state: '',
  qr_code: '',
  wecom_userids: [] as string[],
  reception_strategy: 'assigned' as 'assigned' | 'round_robin',
  reception_daily_limit: undefined as number | undefined,
  owner_id: '' as string,
  lead_tag: '',
  skip_verify: true,
  welcome_enabled: false,
  welcome_material_id: '' as string,
  welcome_text: '',
  welcome_link_title: '',
  welcome_link_url: '',
  welcome_link_picurl: '',
  welcome_link_desc: '',
  sop_enabled: true,
  sop_create_task: true,
  sop_follow_hours: 24,
  sop_task_title: '',
  is_active: true,
  remark: '',
  sync_wecom: false,
});

function resetForm() {
  Object.assign(form, {
    name: '',
    code: '',
    state: '',
    qr_code: '',
    wecom_userids: [],
    reception_strategy: 'assigned',
    reception_daily_limit: undefined,
    owner_id: '',
    lead_tag: '',
    skip_verify: true,
    welcome_enabled: false,
    welcome_material_id: '',
    welcome_text: '',
    welcome_link_title: '',
    welcome_link_url: '',
    welcome_link_picurl: '',
    welcome_link_desc: '',
    sop_enabled: true,
    sop_create_task: true,
    sop_follow_hours: 24,
    sop_task_title: '',
    is_active: true,
    remark: '',
    sync_wecom: false,
  });
}

async function fetchMaterials() {
  try {
    materials.value = (await getCrmWecomMaterialListApi({ active_only: true })) || [];
  } catch {
    materials.value = [];
  }
}

async function fetchList() {
  try {
    loading.value = true;
    list.value = (await getCrmWecomContactWayListApi()) || [];
  } catch {
    list.value = [];
    ElMessage.error('加载活码失败');
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  editingId.value = '';
  resetForm();
  void fetchMaterials();
  dialogVisible.value = true;
}

function openEdit(row: CrmWecomContactWay) {
  editingId.value = row.id;
  Object.assign(form, {
    name: row.name,
    code: row.code,
    state: row.state,
    qr_code: row.qr_code || '',
    wecom_userids: [...(row.wecom_userids || [])],
    reception_strategy:
      row.reception_strategy === 'round_robin' ? 'round_robin' : 'assigned',
    reception_daily_limit: row.reception_daily_limit ?? undefined,
    owner_id: row.owner_id || '',
    lead_tag: row.lead_tag || '',
    skip_verify: row.skip_verify !== false,
    welcome_enabled: !!row.welcome_enabled,
    welcome_material_id: row.welcome_material_id || '',
    welcome_text: row.welcome_text || '',
    welcome_link_title: row.welcome_link_title || '',
    welcome_link_url: row.welcome_link_url || '',
    welcome_link_picurl: row.welcome_link_picurl || '',
    welcome_link_desc: row.welcome_link_desc || '',
    sop_enabled: row.sop_enabled !== false,
    sop_create_task: row.sop_create_task !== false,
    sop_follow_hours: row.sop_follow_hours || 24,
    sop_task_title: row.sop_task_title || '',
    is_active: row.is_active !== false,
    remark: row.remark || '',
    sync_wecom: false,
  });
  void fetchMaterials();
  dialogVisible.value = true;
}

function buildPayload() {
  const userids = (form.wecom_userids || [])
    .map((s) => String(s).trim())
    .filter(Boolean);
  return {
    name: form.name.trim(),
    code: form.code.trim(),
    state: (form.state || form.code).trim(),
    qr_code: form.qr_code.trim() || undefined,
    wecom_userids: userids,
    reception_strategy: form.reception_strategy,
    reception_daily_limit:
      form.reception_strategy === 'round_robin'
        ? form.reception_daily_limit || null
        : null,
    owner_id: (form.owner_id || '').trim() || undefined,
    lead_source: 'wecom',
    lead_tag: form.lead_tag.trim() || undefined,
    skip_verify: form.skip_verify,
    welcome_enabled: form.welcome_enabled,
    welcome_material_id: (form.welcome_material_id || '').trim() || null,
    welcome_text: form.welcome_text.trim(),
    welcome_link_title: form.welcome_link_title.trim() || undefined,
    welcome_link_url: form.welcome_link_url.trim() || undefined,
    welcome_link_picurl: form.welcome_link_picurl.trim() || undefined,
    welcome_link_desc: form.welcome_link_desc.trim() || undefined,
    is_active: form.is_active,
    remark: form.remark.trim() || undefined,
    sync_wecom: form.sync_wecom,
  };
}

async function handleSave() {
  if (!form.name.trim() || !form.code.trim()) {
    ElMessage.warning('请填写名称与渠道编码');
    return;
  }
  if (form.sync_wecom && !(form.wecom_userids || []).length) {
    ElMessage.warning('同步到企微时请至少选择一名接待员工（需已绑定企微 userid）');
    return;
  }
  const hasMaterial = !!(form.welcome_material_id || '').trim();
  const hasInline =
    !!form.welcome_text.trim() || !!form.welcome_link_url.trim();
  if (form.welcome_enabled && !hasMaterial && !hasInline) {
    ElMessage.warning('启用欢迎语时请选择素材，或填写文本/链接');
    return;
  }
  if (form.welcome_enabled && !form.skip_verify) {
    ElMessage.warning('欢迎语需开启「免验证」才能由企微下发 WelcomeCode');
  }
  try {
    saving.value = true;
    const payload = buildPayload();
    if (editingId.value) {
      await updateCrmWecomContactWayApi(editingId.value, payload);
    } else {
      await createCrmWecomContactWayApi(payload);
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

async function handleSync(row: CrmWecomContactWay) {
  try {
    await syncCrmWecomContactWayApi(row.id);
    ElMessage.success('已同步企微');
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '同步失败（可手工粘贴二维码 URL）');
  }
}

async function handleCopy(row: CrmWecomContactWay) {
  try {
    await copyCrmWecomContactWayApi(row.id);
    ElMessage.success('已复制为新活码（需重新同步企微）');
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '复制失败');
  }
}

function onSelectionChange(rows: CrmWecomContactWay[]) {
  selectedRows.value = rows || [];
}

async function handleBatchActive(isActive: boolean) {
  const ids = selectedRows.value.map((r) => r.id).filter(Boolean);
  if (!ids.length) {
    ElMessage.warning('请先勾选活码');
    return;
  }
  try {
    batching.value = true;
    await batchActiveCrmWecomContactWayApi(ids, isActive);
    ElMessage.success(isActive ? `已启用 ${ids.length} 条` : `已停用 ${ids.length} 条`);
    selectedRows.value = [];
    await fetchList();
  } catch (e: any) {
    ElMessage.error(e?.message || '批量操作失败');
  } finally {
    batching.value = false;
  }
}

function formatTime(val?: string | null) {
  if (!val) return '-';
  return String(val).replace('T', ' ').slice(0, 16);
}

function strategyLabel(row: CrmWecomContactWay) {
  return row.reception_strategy === 'round_robin' ? '轮询' : '全员';
}

onMounted(fetchList);
</script>

<template>
  <Page
    title="企微活码"
    description="渠道 State → 扫码建线索；欢迎语 / 轮询接待 / 加好友 SOP；可同步企微"
  >
    <ElCard shadow="never">
      <div class="mb-4 flex flex-wrap gap-2">
        <ElButton type="primary" :icon="Plus" @click="openCreate">新建活码</ElButton>
        <ElButton
          :disabled="!selectedRows.length"
          :loading="batching"
          @click="handleBatchActive(true)"
        >
          批量启用
        </ElButton>
        <ElButton
          :disabled="!selectedRows.length"
          :loading="batching"
          @click="handleBatchActive(false)"
        >
          批量停用
        </ElButton>
        <ElButton @click="fetchList">刷新</ElButton>
      </div>

      <ElTable
        v-loading="loading"
        :data="list"
        stripe
        border
        row-key="id"
        @selection-change="onSelectionChange"
      >
        <ElTableColumn type="selection" width="48" />
        <ElTableColumn prop="name" label="名称" min-width="140" />
        <ElTableColumn prop="code" label="渠道编码" width="120" />
        <ElTableColumn label="接待" width="90" align="center">
          <template #default="{ row }">
            <ElTag size="small" :type="row.reception_strategy === 'round_robin' ? 'warning' : 'info'">
              {{ strategyLabel(row) }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="当前接待" min-width="120" show-overflow-tooltip>
          <template #default="{ row }">
            {{
              row.reception_strategy === 'round_robin'
                ? row.active_reception_userid || '-'
                : (row.wecom_userids || []).length
                  ? `${(row.wecom_userids || []).length} 人`
                  : '-'
            }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="负责人" width="110" show-overflow-tooltip>
          <template #default="{ row }">
            {{ row.owner_name || row.owner_id || '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="欢迎语" width="120" align="center" show-overflow-tooltip>
          <template #default="{ row }">
            <ElTag :type="row.welcome_enabled ? 'success' : 'info'" size="small">
              {{
                row.welcome_enabled
                  ? row.welcome_material_name
                    ? `素材·${row.welcome_material_name}`
                    : '开'
                  : '关'
              }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="lead_count" label="获客数" width="80" align="right" />
        <ElTableColumn label="最近获客" width="150">
          <template #default="{ row }">
            {{ formatTime(row.last_lead_at) }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="状态" width="80" align="center">
          <template #default="{ row }">
            <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
              {{ row.is_active ? '启用' : '停用' }}
            </ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn label="二维码" min-width="120" show-overflow-tooltip>
          <template #default="{ row }">
            <a v-if="row.qr_code" :href="row.qr_code" target="_blank" rel="noreferrer">打开</a>
            <span v-else>-</span>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <ElButton link type="primary" size="small" @click="openEdit(row)">编辑</ElButton>
            <ElButton link type="warning" size="small" @click="handleCopy(row)">复制</ElButton>
            <ElButton link type="success" size="small" @click="handleSync(row)">同步企微</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </ElCard>

    <ElDialog
      v-model="dialogVisible"
      :title="editingId ? '编辑活码' : '新建活码'"
      width="640px"
      destroy-on-close
    >
      <ElForm label-width="120px">
        <ElFormItem label="名称" required>
          <ElInput v-model="form.name" />
        </ElFormItem>
        <ElFormItem label="渠道编码" required>
          <ElInput v-model="form.code" placeholder="如 store_a / offline_fair" />
        </ElFormItem>
        <ElFormItem label="企微 State">
          <ElInput v-model="form.state" placeholder="默认=渠道编码；回调 State 匹配" />
        </ElFormItem>
        <ElFormItem label="接待员工">
          <CrmUserSelect
            v-model="form.wecom_userids"
            multiple
            value-field="wecom_userid"
            only-wecom-bound
            placeholder="选择已绑定企微的员工（可多选）"
          />
        </ElFormItem>
        <ElFormItem label="接待策略">
          <ElSelect v-model="form.reception_strategy" style="width: 100%">
            <ElOption label="全部接待人（由企微分流）" value="assigned" />
            <ElOption label="轮询单人（扫码只挂当前员工）" value="round_robin" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem
          v-if="form.reception_strategy === 'round_robin'"
          label="每日上限"
        >
          <ElInputNumber
            v-model="form.reception_daily_limit"
            :min="1"
            :max="9999"
            controls-position="right"
            placeholder="空=不限制"
          />
          <div class="mt-1 text-xs text-gray-400">单人当日接待达上限后轮询跳过</div>
        </ElFormItem>
        <ElFormItem label="线索负责人">
          <CrmUserSelect
            v-model="form.owner_id"
            placeholder="扫码建线索时的默认负责人"
          />
        </ElFormItem>
        <ElFormItem label="自动标签">
          <ElInput v-model="form.lead_tag" placeholder="写入线索 intent / 客户 tags" />
        </ElFormItem>
        <ElFormItem label="免验证">
          <ElSwitch v-model="form.skip_verify" />
          <span class="ml-2 text-xs text-gray-400">欢迎语依赖免验证以获得 WelcomeCode</span>
        </ElFormItem>
        <ElFormItem label="启用欢迎语">
          <ElSwitch v-model="form.welcome_enabled" />
        </ElFormItem>
        <template v-if="form.welcome_enabled">
          <ElFormItem label="引用素材">
            <ElSelect
              v-model="form.welcome_material_id"
              clearable
              filterable
              placeholder="优先使用素材库内容；不选则用下方自定义"
              style="width: 100%"
            >
              <ElOption
                v-for="m in materials"
                :key="m.id"
                :label="`${m.name}（${m.msg_type === 'link' ? '链接' : m.msg_type === 'image' ? '图片' : '文本'}）`"
                :value="m.id"
              />
            </ElSelect>
          </ElFormItem>
          <ElFormItem label="欢迎语文本">
            <ElInput
              v-model="form.welcome_text"
              type="textarea"
              :rows="3"
              :disabled="!!form.welcome_material_id"
              placeholder="加好友后自动发送（需回调带 WelcomeCode）；选素材后可不填"
            />
          </ElFormItem>
          <ElFormItem label="链接标题">
            <ElInput
              v-model="form.welcome_link_title"
              :disabled="!!form.welcome_material_id"
              placeholder="可选"
            />
          </ElFormItem>
          <ElFormItem label="链接地址">
            <ElInput
              v-model="form.welcome_link_url"
              :disabled="!!form.welcome_material_id"
              placeholder="可选，https://..."
            />
          </ElFormItem>
          <ElFormItem label="链接封面">
            <ElInput
              v-model="form.welcome_link_picurl"
              :disabled="!!form.welcome_material_id"
              placeholder="可选，图片 URL"
            />
          </ElFormItem>
          <ElFormItem label="链接描述">
            <ElInput
              v-model="form.welcome_link_desc"
              :disabled="!!form.welcome_material_id"
              placeholder="可选"
            />
          </ElFormItem>
        </template>
        <ElFormItem label="加好友SOP">
          <ElSwitch v-model="form.sop_enabled" />
          <span class="ml-2 text-xs text-gray-400">加好友后自动建首跟待办 / 写下次跟进</span>
        </ElFormItem>
        <template v-if="form.sop_enabled">
          <ElFormItem label="创建跟进待办">
            <ElSwitch v-model="form.sop_create_task" />
          </ElFormItem>
          <ElFormItem label="时限(小时)">
            <ElInputNumber
              v-model="form.sop_follow_hours"
              :min="1"
              :max="720"
              controls-position="right"
            />
          </ElFormItem>
          <ElFormItem label="待办标题">
            <ElInput
              v-model="form.sop_task_title"
              placeholder="默认：企微新好友首跟"
            />
          </ElFormItem>
        </template>
        <ElFormItem label="二维码URL">
          <ElInput v-model="form.qr_code" placeholder="可手工粘贴企微后台二维码链接" />
        </ElFormItem>
        <ElFormItem label="启用">
          <ElSwitch v-model="form.is_active" />
        </ElFormItem>
        <ElFormItem label="同步到企微">
          <ElSwitch v-model="form.sync_wecom" />
          <span class="ml-2 text-xs text-gray-400">需配置 CorpSecret；失败仍可本地保存</span>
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
