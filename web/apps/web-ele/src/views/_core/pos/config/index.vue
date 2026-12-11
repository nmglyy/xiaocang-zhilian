<script lang="ts" setup>
import { computed, onMounted, ref } from 'vue';

import { Page } from '@vben/common-ui';

import {
  ElButton,
  ElCard,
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
} from 'element-plus';

import {
  getPosSystemConfigApi,
  updatePosSystemConfigApi,
  type PosLevelPointsRule,
  type PosSystemConfigUpdateInput,
} from '#/api/pos';

defineOptions({ name: 'PosConfigManager' });

const loading = ref(false);
const saving = ref(false);
const roundingOptions = [
  { label: '向下取整', value: 'floor' },
  { label: '四舍五入', value: 'round' },
  { label: '向上取整', value: 'ceil' },
];

const defaultLevelRules = (): PosLevelPointsRule[] => [
  { level: 'normal', label: '普通会员', ratio: 1 },
  { level: 'silver', label: '银卡会员', ratio: 1 },
  { level: 'gold', label: '金卡会员', ratio: 1 },
  { level: 'platinum', label: '白金会员', ratio: 1 },
  { level: 'diamond', label: '钻石会员', ratio: 1 },
];

const formData = ref<PosSystemConfigUpdateInput>({
  name: 'POS默认配置',
  enable_member_discount: true,
  enable_coupon: true,
  enable_points: true,
  enable_refund: true,
  default_tax_rate: 0,
  enable_inventory_check: true,
  amount_per_point: 1,
  deduction_amount_per_point: 1,
  points_rounding_rule: 'floor',
  enable_level_points_ratio: false,
  level_points_rules: defaultLevelRules(),
  require_auth_price_change: true,
  price_change_auth_min_diff: 0.01,
  require_auth_large_refund: true,
  large_refund_auth_amount: 100,
});

const levelRuleMap = computed(() => new Map(formData.value.level_points_rules.map((item) => [item.level, item])));
const levelRows = computed<PosLevelPointsRule[]>(() => {
  return ['normal', 'silver', 'gold', 'platinum', 'diamond'].map((level) => {
    return levelRuleMap.value.get(level) || { level, label: level, ratio: 1 };
  });
});

function normalizeLevelRules(rules: PosLevelPointsRule[]) {
  const defaults = defaultLevelRules();
  formData.value.level_points_rules = defaults.map((item) => {
    const matched = rules.find((rule) => rule.level === item.level);
    return {
      level: item.level,
      label: String(matched?.label ?? item.label),
      ratio: Number(matched?.ratio ?? item.ratio),
    };
  });
}

async function fetchConfig() {
  loading.value = true;
  try {
    const data = await getPosSystemConfigApi();
    formData.value = {
      name: data.name,
      enable_member_discount: data.enable_member_discount,
      enable_coupon: data.enable_coupon,
      enable_points: data.enable_points,
      enable_refund: data.enable_refund,
      default_tax_rate: data.default_tax_rate,
      enable_inventory_check: data.enable_inventory_check,
      amount_per_point: data.amount_per_point,
      deduction_amount_per_point: data.deduction_amount_per_point,
      points_rounding_rule: data.points_rounding_rule,
      enable_level_points_ratio: data.enable_level_points_ratio,
      level_points_rules: Array.isArray(data.level_points_rules) ? data.level_points_rules : defaultLevelRules(),
      require_auth_price_change: data.require_auth_price_change ?? true,
      price_change_auth_min_diff: data.price_change_auth_min_diff ?? 0.01,
      require_auth_large_refund: data.require_auth_large_refund ?? true,
      large_refund_auth_amount: data.large_refund_auth_amount ?? 100,
      walk_in_client_id: data.walk_in_client_id,
    };
    normalizeLevelRules(formData.value.level_points_rules);
  } finally {
    loading.value = false;
  }
}

async function handleSave() {
  saving.value = true;
  try {
    normalizeLevelRules(formData.value.level_points_rules);
    await updatePosSystemConfigApi({
      ...formData.value,
      amount_per_point: Number(formData.value.amount_per_point || 1),
      deduction_amount_per_point: Number(formData.value.deduction_amount_per_point || 1),
      default_tax_rate: Number(formData.value.default_tax_rate || 0),
      price_change_auth_min_diff: Number(formData.value.price_change_auth_min_diff || 0),
      large_refund_auth_amount: Number(formData.value.large_refund_auth_amount || 0),
      level_points_rules: formData.value.level_points_rules.map((item) => ({
        level: item.level,
        label: item.label,
        ratio: Number(item.ratio || 1),
      })),
    });
    ElMessage.success('保存成功');
    await fetchConfig();
  } finally {
    saving.value = false;
  }
}

