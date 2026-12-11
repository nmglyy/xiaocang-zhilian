<script lang="ts" setup>
import type { HrEmployeeOption } from '#/api/core/hr-employee';
import type {
  HrEmployeeSocialProfile,
  HrSocialScheme,
} from '#/api/core/hr-social-scheme';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';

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
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import { getHrEmployeeOptionsApi } from '#/api/core/hr-employee';
import {
  createHrSocialSchemeApi,
  deleteHrSocialProfileApi,
  deleteHrSocialSchemeApi,
  getHrSocialProfileListApi,
  getHrSocialSchemeListApi,
  saveHrSocialProfileApi,
  updateHrSocialSchemeApi,
} from '#/api/core/hr-social-scheme';

defineOptions({ name: 'HrSocialScheme' });

const loading = ref(false);
const schemes = ref<HrSocialScheme[]>([]);
const profiles = ref<HrEmployeeSocialProfile[]>([]);
const empOptions = ref<HrEmployeeOption[]>([]);
const schemeDlg = ref(false);
const profileDlg = ref(false);
const editingSchemeId = ref<string | null>(null);

const schemeForm = reactive({
  code: '',
  name: '',
  social_personal_rate: 8,
  social_company_rate: 20,
  housing_personal_rate: 12,
  housing_company_rate: 12,
  is_active: true,
  remark: '',
});

const profileForm = reactive({
  employee_id: '',
  scheme_id: '',
  social_base: 0,
  housing_base: 0,
  remark: '',
});

async function load() {
  loading.value = true;
  try {
    const s = await getHrSocialSchemeListApi({ page: 1, pageSize: 100 });
    schemes.value = s.items || [];
    const p = await getHrSocialProfileListApi({ page: 1, pageSize: 100 });
    profiles.value = p.items || [];
  } catch {
    ElMessage.error('加载失败');
  } finally {
    loading.value = false;
  }
}

function openSchemeCreate() {
  editingSchemeId.value = null;
  Object.assign(schemeForm, {
    code: '',
    name: '',
    social_personal_rate: 8,
    social_company_rate: 20,
    housing_personal_rate: 12,
    housing_company_rate: 12,
    is_active: true,
    remark: '',
  });
  schemeDlg.value = true;
}

function openSchemeEdit(row: HrSocialScheme) {
  editingSchemeId.value = row.id || null;
  Object.assign(schemeForm, {
    code: row.code,
    name: row.name,
    social_personal_rate: Number(row.social_personal_rate),
    social_company_rate: Number(row.social_company_rate),
    housing_personal_rate: Number(row.housing_personal_rate),
    housing_company_rate: Number(row.housing_company_rate),
    is_active: row.is_active !== false,
    remark: row.remark || '',
  });
  schemeDlg.value = true;
}

async function submitScheme() {
  if (!schemeForm.name.trim()) {
    ElMessage.warning('请填写方案名称');
    return;
  }
  try {
    const payload = { ...schemeForm, code: schemeForm.code || undefined };
    if (editingSchemeId.value) {
      await updateHrSocialSchemeApi(editingSchemeId.value, payload);
    } else {
      await createHrSocialSchemeApi(payload);
    }
    ElMessage.success('方案已保存');
    schemeDlg.value = false;
    await load();
  } catch {
    ElMessage.error('保存方案失败');
  }
}

async function removeScheme(row: HrSocialScheme) {
  if (!row.id) return;
  await ElMessageBox.confirm(`确认删除方案 ${row.code}？`, '删除');
  await deleteHrSocialSchemeApi(row.id);
  ElMessage.success('已删除');
  await load();
}

function openProfile() {
  profileForm.employee_id = '';
  profileForm.scheme_id = schemes.value.find((s) => s.is_active)?.id || '';
  profileForm.social_base = 0;
  profileForm.housing_base = 0;
  profileForm.remark = '';
  profileDlg.value = true;
}

async function submitProfile() {
  if (!profileForm.employee_id || !profileForm.scheme_id) {
    ElMessage.warning('请选择员工与方案');
    return;
  }
  try {
    await saveHrSocialProfileApi({ ...profileForm });
    ElMessage.success('参保档案已保存');
    profileDlg.value = false;
    await load();
  } catch {
    ElMessage.error('保存失败');
  }
}

async function removeProfile(row: HrEmployeeSocialProfile) {
  if (!row.id) return;
  await ElMessageBox.confirm('确认删除该员工参保档案？', '删除');
  await deleteHrSocialProfileApi(row.id);
  ElMessage.success('已删除');
  await load();
}

onMounted(async () => {
  empOptions.value = (await getHrEmployeeOptionsApi()) || [];
  await load();
});
</script>

