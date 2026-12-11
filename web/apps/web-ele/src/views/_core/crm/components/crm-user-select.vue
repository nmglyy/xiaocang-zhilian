<script lang="ts" setup>
import { computed, onMounted, ref } from 'vue';

import { ElOption, ElSelect } from 'element-plus';

import { getUserOptionsApi } from '#/api/core/user';

defineOptions({ name: 'CrmUserSelect' });

const model = defineModel<string | string[]>({ default: '' });

const props = withDefaults(
  defineProps<{
    placeholder?: string;
    clearable?: boolean;
    multiple?: boolean;
    disabled?: boolean;
    /** 选项值：系统用户 id，或已绑定的企微 userid */
    valueField?: 'id' | 'wecom_userid';
    /** 仅展示已绑定企微 userid 的用户 */
    onlyWecomBound?: boolean;
  }>(),
  {
    placeholder: '请选择用户（可搜索）',
    clearable: true,
    multiple: false,
    disabled: false,
    valueField: 'id',
    onlyWecomBound: false,
  },
);

type UserOpt = {
  id: string;
  name: string;
  username: string;
  wecom_userid?: string | null;
};

const rawUsers = ref<UserOpt[]>([]);
const loading = ref(false);

const options = computed(() => {
  let list = rawUsers.value;
  if (props.onlyWecomBound || props.valueField === 'wecom_userid') {
    list = list.filter((u) => !!(u.wecom_userid || '').trim());
  }
  return list.map((u) => {
    const wecom = (u.wecom_userid || '').trim();
    const value =
      props.valueField === 'wecom_userid' ? wecom : String(u.id);
    const base = [u.name || u.username, u.username].filter(Boolean).join(' / ');
    const label =
      props.valueField === 'wecom_userid' && wecom
        ? `${base}（${wecom}）`
        : base;
    return { value, label };
  }).filter((o) => !!o.value);
});

async function loadOptions() {
  loading.value = true;
  try {
    const users = await getUserOptionsApi();
    rawUsers.value = (users || []) as UserOpt[];
  } catch {
    rawUsers.value = [];
  } finally {
    loading.value = false;
  }
}

onMounted(loadOptions);
</script>

<template>
  <ElSelect
    v-model="model"
    filterable
    :clearable="clearable"
    :multiple="multiple"
    :disabled="disabled"
    :loading="loading"
    :placeholder="placeholder"
    collapse-tags
    collapse-tags-tooltip
    style="width: 100%"
  >
    <ElOption
      v-for="item in options"
      :key="item.value"
      :label="item.label"
      :value="item.value"
    />
  </ElSelect>
</template>
