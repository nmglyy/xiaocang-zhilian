<script lang="ts" setup>
import type {
  CrmAccount,
  CrmAccountCreateInput,
  CrmContact,
  CrmContactCreateInput,
  CrmDedupeGroup,
} from '#/api/core/crm';

import { onMounted, reactive, ref } from 'vue';
import { useRouter } from 'vue-router';

import { Page } from '@vben/common-ui';
import { Plus, Search } from '@vben/icons';

import {
  ElButton,
  ElCard,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElOption,
  ElSelect,
  ElRadio,
  ElRadioGroup,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  bindCrmWecomExternalApi,
  createCrmAccountApi,
  createCrmContactApi,
  deleteCrmContactApi,
  getCrmAccountListApi,
  getCrmContactsByClientApi,
  getCrmDedupeCandidatesApi,
  mergeCrmAccountsApi,
  setCrmAccountCollaboratorsApi,
  setCrmContactPrimaryApi,
  unbindCrmWecomExternalApi,
  updateCrmContactApi,
} from '#/api/core/crm';

import CrmClientSelect from '../components/crm-client-select.vue';
import CrmDetailDrawer from '../components/crm-detail-drawer.vue';
import CrmUserSelect from '../components/crm-user-select.vue';

defineOptions({ name: 'CrmAccount' });

const router = useRouter();
const detailVisible = ref(false);
const detailRecord = ref<CrmAccount | null>(null);
const STAGE_LABELS: Record<string, string> = {
  prospect: '潜客',
  intent: '意向',
  won: '成交',
  dormant: '沉睡',
  lost: '流失',
};

