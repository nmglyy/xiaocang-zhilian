import type { VbenFormSchema } from '#/adapter/form';

import { z } from '#/adapter/form';

/**
 * 获取收支项目表单配置
 */
export function useChargeItemFormSchema(): VbenFormSchema[] {
  return [
    {
      component: 'Input',
      fieldName: 'name',
      label: '项目名称',
      rules: z
        .string()
        .min(2, '项目名称长度至少为2')
        .max(100, '项目名称长度最多为100'),
    },
    {
      component: 'Select',
      componentProps: {
        options: [
          { label: '收入', value: 'income' },
          { label: '支出', value: 'expenditure' },
        ],
        placeholder: '请选择收支类型',
      },
      fieldName: 'type',
      label: '收支类型',
      rules: z.string().min(1, '请选择收支类型'),
    },
    {
      component: 'Textarea',
      componentProps: {
        placeholder: '请输入备注',
        rows: 3,
      },
      fieldName: 'remark',
      label: '备注',
    },
  ];
}

/**
 * 获取收支类型选项
 */
export function getChargeTypeOptions() {
  return [
    { label: '收入', value: 'income' },
    { label: '支出', value: 'expenditure' },
  ];
}

/**
 * 获取收支类型显示文本
 */
export function getChargeTypeLabel(type: string) {
  const options = getChargeTypeOptions();
  const option = options.find((opt) => opt.value === type);
  return option?.label || type;
}

/**
 * 获取收支类型标签颜色
 */
export function getChargeTypeColor(type: string) {
  const colorMap: Record<string, 'danger' | 'success'> = {
    income: 'success',
    expenditure: 'danger',
  };
  return colorMap[type] || 'success';
}