<template>
  <Page
    title="社保方案基数"
    description="H3-05 薄做：方案比例 × 员工基数 → 可回填计提草稿；非地区多险种引擎"
  >
    <div class="mb-3 flex gap-2">
      <ElButton type="primary" @click="openSchemeCreate">新建方案</ElButton>
      <ElButton @click="openProfile">员工参保</ElButton>
      <ElButton @click="load">刷新</ElButton>
    </div>

    <div class="mb-2 font-medium">费率方案</div>
    <ElTable v-loading="loading" :data="schemes" border class="mb-6">
      <ElTableColumn prop="code" label="编码" width="120" />
      <ElTableColumn prop="name" label="名称" min-width="140" />
      <ElTableColumn prop="social_personal_rate" label="个人社保%" width="100" />
      <ElTableColumn prop="social_company_rate" label="单位社保%" width="100" />
      <ElTableColumn prop="housing_personal_rate" label="个人公积%" width="100" />
      <ElTableColumn prop="housing_company_rate" label="单位公积%" width="100" />
      <ElTableColumn label="状态" width="90">
        <template #default="{ row }">
          <ElTag :type="row.is_active ? 'success' : 'info'">
            {{ row.is_active ? '启用' : '停用' }}
          </ElTag>
        </template>
      </ElTableColumn>
      <ElTableColumn label="操作" width="140" fixed="right">
        <template #default="{ row }">
          <ElButton link type="primary" @click="openSchemeEdit(row)">编辑</ElButton>
          <ElButton link type="danger" @click="removeScheme(row)">删除</ElButton>
        </template>
      </ElTableColumn>
    </ElTable>

    <div class="mb-2 font-medium">员工参保档案</div>
    <ElTable v-loading="loading" :data="profiles" border>
      <ElTableColumn prop="employee_code" label="工号" width="100" />
      <ElTableColumn prop="employee_name" label="姓名" width="100" />
      <ElTableColumn prop="scheme_name" label="方案" min-width="120" />
      <ElTableColumn prop="social_base" label="社保基数" width="110" />
      <ElTableColumn prop="housing_base" label="公积金基数" width="120" />
      <ElTableColumn prop="remark" label="备注" min-width="120" />
      <ElTableColumn label="操作" width="100" fixed="right">
        <template #default="{ row }">
          <ElButton link type="danger" @click="removeProfile(row)">删除</ElButton>
        </template>
      </ElTableColumn>
    </ElTable>

    <ElDialog
      v-model="schemeDlg"
      :title="editingSchemeId ? '编辑方案' : '新建方案'"
      width="520px"
    >
      <ElForm label-width="120px">
        <ElFormItem label="编码">
          <ElInput v-model="schemeForm.code" placeholder="可空自动编号" />
        </ElFormItem>
        <ElFormItem label="名称" required>
          <ElInput v-model="schemeForm.name" />
        </ElFormItem>
        <ElFormItem label="个人社保%">
          <ElInputNumber v-model="schemeForm.social_personal_rate" :min="0" :max="100" :precision="4" />
        </ElFormItem>
        <ElFormItem label="单位社保%">
          <ElInputNumber v-model="schemeForm.social_company_rate" :min="0" :max="100" :precision="4" />
        </ElFormItem>
        <ElFormItem label="个人公积%">
          <ElInputNumber v-model="schemeForm.housing_personal_rate" :min="0" :max="100" :precision="4" />
        </ElFormItem>
        <ElFormItem label="单位公积%">
          <ElInputNumber v-model="schemeForm.housing_company_rate" :min="0" :max="100" :precision="4" />
        </ElFormItem>
        <ElFormItem label="启用">
          <ElSwitch v-model="schemeForm.is_active" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="schemeForm.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="schemeDlg = false">取消</ElButton>
        <ElButton type="primary" @click="submitScheme">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="profileDlg" title="员工参保" width="480px">
      <ElForm label-width="110px">
        <ElFormItem label="员工" required>
          <ElSelect v-model="profileForm.employee_id" filterable style="width: 100%">
            <ElOption
              v-for="e in empOptions"
              :key="e.id"
              :label="`${e.code} ${e.name}`"
              :value="e.id"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="方案" required>
          <ElSelect v-model="profileForm.scheme_id" filterable style="width: 100%">
            <ElOption
              v-for="s in schemes.filter((x) => x.is_active)"
              :key="s.id"
              :label="`${s.code} ${s.name}`"
              :value="s.id!"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="社保基数">
          <ElInputNumber v-model="profileForm.social_base" :min="0" :precision="2" style="width: 100%" />
        </ElFormItem>
        <ElFormItem label="公积金基数">
          <ElInputNumber v-model="profileForm.housing_base" :min="0" :precision="2" style="width: 100%" />
        </ElFormItem>
        <ElFormItem label="备注">
          <ElInput v-model="profileForm.remark" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="profileDlg = false">取消</ElButton>
        <ElButton type="primary" @click="submitProfile">保存</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
