<script lang="ts" setup>
import { computed, ref, watch } from 'vue';

import { EyeOff, Info } from '@vben/icons';
import { $t } from '@vben/locales';

import {
  ElAlert,
  ElForm,
  ElFormItem,
  ElInput,
  ElMessage,
  ElOption,
  ElSelect,
  ElSwitch,
  ElTooltip,
} from 'element-plus';

import { updateGroupConfigApi } from '#/api/core/system-config';

defineOptions({ name: 'SystemConfigForm' });

const props = defineProps<{
  configData: Record<string, any>;
  group: string;
  loading: boolean;
}>();

const emit = defineEmits<{
  saved: [];
}>();

const SECRET_KEYS = new Set([
  'aliyun_access_key_secret',
  'api_v3_key',
  'app_auth_token',
  'app_key',
  'app_private_key',
  'app_secret',
  'client_secret',
  'k3_password',
  'private_key',
  'public_key',
  'sign_key',
  'smtp_password',
  'tencent_secret_key',
  'tplus_app_key',
  'tplus_app_secret',
  'webhook_secret',
]);

const BOOLEAN_KEYS = new Set([
  'debug',
  'enabled',
  'sandbox',
  'smtp_use_tls',
  'auto_stock_on_order_approved',
  'require_project_on_docs',
  'close_block_open_milestones',
  'close_warn_no_budget',
  'timesheet_post_to_gl',
  'member_acl_enabled',
  'close_require_settlement',
  'close_warn_no_settlement',
  'ocr_enabled',
  'require_match_before_certify',
  'tax_bureau_verify_enabled',
  'auto_submit',
]);

const TEXTAREA_KEYS = new Set([
  'app_private_key',
  'private_key',
  'public_key',
]);

const SELECT_OPTIONS: Record<
  string,
  Array<{ label: string; value: string }>
> = {
  provider: [
    { label: $t('system-config.fields.providerAliyun'), value: 'aliyun' },
    { label: $t('system-config.fields.providerTencent'), value: 'tencent' },
  ],
  sign_type: [
    { label: 'RSA2', value: 'RSA2' },
    { label: 'RSA', value: 'RSA' },
  ],
  prefer_client: [
    { label: 'Web 端', value: 'web' },
    { label: 'H5 移动端', value: 'h5' },
    { label: '自动', value: 'auto' },
  ],
  budget_control_mode: [
    { label: '关闭', value: 'none' },
    { label: '柔性预警（不阻断）', value: 'soft' },
    { label: '刚性阻断', value: 'hard' },
  ],
  eac_formula: [
    { label: '按完工%（已发生÷完工%）', value: 'progress' },
    { label: '已发生 + 剩余预算', value: 'budget_remain' },
    { label: '已发生与预算取大', value: 'max_ac_budget' },
  ],
  target: [
    { label: '不推送', value: 'none' },
    { label: '畅捷通 T+', value: 'tplus' },
    { label: '金蝶星空 K3Cloud', value: 'k3cloud' },
  ],
  taxpayer_type: [
    { label: '一般纳税人', value: 'general' },
    { label: '小规模纳税人', value: 'small' },
  ],
  missing_map_policy: [
    { label: '缺映射记失败', value: 'fail' },
    { label: '缺映射跳过', value: 'skip' },
  ],
};

/** 多选（存逗号分隔字符串） */
const MULTI_SELECT_OPTIONS: Record<
  string,
  Array<{ label: string; value: string }>
> = {
  channels: [
    { label: '企业微信', value: 'wecom' },
    { label: '钉钉', value: 'dingtalk' },
  ],
  source_types: [
    { label: '收款单', value: 'receipt' },
    { label: '付款单', value: 'payment' },
    { label: '其他收支', value: 'charge' },
    { label: '进项认证结转', value: 'tax_invoice_certify' },
  ],
  business_types: [
    { label: '采购订单', value: 'purchase_order' },
    { label: '采购入库单', value: 'purchase_in' },
    { label: '采购退货单', value: 'purchase_return' },
    { label: '销售订单', value: 'sales_order' },
    { label: '销售出库单', value: 'sales_out' },
    { label: '销售退货单', value: 'sales_return' },
    { label: '其他入库单', value: 'stock_in' },
    { label: '其他出库单', value: 'stock_out' },
    { label: '调拨单', value: 'stock_transfer' },
    { label: '盘点单', value: 'stock_check' },
    { label: '付款单', value: 'payment' },
    { label: '收款单', value: 'receipt' },
    { label: '收支记录', value: 'charge' },
    { label: '项目预算调整', value: 'project_budget_adjustment' },
    { label: '项目结项申请', value: 'project_close' },
  ],
};

