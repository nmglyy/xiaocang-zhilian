<script lang="ts" setup>
import type { HrHeadcountQuota, HrWageYearCap } from '#/api/core/hr-headcount';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElMessageBox,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  deleteHrHeadcountApi,
  deleteHrWageCapApi,
  getHrControlStrategyApi,
  getHrHeadcountListApi,
  getHrWageCapListApi,
  upsertHrHeadcountApi,
  upsertHrWageCapApi,
} from '#/api/core/hr-headcount';

defineOptions({ name: 'HrHeadcount' });

const loading = ref(false);
const quotas = ref<HrHeadcountQuota[]>([]);
const caps = ref<HrWageYearCap[]>([]);
const strategy = ref({ headcount_over_mode: 'none', wage_cap_mode: 'none' });

const hcForm = reactive({
  dept_id: '',
  post_id: '',
  quota: 1,
});
const wageForm = reactive({
  year: new Date().getFullYear(),
  amount: 0,
});

async function load() {
  loading.value = true;
  try {
    quotas.value = (await getHrHeadcountListApi()) || [];
    const wageRes = await getHrWageCapListApi({ page: 1, pageSize: 50 });
    caps.value = wageRes.items || [];
    strategy.value = (await getHrControlStrategyApi()) || strategy.value;
  } catch {
    ElMessage.error('加载失败');
  } finally {
    loading.value = false;
  }
}

async function saveQuota() {
  if (!hcForm.dept_id.trim()) {
    ElMessage.warning('请填写部门ID');
    return;
  }
  try {
    await upsertHrHeadcountApi({
      dept_id: hcForm.dept_id.trim(),
      post_id: hcForm.post_id.trim() || null,
      quota: hcForm.quota,
    });
    ElMessage.success('编制已保存');
    await load();
  } catch {
    ElMessage.error('保存编制失败');
  }
}

async function removeQuota(row: HrHeadcountQuota) {
  if (!row.id) return;
  await ElMessageBox.confirm('确认删除该编制？', '提示');
  await deleteHrHeadcountApi(row.id);
  ElMessage.success('已删除');
  await load();
}

async function saveWage() {
  try {
    await upsertHrWageCapApi({
      year: wageForm.year,
      amount: wageForm.amount,
    });
    ElMessage.success('总额已保存');
    await load();
  } catch {
    ElMessage.error('保存总额失败');
  }
}

async function removeWage(row: HrWageYearCap) {
  if (!row.id) return;
  await ElMessageBox.confirm('确认删除该年度总额？', '提示');
  await deleteHrWageCapApi(row.id);
  ElMessage.success('已删除');
  await load();
}

onMounted(load);
</script>

<template>
  <Page
    title="编制与总额"
    description="编制占用与工资总额管控位；策略默认关闭，可在系统配置 hr 分组开启 warn/block"
  >
    <div class="mb-4 flex flex-wrap gap-3 text-sm">
      <span>
        超编策略
        <ElTag class="ml-1">{{ strategy.headcount_over_mode }}</ElTag>
      </span>
      <span>
        总额策略
        <ElTag class="ml-1">{{ strategy.wage_cap_mode }}</ElTag>
      </span>
      <ElButton size="small" @click="load">刷新</ElButton>
    </div>

    <h3 class="mb-2 text-base font-medium">编制</h3>
    <ElForm inline class="mb-3">
      <ElFormItem label="部门ID">
        <ElInput v-model="hcForm.dept_id" style="width: 220px" />
      </ElFormItem>
      <ElFormItem label="岗位ID">
        <ElInput v-model="hcForm.post_id" style="width: 220px" placeholder="可空" />
      </ElFormItem>
      <ElFormItem label="编制数">
        <ElInputNumber v-model="hcForm.quota" :min="0" />
      </ElFormItem>
      <ElFormItem>
        <ElButton type="primary" @click="saveQuota">保存编制</ElButton>
      </ElFormItem>
    </ElForm>
    <ElTable v-loading="loading" :data="quotas" border class="mb-8">
      <ElTableColumn prop="dept_name" label="部门" min-width="140" />
      <ElTableColumn prop="post_name" label="岗位" min-width="120" />
      <ElTableColumn prop="quota" label="编制" width="90" />
      <ElTableColumn prop="occupied" label="占用" width="90" />
      <ElTableColumn prop="available" label="余量" width="90" />
      <ElTableColumn prop="over" label="超编" width="90" />
      <ElTableColumn label="操作" width="100" fixed="right">
        <template #default="{ row }">
          <ElButton link type="danger" @click="removeQuota(row)">删除</ElButton>
        </template>
      </ElTableColumn>
    </ElTable>

    <h3 class="mb-2 text-base font-medium">年度工资总额</h3>
    <ElForm inline class="mb-3">
      <ElFormItem label="年度">
        <ElInputNumber v-model="wageForm.year" :min="2000" :max="2100" />
      </ElFormItem>
      <ElFormItem label="上限">
        <ElInputNumber v-model="wageForm.amount" :min="0" :precision="2" />
      </ElFormItem>
      <ElFormItem>
        <ElButton type="primary" @click="saveWage">保存总额</ElButton>
      </ElFormItem>
    </ElForm>
    <ElTable v-loading="loading" :data="caps" border>
      <ElTableColumn prop="year" label="年度" width="100" />
      <ElTableColumn prop="amount" label="上限" width="140" />
      <ElTableColumn prop="posted_total" label="已计提过账" width="140" />
      <ElTableColumn prop="remark" label="备注" min-width="160" />
      <ElTableColumn label="操作" width="100" fixed="right">
        <template #default="{ row }">
          <ElButton link type="danger" @click="removeWage(row)">删除</ElButton>
        </template>
      </ElTableColumn>
    </ElTable>
  </Page>
</template>
