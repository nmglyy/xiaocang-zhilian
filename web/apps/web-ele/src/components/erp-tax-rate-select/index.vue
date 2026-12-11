<script lang="ts" setup>
import { onMounted, ref } from 'vue';

import { ElOption, ElSelect } from 'element-plus';

import { loadTaxProfiles, type TaxProfileOption } from '#/utils/goods-tax';

defineOptions({ name: 'ErpTaxRateSelect' });

const model = defineModel<string>({ default: '' });

withDefaults(
  defineProps<{
    clearable?: boolean;
    disabled?: boolean;
    placeholder?: string;
    style?: string | Record<string, string>;
  }>(),
  {
    clearable: true,
    disabled: false,
    placeholder: '选择税率',
    style: 'width: 100%',
  },
);

const emit = defineEmits<{
  change: [value: TaxProfileOption | null];
}>();

const options = ref<TaxProfileOption[]>([]);

onMounted(async () => {
  options.value = await loadTaxProfiles();
});

function onChange(value: string | undefined | null) {
  const id = value || '';
  model.value = id;
  emit('change', options.value.find((item) => item.id === id) || null);
}
</script>

<template>
  <ElSelect
    :model-value="model || undefined"
    :clearable="clearable"
    :disabled="disabled"
    :placeholder="placeholder"
    :style="style"
    filterable
    @update:model-value="onChange"
  >
    <ElOption
      v-for="item in options"
      :key="item.id"
      :label="item.label"
      :value="item.id"
    />
  </ElSelect>
</template>