onMounted(fetchConfig);
</script>

<template>
  <Page auto-content-height>
    <ElCard v-loading="loading" shadow="never">
      <template #header>
        <div class="flex items-center justify-between">
          <span class="text-base font-medium">POS 系统配置</span>
          <ElButton type="primary" :loading="saving" @click="handleSave">保存</ElButton>
        </div>
      </template>

      <ElForm label-position="top">
        <div class="grid grid-cols-2 gap-4">
          <ElFormItem label="配置名称">
            <ElInput v-model="formData.name" />
          </ElFormItem>
          <ElFormItem label="几元积 1 分">
            <ElInputNumber v-model="formData.amount_per_point" :min="0.01" :precision="2" style="width: 100%" />
          </ElFormItem>
        </div>

        <div class="grid grid-cols-2 gap-4">
          <ElFormItem label="1 积分抵扣金额">
            <ElInputNumber v-model="formData.deduction_amount_per_point" :min="0.01" :precision="2" style="width: 100%" />
          </ElFormItem>
          <ElFormItem label="默认税率(%)">
            <ElInputNumber v-model="formData.default_tax_rate" :min="0" :precision="2" style="width: 100%" />
          </ElFormItem>
        </div>

        <div class="grid grid-cols-3 gap-4">
          <ElFormItem label="启用会员折扣"><ElSwitch v-model="formData.enable_member_discount" /></ElFormItem>
          <ElFormItem label="启用优惠券"><ElSwitch v-model="formData.enable_coupon" /></ElFormItem>
          <ElFormItem label="启用积分"><ElSwitch v-model="formData.enable_points" /></ElFormItem>
          <ElFormItem label="启用退款"><ElSwitch v-model="formData.enable_refund" /></ElFormItem>
          <ElFormItem label="启用库存校验"><ElSwitch v-model="formData.enable_inventory_check" /></ElFormItem>
          <ElFormItem label="启用会员等级积分倍率"><ElSwitch v-model="formData.enable_level_points_ratio" /></ElFormItem>
        </div>

        <div class="mb-2 mt-2 text-sm font-medium text-gray-700">二次授权</div>
        <div class="grid grid-cols-2 gap-4">
          <ElFormItem label="改价需店长授权">
            <ElSwitch v-model="formData.require_auth_price_change" />
          </ElFormItem>
          <ElFormItem label="改价授权最小差额(元)">
            <ElInputNumber
              v-model="formData.price_change_auth_min_diff"
              :min="0"
              :precision="2"
              style="width: 100%"
            />
          </ElFormItem>
          <ElFormItem label="大额退款需店长授权">
            <ElSwitch v-model="formData.require_auth_large_refund" />
          </ElFormItem>
          <ElFormItem label="大额退款阈值(元)">
            <ElInputNumber
              v-model="formData.large_refund_auth_amount"
              :min="0"
              :precision="2"
              style="width: 100%"
            />
          </ElFormItem>
        </div>

        <ElFormItem label="积分取整规则">
          <ElSelect v-model="formData.points_rounding_rule" style="width: 100%">
            <ElOption v-for="item in roundingOptions" :key="item.value" :label="item.label" :value="item.value" />
          </ElSelect>
        </ElFormItem>

        <ElFormItem label="会员等级积分配置">
          <ElTable :data="levelRows" border style="width: 100%">
            <ElTableColumn label="会员编码" min-width="160">
              <template #default="{ row }">
                <span>{{ row.level }}</span>
              </template>
            </ElTableColumn>
            <ElTableColumn label="会员等级名称" min-width="220">
              <template #default="{ $index }">
                <ElInput v-model="formData.level_points_rules[$index].label" placeholder="请输入等级名称" />
              </template>
            </ElTableColumn>
            <ElTableColumn label="倍率" min-width="180">
              <template #default="{ $index }">
                <ElInputNumber v-model="formData.level_points_rules[$index].ratio" :min="0" :precision="2" style="width: 100%" />
              </template>
            </ElTableColumn>
          </ElTable>
        </ElFormItem>
      </ElForm>
    </ElCard>
  </Page>
</template>
