<script lang="ts" setup>
import type { CrmSegment, CrmSegmentMember, CrmTagRule } from '#/api/core/crm';

import { onMounted, reactive, ref } from 'vue';

import { Page } from '@vben/common-ui';
import { Plus } from '@vben/icons';

import {
  ElButton,
  ElCard,
  ElCol,
  ElDialog,
  ElForm,
  ElFormItem,
  ElInput,
  ElInputNumber,
  ElMessage,
  ElOption,
  ElRow,
  ElSelect,
  ElSwitch,
  ElTable,
  ElTableColumn,
  ElTag,
} from 'element-plus';

import {
  createCrmSegmentApi,
  createCrmTagRuleApi,
  getCrmSegmentListApi,
  getCrmTagRuleListApi,
  issueCrmSegmentCouponApi,
  previewCrmSegmentByIdApi,
  runCrmTagRulesApi,
} from '#/api/core/crm';

defineOptions({ name: 'CrmSegment' });

const RULE_TYPE_LABELS: Record<string, string> = {
  dormant_days: '沉睡天数',
  min_orders: '累计订单',
  min_consumption: '累计消费',
  avg_order: '客单价',
  stage: '生命周期',
};

const rules = ref<CrmTagRule[]>([]);
const segments = ref<CrmSegment[]>([]);
const members = ref<CrmSegmentMember[]>([]);
const loading = ref(false);
const memberCount = ref(0);
/** 正式打标时是否回写企微（需映射 + 已绑客户） */
const syncWecomOnRun = ref(false);

const segmentVisible = ref(false);
const segmentSaving = ref(false);
const segmentForm = reactive({
  name: '',
  code: '',
  tags_any: '',
  stages: [] as string[],
  min_consumption: undefined as number | undefined,
  min_orders: undefined as number | undefined,
  dormant_days_gte: undefined as number | undefined,
  remark: '',
});

const couponVisible = ref(false);
const couponSaving = ref(false);
const couponSegmentId = ref('');
const couponForm = reactive({
  name: '',
  coupon_type: 'cash',
  discount_value: 10,
  min_amount: 0,
  start_date: '',
  end_date: '',
  max_usage: 1,
});

const ruleVisible = ref(false);
const ruleSaving = ref(false);
const ruleForm = reactive({
  code: '',
  name: '',
  rule_type: 'min_consumption',
  tag: '',
  param_value: 1000,
  also_set_stage: '',
  remove_if_unmatched: true,
});

async function fetchAll() {
  try {
    loading.value = true;
    const [r, s] = await Promise.all([getCrmTagRuleListApi(), getCrmSegmentListApi()]);
    rules.value = r || [];
    segments.value = s || [];
  } catch {
    ElMessage.error('加载失败');
  } finally {
    loading.value = false;
  }
}

async function handleRunRules(dryRun: boolean) {
  try {
    loading.value = true;
    const res: any = await runCrmTagRulesApi(dryRun, 5000, {
      sync_wecom: !dryRun && syncWecomOnRun.value,
    });
    const data = res?.data || res;
    const wecom = data?.wecom || {};
    let msg = `${dryRun ? '预演' : '执行'}完成：扫描 ${data?.scanned ?? '-'}，打标 ${data?.tagged ?? '-'}，移除 ${data?.removed ?? '-'}`;
    if (!dryRun && syncWecomOnRun.value) {
      msg += `；企微推送 ${wecom.pushed ?? 0}，跳过 ${wecom.skipped ?? 0}，失败 ${wecom.failed ?? 0}`;
    }
    const unmapped = data?.unmapped_rule_tags || [];
    if (unmapped.length) {
      msg += `；未映射标签：${unmapped.join('、')}`;
    }
    ElMessage.success(msg);
    if (!dryRun) await fetchAll();
  } catch (e: any) {
    ElMessage.error(e?.message || '执行失败');
  } finally {
    loading.value = false;
  }
}

function openCreateSegment() {
  Object.assign(segmentForm, {
    name: '',
    code: '',
    tags_any: '沉睡',
    stages: [],
    min_consumption: undefined,
    min_orders: undefined,
    dormant_days_gte: 60,
    remark: '',
  });
  segmentVisible.value = true;
}

