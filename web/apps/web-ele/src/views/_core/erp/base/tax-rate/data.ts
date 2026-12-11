import type { VbenFormSchema } from '#/adapter/form';

import { z } from '#/adapter/form';

import { CHINA_VAT_RATES, formatTaxRateOption } from '#/utils/goods-tax';

export function useTaxRateFormSchema(): VbenFormSchema[] {
  return [
    {
      component: 'Input',
      fieldName: 'name',
      label: '名称',
      rules: z.string().min(1, '请填写税率名称').max(64, '名称最多64个字符'),
      componentProps: {
        placeholder: '如 增值税13%',
      },
    },
    {
      component: 'Select',
      fieldName: 'rate',
      label: '税率(%)',
      rules: z.number({ required_error: '请选择税率' }),
      defaultValue: 13,
      componentProps: {
        options: CHINA_VAT_RATES.map((rate) => formatTaxRateOption(rate)),
        placeholder: '选择固定税率档位',
      },
    },
    {
      component: 'Switch',
      fieldName: 'price_includes_tax',
      label: '标价含税',
      defaultValue: false,
      help: '开启后，商品标价按含税价，选商品时倒算不含税单价',
    },
    {
      component: 'Switch',
      fieldName: 'is_active',
      label: '启用',
      defaultValue: true,
    },
    {
      component: 'Textarea',
      fieldName: 'remark',
      label: '备注',
      componentProps: {
        placeholder: '请输入备注',
        rows: 3,
      },
    },
  ];
}