const formData = ref<Record<string, any>>({});
const saving = ref(false);

const fields = computed(() => {
  return Object.keys(props.configData);
});

const visibleFields = computed(() => {
  if (props.group === 'notify_sms') {
    const provider = formData.value.provider || '';
    const hidePrefix =
      provider === 'aliyun'
        ? 'tencent_'
        : (provider === 'tencent'
          ? 'aliyun_'
          : '');
    if (!hidePrefix) return fields.value;
    return fields.value.filter((key) => !key.startsWith(hidePrefix));
  }

  if (props.group === 'erp_finance_sync') {
    const target = formData.value.target || 'none';
    const common = new Set([
      'enabled',
      'target',
      'source_types',
      'missing_map_policy',
    ]);
    return fields.value.filter((key) => {
      if (common.has(key)) return true;
      if (target === 'tplus') return key.startsWith('tplus_');
      if (target === 'k3cloud') {
        return key.startsWith('k3_') || key === 'auto_submit';
      }
      return false;
    });
  }

  return fields.value;
});

function isSelect(key: string): boolean {
  return key in SELECT_OPTIONS;
}

function isMultiSelect(key: string): boolean {
  return key in MULTI_SELECT_OPTIONS;
}

function isSecret(key: string): boolean {
  return SECRET_KEYS.has(key);
}

function isBoolean(key: string): boolean {
  return BOOLEAN_KEYS.has(key);
}

function isTextarea(key: string): boolean {
  return TEXTAREA_KEYS.has(key);
}

function isMasked(value: any): boolean {
  return typeof value === 'string' && value.includes('***');
}

function getFieldLabel(key: string): string {
  return $t(`system-config.fields.${key}`) || key;
}

function parseCsvList(val: unknown): string[] {
  if (Array.isArray(val)) {
    return val.map(String).filter(Boolean);
  }
  if (typeof val !== 'string' || !val.trim()) {
    return [];
  }
  return val
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean);
}

function loadFormData() {
  const data: Record<string, any> = {};
  for (const key of Object.keys(props.configData)) {
    const val = props.configData[key];
    if (isBoolean(key)) {
      data[key] = val === 'true' || val === true;
    } else if (isMultiSelect(key)) {
      data[key] = parseCsvList(val);
    } else {
      data[key] = val ?? '';
    }
  }
  formData.value = data;
}

watch(
  () => [props.group, props.configData],
  () => {
    loadFormData();
  },
  { immediate: true, deep: true },
);

async function save() {
  saving.value = true;
  try {
    const configs: Record<string, null | string> = {};
    for (const key of fields.value) {
      const val = formData.value[key];
      if (isBoolean(key)) {
        configs[key] = String(val);
      } else if (isMultiSelect(key)) {
        const list = Array.isArray(val) ? val.map(String).filter(Boolean) : [];
        configs[key] = list.length ? list.join(',') : null;
      } else if (isSecret(key) && isMasked(val)) {
        configs[key] = val;
      } else {
        configs[key] = val === '' ? null : String(val);
      }
    }
    await updateGroupConfigApi(props.group, { configs });
    ElMessage.success($t('system-config.saveSuccess'));
    emit('saved');
  } catch {
    ElMessage.error($t('system-config.saveError'));
  } finally {
    saving.value = false;
  }
}

const showOauthMirrorTip = computed(
  () => props.group === 'oauth_wecom' || props.group === 'oauth_dingtalk',
);
const showWorkflowNotifyTip = computed(
  () => props.group === 'erp_workflow_notify',
);
const showDingtalkNotifyTip = computed(() => props.group === 'notify_dingtalk');
const showFinanceSyncTip = computed(() => props.group === 'erp_finance_sync');