function buildFilters() {
  const filters: Record<string, unknown> = {};
  const tags = segmentForm.tags_any
    .split(/[,，\s]+/)
    .map((s) => s.trim())
    .filter(Boolean);
  if (tags.length) filters.tags_any = tags;
  if (segmentForm.stages.length) filters.stages = segmentForm.stages;
  if (segmentForm.min_consumption != null) filters.min_consumption = segmentForm.min_consumption;
  if (segmentForm.min_orders != null) filters.min_orders = segmentForm.min_orders;
  if (segmentForm.dormant_days_gte != null) filters.dormant_days_gte = segmentForm.dormant_days_gte;
  return filters;
}

async function handleSaveSegment() {
  if (!segmentForm.name.trim() || !segmentForm.code.trim()) {
    ElMessage.warning('请填写名称与编码');
    return;
  }
  try {
    segmentSaving.value = true;
    await createCrmSegmentApi({
      name: segmentForm.name.trim(),
      code: segmentForm.code.trim(),
      filters: buildFilters(),
      remark: segmentForm.remark || undefined,
    });
    ElMessage.success('分群已创建');
    segmentVisible.value = false;
    await fetchAll();
  } catch (e: any) {
    ElMessage.error(e?.message || '创建失败');
  } finally {
    segmentSaving.value = false;
  }
}

async function handlePreview(row: CrmSegment) {
  try {
    loading.value = true;
    const res: any = await previewCrmSegmentByIdApi(row.id, 100);
    const data = res?.data || res;
    members.value = data?.items || [];
    memberCount.value = data?.count || 0;
    ElMessage.success(`匹配 ${memberCount.value} 人`);
  } catch (e: any) {
    ElMessage.error(e?.message || '预览失败');
  } finally {
    loading.value = false;
  }
}

function openCoupon(row: CrmSegment) {
  couponSegmentId.value = row.id;
  const now = new Date();
  const end = new Date(now.getTime() + 30 * 86400000);
  const fmt = (d: Date) => d.toISOString().slice(0, 19);
  Object.assign(couponForm, {
    name: `${row.name}-券`,
    coupon_type: 'cash',
    discount_value: 10,
    min_amount: 0,
    start_date: fmt(now),
    end_date: fmt(end),
    max_usage: 1,
  });
  couponVisible.value = true;
}

async function handleIssueCoupon() {
  if (!couponForm.name.trim()) {
    ElMessage.warning('请填写券名');
    return;
  }
  try {
    couponSaving.value = true;
    const res: any = await issueCrmSegmentCouponApi(couponSegmentId.value, {
      ...couponForm,
      discount_value: Number(couponForm.discount_value),
      min_amount: Number(couponForm.min_amount || 0),
    });
    const data = res?.data || res;
    ElMessage.success(`已发券 ${data?.count ?? '-'} 张`);
    couponVisible.value = false;
  } catch (e: any) {
    ElMessage.error(e?.message || '发券失败');
  } finally {
    couponSaving.value = false;
  }
}

function openCreateRule() {
  Object.assign(ruleForm, {
    code: '',
    name: '',
    rule_type: 'min_consumption',
    tag: '',
    param_value: 1000,
    also_set_stage: '',
    remove_if_unmatched: true,
  });
  ruleVisible.value = true;
}

function ruleParams() {
  if (ruleForm.rule_type === 'dormant_days') return { days: ruleForm.param_value };
  if (ruleForm.rule_type === 'stage') return { stage: String(ruleForm.param_value) };
  return { min: ruleForm.param_value };
}

async function handleSaveRule() {
  if (!ruleForm.code.trim() || !ruleForm.name.trim() || !ruleForm.tag.trim()) {
    ElMessage.warning('请填写编码/名称/标签');
    return;
  }
  try {
    ruleSaving.value = true;
    await createCrmTagRuleApi({
      code: ruleForm.code.trim(),
      name: ruleForm.name.trim(),
      rule_type: ruleForm.rule_type,
      tag: ruleForm.tag.trim(),
      params: ruleParams(),
      also_set_stage: ruleForm.also_set_stage || undefined,
      remove_if_unmatched: ruleForm.remove_if_unmatched,
      is_active: true,
      sort: 50,
    });
    ElMessage.success('规则已创建');
    ruleVisible.value = false;
    await fetchAll();
  } catch (e: any) {
    ElMessage.error(e?.message || '创建失败');
  } finally {
    ruleSaving.value = false;
  }
}