const POOL_LABELS: Record<string, string> = {
  private: '私海',
  public: '公海',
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

const ROLE_LABELS: Record<string, string> = {
  decision: '决策人',
  buyer: '采购',
  finance: '财务',
  tech: '技术',
  other: '其他',
};

const list = ref<CrmAccount[]>([]);
const loading = ref(false);
const total = ref(0);
const currentPage = ref(1);
const pageSize = ref(20);
const keyword = ref('');
const stageFilter = ref<string>();
const poolFilter = ref<string>();
const friendFilter = ref<string>();

const FRIEND_LABELS: Record<string, string> = {
  active: '好友正常',
  lost: '已流失',
};

const dialogVisible = ref(false);
const saving = ref(false);
const form = reactive<CrmAccountCreateInput>({
  client_id: '',
  source: 'manual',
  stage: 'prospect',
  pool_status: 'private',
  remark: '',
});

const wecomVisible = ref(false);
const wecomSaving = ref(false);
const wecomForm = reactive({
  client_id: '',
  client_name: '',
  external_userid: '',
  bound: false,
});

const collabVisible = ref(false);
const collabSaving = ref(false);
const collabRow = ref<CrmAccount | null>(null);
const collabIds = ref<string[]>([]);

const contactVisible = ref(false);
const contactLoading = ref(false);
const contactSaving = ref(false);
const contactRow = ref<CrmAccount | null>(null);
const contacts = ref<CrmContact[]>([]);
const contactEditVisible = ref(false);
const contactEditId = ref<string | null>(null);
const contactForm = reactive<CrmContactCreateInput>({
  client_id: '',
  name: '',
  phone: '',
  email: '',
  title: '',
  role: 'other',
  is_primary: false,
  remark: '',
});

async function fetchList() {
  try {
    loading.value = true;
    const res = await getCrmAccountListApi({
      page: currentPage.value,
      pageSize: pageSize.value,
      keyword: keyword.value.trim() || undefined,
      stage: stageFilter.value,
      pool_status: poolFilter.value,
      wecom_friend_status: friendFilter.value,
    });
    list.value = res.items || [];
    total.value = res.total || 0;
  } catch {
    ElMessage.error('加载客户档案失败');
  } finally {
    loading.value = false;
  }
}

function openCreate() {
  Object.assign(form, {
    client_id: '',
    source: 'manual',
    stage: 'prospect',
    pool_status: 'private',
    remark: '',
  });
  dialogVisible.value = true;
}

function openWecomBind(row: CrmAccount) {
  Object.assign(wecomForm, {
    client_id: row.client_id || '',
    client_name: row.client_name || '',
    external_userid: row.wecom_external_userid || '',
    bound: !!row.wecom_external_userid,
  });
  wecomVisible.value = true;
}

function openCollaborators(row: CrmAccount) {
  collabRow.value = row;
  collabIds.value = [...(row.collaborator_ids || [])];
  collabVisible.value = true;
}

async function openContacts(row: CrmAccount) {
  if (!row.client_id) {
    ElMessage.warning('客户未绑定');
    return;
  }
  contactRow.value = row;
  contactVisible.value = true;
  await fetchContacts();
}

async function fetchContacts() {
  const clientId = contactRow.value?.client_id;
  if (!clientId) return;
  try {
    contactLoading.value = true;
    contacts.value = (await getCrmContactsByClientApi(clientId)) || [];
  } catch {
    contacts.value = [];
    ElMessage.error('加载联系人失败');
  } finally {
    contactLoading.value = false;
  }
}

function openContactCreate() {
  const clientId = contactRow.value?.client_id;
  if (!clientId) return;
  contactEditId.value = null;
  Object.assign(contactForm, {
    client_id: clientId,
    name: '',
    phone: '',
    email: '',
    title: '',
    role: 'other',
    is_primary: contacts.value.length === 0,
    remark: '',
  });
  contactEditVisible.value = true;
}

function openContactEdit(c: CrmContact) {
  contactEditId.value = c.id;
  Object.assign(contactForm, {
    client_id: c.client_id || contactRow.value?.client_id || '',
    name: c.name,
    phone: c.phone || '',
    email: c.email || '',
    title: c.title || '',
    role: c.role || 'other',
    is_primary: !!c.is_primary,
    remark: c.remark || '',
  });
  contactEditVisible.value = true;
}

async function handleSaveContact() {
  if (!contactForm.name.trim()) {
    ElMessage.warning('请填写姓名');
    return;
  }
  try {
    contactSaving.value = true;
    const payload: CrmContactCreateInput = {
      ...contactForm,
      name: contactForm.name.trim(),
      phone: contactForm.phone || undefined,
      email: contactForm.email || undefined,
      title: contactForm.title || undefined,
      remark: contactForm.remark || undefined,
    };
    if (contactEditId.value) {
      await updateCrmContactApi(contactEditId.value, payload);
      ElMessage.success('已更新');
    } else {
      await createCrmContactApi(payload);
      ElMessage.success('已创建');
    }
    contactEditVisible.value = false;
    await fetchContacts();
  } catch {
    ElMessage.error('保存联系人失败');
  } finally {
    contactSaving.value = false;
  }
}

async function handleSetPrimary(c: CrmContact) {
  try {
    await setCrmContactPrimaryApi(c.id);
    ElMessage.success('已设为主联系人');
    await fetchContacts();
  } catch {
    ElMessage.error('设置失败');
  }
}

async function handleDeleteContact(c: CrmContact) {
  try {
    await deleteCrmContactApi(c.id);
    ElMessage.success('已删除');
    await fetchContacts();
  } catch {
    ElMessage.error('删除失败');
  }
}

async function handleSaveCollaborators() {
  if (!collabRow.value) return;
  try {
    collabSaving.value = true;
    await setCrmAccountCollaboratorsApi(collabRow.value.id, collabIds.value);
    ElMessage.success('协作人已更新');
    collabVisible.value = false;
    await fetchList();
  } catch {
    ElMessage.error('保存协作人失败（仅负责人或超管可改）');
  } finally {
    collabSaving.value = false;
  }
}

function open360(row: CrmAccount) {
  if (!row.client_id) return;
  void router.push({ path: '/crm/customer-360', query: { client_id: row.client_id } });
}

function openDetail(row: CrmAccount) {
  detailRecord.value = row;
  detailVisible.value = true;
}

async function handleWecomBind() {
  if (!wecomForm.client_id || !wecomForm.external_userid.trim()) {
    ElMessage.warning('请填写企微 external_userid');
    return;
  }
  try {
    wecomSaving.value = true;
    await bindCrmWecomExternalApi({
      client_id: wecomForm.client_id,
      external_userid: wecomForm.external_userid.trim(),
    });
    ElMessage.success('绑定成功');
    wecomVisible.value = false;
    await fetchList();
  } catch {
    ElMessage.error('绑定失败');
  } finally {
    wecomSaving.value = false;
  }
}

async function handleWecomUnbind() {
  if (!wecomForm.client_id) return;
  try {
    wecomSaving.value = true;
    await unbindCrmWecomExternalApi({ client_id: wecomForm.client_id });
    ElMessage.success('已解绑');
    wecomVisible.value = false;
    await fetchList();
  } catch {
    ElMessage.error('解绑失败');
  } finally {
    wecomSaving.value = false;
  }
}

async function handleSave() {
  if (!form.client_id) {
    ElMessage.warning('请选择客户');
    return;
  }
  try {
    saving.value = true;
    await createCrmAccountApi({
      ...form,
      client_id: form.client_id,
    });
    ElMessage.success('创建成功');
    dialogVisible.value = false;
    await fetchList();
  } catch {
    ElMessage.error('创建失败');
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

function formatTime(val?: string | null) {
  if (!val) return '-';
  return val.replace('T', ' ').slice(0, 16);
}

const dedupeVisible = ref(false);
const dedupeLoading = ref(false);
const dedupeGroups = ref<CrmDedupeGroup[]>([]);
const dedupeMaster = ref<Record<number, string>>({});
const REASON_LABELS: Record<string, string> = {
  phone: '同手机号',
  name: '同名称',
  wecom: '同企微',
};

async function openDedupe() {
  dedupeVisible.value = true;
  dedupeLoading.value = true;
  try {
    const data = await getCrmDedupeCandidatesApi('account');
    dedupeGroups.value = data.accounts || [];
    dedupeMaster.value = {};
    dedupeGroups.value.forEach((g, i) => {
      dedupeMaster.value[i] = g.members[0]?.client_id || '';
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
  const slaves = group.members
    .map((m) => m.client_id || '')
    .filter((id) => id && id !== masterId);
  if (!slaves.length) return;
  try {
    await mergeCrmAccountsApi(masterId, slaves);
    ElMessage.success('已合并到主客户');
    await openDedupe();
    await fetchList();
  } catch {
    ElMessage.error('合并失败（仅管理员可操作）');
  }
}

onMounted(fetchList);
</script>

<template>
  <Page auto-content-height>
    <ElCard shadow="never" style="border: none">
      <div class="mb-4 flex flex-wrap items-center gap-3">
        <ElSelect
          v-model="stageFilter"
          clearable
          placeholder="生命周期"
          style="width: 130px"
          @change="handleSearch"
        >
          <ElOption
            v-for="(label, value) in STAGE_LABELS"
            :key="value"
            :label="label"
            :value="value"
          />
        </ElSelect>
        <ElSelect
          v-model="poolFilter"
          clearable
          placeholder="公私海"
          style="width: 120px"
          @change="handleSearch"
        >
          <ElOption
            v-for="(label, value) in POOL_LABELS"
            :key="value"
            :label="label"
            :value="value"
          />
        </ElSelect>
        <ElSelect
          v-model="friendFilter"
          clearable
          placeholder="企微好友"
          style="width: 120px"
          @change="handleSearch"
        >
          <ElOption
            v-for="(label, value) in FRIEND_LABELS"
            :key="value"
            :label="label"
            :value="value"
          />
        </ElSelect>
        <ElInput
          v-model="keyword"
          clearable
          placeholder="客户名 / 手机 / 编号"
          style="width: 220px"
          :prefix-icon="Search"
          @keyup.enter="handleSearch"
        />
        <ElButton type="primary" @click="handleSearch">查询</ElButton>
        <ElButton @click="openDedupe">疑似重复</ElButton>
        <ElButton :icon="Plus" type="primary" @click="openCreate">绑定档案</ElButton>
      </div>

      <ElTable v-loading="loading" :data="list" stripe style="width: 100%">
        <ElTableColumn type="index" label="序号" width="60" />
        <ElTableColumn prop="client_name" label="客户名称" min-width="140">
          <template #default="{ row }">
            <ElButton link type="primary" @click="openDetail(row)">
              {{ row.client_name || '-' }}
            </ElButton>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="client_phone" label="手机号" min-width="120" />
        <ElTableColumn label="生命周期" width="100" align="center">
          <template #default="{ row }">
            <ElTag>{{ STAGE_LABELS[row.stage] || row.stage }}</ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="owner_name" label="负责人" min-width="100" />
        <ElTableColumn label="协作人" min-width="120" show-overflow-tooltip>
          <template #default="{ row }">
            {{ (row.collaborator_names || []).join('、') || '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="公私海" width="90" align="center">
          <template #default="{ row }">
            {{ POOL_LABELS[row.pool_status] || row.pool_status }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="来源" width="110" align="center">
          <template #default="{ row }">
            {{ SOURCE_LABELS[row.source] || row.source }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="企微好友" width="100" align="center">
          <template #default="{ row }">
            <template v-if="row.wecom_external_userid">
              <ElTag
                size="small"
                :type="row.wecom_friend_status === 'lost' ? 'danger' : 'success'"
              >
                {{ FRIEND_LABELS[row.wecom_friend_status || 'active'] || row.wecom_friend_status }}
              </ElTag>
            </template>
            <span v-else class="text-gray-400">未绑定</span>
          </template>
        </ElTableColumn>
        <ElTableColumn label="获客渠道" width="100" show-overflow-tooltip>
          <template #default="{ row }">
            {{ row.wecom_contact_way_code || '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="企微外部联系人" min-width="150" show-overflow-tooltip>
          <template #default="{ row }">
            {{ row.wecom_external_userid || '-' }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="下次跟进" min-width="140">
          <template #default="{ row }">
            {{ formatTime(row.next_follow_at) }}
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="340" fixed="right">
          <template #default="{ row }">
            <ElButton link type="primary" @click="openDetail(row)">详情</ElButton>
            <ElButton link type="primary" @click="openContacts(row)">联系人</ElButton>
            <ElButton link type="primary" @click="open360(row)">360</ElButton>
            <ElButton link type="primary" @click="openCollaborators(row)">协作人</ElButton>
            <ElButton link type="primary" @click="openWecomBind(row)">企微绑定</ElButton>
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

    <ElDialog v-model="dialogVisible" title="绑定 CRM 客户档案" width="480px" destroy-on-close>
      <ElForm label-width="100px">
        <ElFormItem label="客户" required>
          <CrmClientSelect v-model="form.client_id" />
        </ElFormItem>
        <ElFormItem label="来源">
          <ElSelect v-model="form.source" style="width: 100%">
            <ElOption
              v-for="(label, value) in SOURCE_LABELS"
              :key="value"
              :label="label"
              :value="value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="生命周期">
          <ElSelect v-model="form.stage" style="width: 100%">
            <ElOption
              v-for="(label, value) in STAGE_LABELS"
              :key="value"
              :label="label"
              :value="value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="公私海">
          <ElSelect v-model="form.pool_status" style="width: 100%">
            <ElOption
              v-for="(label, value) in POOL_LABELS"
              :key="value"
              :label="label"
              :value="value"
            />
          </ElSelect>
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

    <ElDialog
      v-model="wecomVisible"
      :title="`企微绑定 — ${wecomForm.client_name || wecomForm.client_id}`"
      width="480px"
      destroy-on-close
    >
      <ElForm label-width="130px">
        <ElFormItem label="external_userid" required>
          <ElInput
            v-model="wecomForm.external_userid"
            placeholder="企微外部联系人 ID"
            :disabled="wecomForm.bound"
          />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="wecomVisible = false">取消</ElButton>
        <ElButton
          v-if="wecomForm.bound"
          type="danger"
          :loading="wecomSaving"
          @click="handleWecomUnbind"
        >
          解绑
        </ElButton>
        <ElButton
          v-else
          type="primary"
          :loading="wecomSaving"
          @click="handleWecomBind"
        >
          绑定
        </ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="collabVisible"
      :title="`协作人 — ${collabRow?.client_name || ''}`"
      width="480px"
      destroy-on-close
    >
      <ElForm label-width="90px">
        <ElFormItem label="协作人">
          <CrmUserSelect v-model="collabIds" multiple placeholder="选择可协同跟进的同事" />
        </ElFormItem>
        <div class="text-xs text-gray-500">协作人可查看该客户档案；仅负责人或超管可修改。</div>
      </ElForm>
      <template #footer>
        <ElButton @click="collabVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="collabSaving" @click="handleSaveCollaborators">
          保存
        </ElButton>
      </template>
    </ElDialog>

    <ElDialog
      v-model="contactVisible"
      :title="`联系人 — ${contactRow?.client_name || ''}`"
      width="720px"
      destroy-on-close
    >
      <div class="mb-3 flex justify-end">
        <ElButton type="primary" :icon="Plus" @click="openContactCreate">新增联系人</ElButton>
      </div>
      <ElTable v-loading="contactLoading" :data="contacts" stripe>
        <ElTableColumn prop="name" label="姓名" min-width="100" />
        <ElTableColumn label="角色" width="90">
          <template #default="{ row }">
            {{ ROLE_LABELS[row.role] || row.role }}
          </template>
        </ElTableColumn>
        <ElTableColumn prop="title" label="职务" min-width="100" />
        <ElTableColumn prop="phone" label="手机" min-width="120" />
        <ElTableColumn prop="email" label="邮箱" min-width="140" show-overflow-tooltip />
        <ElTableColumn label="主联系人" width="90" align="center">
          <template #default="{ row }">
            <ElTag v-if="row.is_primary" type="success" size="small">主</ElTag>
            <span v-else>-</span>
          </template>
        </ElTableColumn>
        <ElTableColumn label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <ElButton link type="primary" @click="openContactEdit(row)">编辑</ElButton>
            <ElButton
              v-if="!row.is_primary"
              link
              type="primary"
              @click="handleSetPrimary(row)"
            >
              设为主
            </ElButton>
            <ElButton link type="danger" @click="handleDeleteContact(row)">删除</ElButton>
          </template>
        </ElTableColumn>
      </ElTable>
    </ElDialog>

    <ElDialog
      v-model="contactEditVisible"
      :title="contactEditId ? '编辑联系人' : '新增联系人'"
      width="480px"
      append-to-body
      destroy-on-close
    >
      <ElForm label-width="90px">
        <ElFormItem label="姓名" required>
          <ElInput v-model="contactForm.name" />
        </ElFormItem>
        <ElFormItem label="角色">
          <ElSelect v-model="contactForm.role" style="width: 100%">
            <ElOption
              v-for="(label, value) in ROLE_LABELS"
              :key="value"
              :label="label"
              :value="value"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="职务">
          <ElInput v-model="contactForm.title" />
        </ElFormItem>
        <ElFormItem label="手机">
          <ElInput v-model="contactForm.phone" />
        </ElFormItem>
        <ElFormItem label="邮箱">
          <ElInput v-model="contactForm.email" />
        </ElFormItem>
        <ElFormItem label="主联系人">
          <ElSwitch v-model="contactForm.is_primary" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="contactForm.remark" type="textarea" :rows="2" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="contactEditVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="contactSaving" @click="handleSaveContact">
          保存
        </ElButton>
      </template>
    </ElDialog>

    <CrmDetailDrawer
      v-model="detailVisible"
      entity-type="account"
      :record="detailRecord"
      @refreshed="fetchList"
    />

    <ElDialog v-model="dedupeVisible" title="疑似重复客户" width="720px" destroy-on-close>
      <div v-loading="dedupeLoading">
        <div v-if="!dedupeGroups.length" class="py-6 text-center text-gray-400">暂无疑似重复</div>
        <div v-for="(group, index) in dedupeGroups" :key="`${group.reason}-${group.key}`" class="mb-4">
          <div class="mb-2 text-sm font-medium">
            {{ REASON_LABELS[group.reason] || group.reason }}：{{ group.key }}
          </div>
          <ElRadioGroup v-model="dedupeMaster[index]" class="flex flex-col items-start gap-2">
            <ElRadio v-for="m in group.members" :key="m.client_id" :value="m.client_id">
              {{ m.name }}（{{ m.number || '-' }} / {{ m.phone || '无手机' }}）
            </ElRadio>
          </ElRadioGroup>
          <div class="mt-2">
            <ElButton type="primary" size="small" @click="handleMergeGroup(index)">
              合并到所选主客户
            </ElButton>
          </div>
        </div>
      </div>
    </ElDialog>
  </Page>
</template>