defineExpose({ save });
</script>

<template>
  <div v-loading="loading" class="p-6">
    <ElAlert
      v-if="showOauthMirrorTip"
      class="mb-4 max-w-[600px]"
      type="info"
      :closable="false"
      show-icon
      :title="$t('system-config.imTips.oauthMirror')"
    />
    <ElAlert
      v-if="showDingtalkNotifyTip"
      class="mb-4 max-w-[600px]"
      type="warning"
      :closable="false"
      show-icon
      :title="$t('system-config.imTips.needAgentId')"
    />
    <ElAlert
      v-if="showWorkflowNotifyTip"
      class="mb-4 max-w-[600px]"
      type="info"
      :closable="false"
      show-icon
      :title="$t('system-config.imTips.needUserBind')"
    />
    <ElAlert
      v-if="showFinanceSyncTip"
      class="mb-4 max-w-[600px]"
      type="info"
      :closable="false"
      show-icon
      :title="$t('system-config.imTips.financeSync')"
    />
    <ElForm label-position="top" class="max-w-[600px]">
      <template v-for="key in visibleFields" :key="key">
        <!-- Select field -->
        <ElFormItem v-if="isSelect(key)" :label="getFieldLabel(key)">
          <ElSelect
            v-model="formData[key]"
            :placeholder="getFieldLabel(key)"
            clearable
            class="w-full"
          >
            <ElOption
              v-for="opt in SELECT_OPTIONS[key]"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </ElSelect>
        </ElFormItem>

        <!-- Multi select（逗号分隔存库） -->
        <ElFormItem v-else-if="isMultiSelect(key)" :label="getFieldLabel(key)">
          <ElSelect
            v-model="formData[key]"
            multiple
            collapse-tags
            collapse-tags-tooltip
            clearable
            filterable
            class="w-full"
            :placeholder="
              key === 'business_types'
                ? '不选表示全部业务类型'
                : getFieldLabel(key)
            "
          >
            <ElOption
              v-for="opt in MULTI_SELECT_OPTIONS[key]"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </ElSelect>
          <div
            v-if="key === 'business_types'"
            class="mt-1 text-xs"
            style="color: var(--el-text-color-secondary)"
          >
            清空表示全部单据类型都会推送
          </div>
        </ElFormItem>

        <!-- Boolean field -->
        <ElFormItem v-else-if="isBoolean(key)" :label="getFieldLabel(key)">
          <ElSwitch v-model="formData[key]" />
        </ElFormItem>

        <!-- PEM / long text -->
        <ElFormItem v-else-if="isTextarea(key)" :label="getFieldLabel(key)">
          <ElInput
            v-model="formData[key]"
            type="textarea"
            :rows="6"
            :placeholder="getFieldLabel(key)"
            clearable
          />
          <div
            v-if="isMasked(formData[key])"
            class="mt-1 text-xs"
            style="color: var(--el-text-color-secondary)"
          >
            {{ $t('system-config.secretTip') }}
          </div>
        </ElFormItem>

        <!-- Secret field -->
        <ElFormItem v-else-if="isSecret(key)" :label="getFieldLabel(key)">
          <ElInput
            v-model="formData[key]"
            show-password
            :placeholder="getFieldLabel(key)"
            clearable
          >
            <template #suffix>
              <ElTooltip
                v-if="isMasked(formData[key])"
                :content="$t('system-config.secretTip')"
                placement="top"
              >
                <EyeOff
                  class="size-4 cursor-help"
                  style="color: var(--el-text-color-placeholder)"
                />
              </ElTooltip>
            </template>
          </ElInput>
        </ElFormItem>

        <!-- Normal field -->
        <ElFormItem v-else :label="getFieldLabel(key)">
          <ElInput
            v-model="formData[key]"
            :placeholder="getFieldLabel(key)"
            clearable
          />
        </ElFormItem>
      </template>

      <div
        v-if="fields.length === 0"
        class="flex items-center gap-2 py-8"
        style="color: var(--el-text-color-secondary)"
      >
        <Info class="size-4" />
        <span>{{ $t('common.noData') || 'No data' }}</span>
      </div>
    </ElForm>
  </div>
</template>