onMounted(fetchAll);
</script>

<template>
  <Page title="标签分群" description="自动标签规则 + 客户分群 + POS 发券（C-20）">
    <ElRow :gutter="16">
      <ElCol :xs="24" :lg="12" class="mb-4">
        <ElCard shadow="never" header="自动标签规则">
          <div class="mb-3 flex flex-wrap items-center gap-2">
            <ElButton type="primary" :icon="Plus" @click="openCreateRule">新建规则</ElButton>
            <ElButton @click="handleRunRules(true)">预演</ElButton>
            <ElButton type="warning" @click="handleRunRules(false)">正式打标</ElButton>
            <ElButton @click="fetchAll">刷新</ElButton>
            <span class="ml-1 flex items-center gap-1 text-xs text-gray-500">
              <ElSwitch v-model="syncWecomOnRun" size="small" />
              同步写入企微
            </span>
          </div>
          <ElTable v-loading="loading" :data="rules" size="small" stripe border>
            <ElTableColumn prop="name" label="规则" min-width="140" />
            <ElTableColumn label="类型" width="100">
              <template #default="{ row }">
                {{ RULE_TYPE_LABELS[row.rule_type] || row.rule_type }}
              </template>
            </ElTableColumn>
            <ElTableColumn prop="tag" label="标签" width="100" />
            <ElTableColumn label="启用" width="70" align="center">
              <template #default="{ row }">
                <ElTag :type="row.is_active ? 'success' : 'info'" size="small">
                  {{ row.is_active ? '是' : '否' }}
                </ElTag>
              </template>
            </ElTableColumn>
          </ElTable>
        </ElCard>
      </ElCol>

      <ElCol :xs="24" :lg="12" class="mb-4">
        <ElCard shadow="never" header="客户分群">
          <div class="mb-3">
            <ElButton type="primary" :icon="Plus" @click="openCreateSegment">新建分群</ElButton>
          </div>
          <ElTable v-loading="loading" :data="segments" size="small" stripe border>
            <ElTableColumn prop="name" label="分群" min-width="120" />
            <ElTableColumn prop="code" label="编码" width="110" />
            <ElTableColumn prop="last_member_count" label="最近人数" width="90" align="right" />
            <ElTableColumn label="操作" width="160" fixed="right">
              <template #default="{ row }">
                <ElButton link type="primary" size="small" @click="handlePreview(row)">预览</ElButton>
                <ElButton link type="success" size="small" @click="openCoupon(row)">发券</ElButton>
              </template>
            </ElTableColumn>
          </ElTable>
        </ElCard>
      </ElCol>
    </ElRow>

    <ElCard shadow="never" :header="`分群成员预览（${memberCount}）`">
      <ElTable :data="members" size="small" stripe border empty-text="先点分群「预览」">
        <ElTableColumn prop="client_name" label="客户" min-width="120" />
        <ElTableColumn prop="client_phone" label="手机" width="120" />
        <ElTableColumn prop="stage" label="生命周期" width="90" />
        <ElTableColumn label="标签" min-width="160">
          <template #default="{ row }">
            <ElTag v-for="t in row.tags || []" :key="t" size="small" class="mr-1">{{ t }}</ElTag>
          </template>
        </ElTableColumn>
        <ElTableColumn prop="total_orders" label="订单" width="70" align="right" />
        <ElTableColumn prop="total_consumption" label="消费" width="100" align="right" />
      </ElTable>
    </ElCard>

    <ElDialog v-model="segmentVisible" title="新建分群" width="520px" destroy-on-close>
      <ElForm label-width="110px">
        <ElFormItem label="名称" required>
          <ElInput v-model="segmentForm.name" />
        </ElFormItem>
        <ElFormItem label="编码" required>
          <ElInput v-model="segmentForm.code" placeholder="如 dormant_60" />
        </ElFormItem>
        <ElFormItem label="标签(任一)">
          <ElInput v-model="segmentForm.tags_any" placeholder="逗号分隔，如 沉睡,高价值" />
        </ElFormItem>
        <ElFormItem label="生命周期">
          <ElSelect v-model="segmentForm.stages" multiple clearable class="!w-full">
            <ElOption label="潜客" value="prospect" />
            <ElOption label="意向" value="intent" />
            <ElOption label="成交" value="won" />
            <ElOption label="沉睡" value="dormant" />
            <ElOption label="流失" value="lost" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="最低消费">
          <ElInputNumber v-model="segmentForm.min_consumption" :min="0" class="!w-full" />
        </ElFormItem>
        <ElFormItem label="最低订单数">
          <ElInputNumber v-model="segmentForm.min_orders" :min="0" class="!w-full" />
        </ElFormItem>
        <ElFormItem label="沉睡天数≥">
          <ElInputNumber v-model="segmentForm.dormant_days_gte" :min="0" class="!w-full" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="segmentVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="segmentSaving" @click="handleSaveSegment">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="ruleVisible" title="新建标签规则" width="520px" destroy-on-close>
      <ElForm label-width="110px">
        <ElFormItem label="编码" required>
          <ElInput v-model="ruleForm.code" />
        </ElFormItem>
        <ElFormItem label="名称" required>
          <ElInput v-model="ruleForm.name" />
        </ElFormItem>
        <ElFormItem label="类型">
          <ElSelect v-model="ruleForm.rule_type" class="!w-full">
            <ElOption
              v-for="(label, key) in RULE_TYPE_LABELS"
              :key="key"
              :label="label"
              :value="key"
            />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="阈值/阈值">
          <ElInputNumber v-model="ruleForm.param_value" :min="0" class="!w-full" />
        </ElFormItem>
        <ElFormItem label="标签" required>
          <ElInput v-model="ruleForm.tag" />
        </ElFormItem>
        <ElFormItem label="同步生命周期">
          <ElSelect v-model="ruleForm.also_set_stage" clearable class="!w-full">
            <ElOption label="沉睡" value="dormant" />
            <ElOption label="成交" value="won" />
            <ElOption label="流失" value="lost" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="不满足移除">
          <ElSwitch v-model="ruleForm.remove_if_unmatched" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="ruleVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="ruleSaving" @click="handleSaveRule">保存</ElButton>
      </template>
    </ElDialog>

    <ElDialog v-model="couponVisible" title="分群发券（POS）" width="520px" destroy-on-close>
      <p class="mb-3 text-sm text-gray-500">写入 PosCoupon，不改库存；仅管理员可操作。</p>
      <ElForm label-width="110px">
        <ElFormItem label="券名称" required>
          <ElInput v-model="couponForm.name" />
        </ElFormItem>
        <ElFormItem label="类型">
          <ElSelect v-model="couponForm.coupon_type" class="!w-full">
            <ElOption label="现金券" value="cash" />
            <ElOption label="折扣券" value="discount" />
          </ElSelect>
        </ElFormItem>
        <ElFormItem label="面额/折扣">
          <ElInputNumber v-model="couponForm.discount_value" :min="0" class="!w-full" />
        </ElFormItem>
        <ElFormItem label="最低消费">
          <ElInputNumber v-model="couponForm.min_amount" :min="0" class="!w-full" />
        </ElFormItem>
        <ElFormItem label="开始时间">
          <ElInput v-model="couponForm.start_date" placeholder="YYYY-MM-DDTHH:mm:ss" />
        </ElFormItem>
        <ElFormItem label="结束时间">
          <ElInput v-model="couponForm.end_date" placeholder="YYYY-MM-DDTHH:mm:ss" />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <ElButton @click="couponVisible = false">取消</ElButton>
        <ElButton type="primary" :loading="couponSaving" @click="handleIssueCoupon">发放</ElButton>
      </template>
    </ElDialog>
  </Page>
</template>
