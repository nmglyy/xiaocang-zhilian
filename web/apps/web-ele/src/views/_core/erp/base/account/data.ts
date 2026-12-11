import type { VbenFormSchema } from '#/adapter/form';

import { z } from '#/adapter/form';

/**
 * 获取结算账户表单配置
 */
export function useAccountFormSchema(): VbenFormSchema[] {
  return [
    {
      component: 'Input',
      fieldName: 'name',
      label: '账户名称',
      rules: z
        .string()
        .min(2, '账户名称长度至少为2')
        .max(100, '账户名称长度最多为100'),
    },
    {
      component: 'Input',
      fieldName: 'number',
      label: '账户编号',
      rules: z
        .string()
        .min(1, '账户编号不能为空')
        .max(50, '账户编号长度最多为50'),
    },
    {
      component: 'Select',
      componentProps: {
        options: [
          { label: '现金', value: 'cash' },
          { label: '支付宝', value: 'alipay' },
          { label: '微信钱包', value: 'wechat' },
          { label: '银行账户', value: 'bank_account' },
          { label: '其他', value: 'other' },
        ],
        placeholder: '请选择账户类型',
      },
      fieldName: 'type',
      label: '账户类型',
      rules: z.string().min(1, '请选择账户类型'),
    },
    {
      component: 'Input',
      fieldName: 'holder',
      label: '开户人',
      rules: z.string().max(50, '开户人长度最多为50').optional(),
    },
    {
      component: 'Input',
      fieldName: 'card_number',
      label: '账号',
      rules: z.string().max(50, '账号长度最多为50').optional(),
    },
    {
      component: 'InputNumber',
      componentProps: {
        placeholder: '请输入初期余额',
        precision: 2,
        style: { width: '100%' },
      },
      fieldName: 'initial_balance_amount',
      label: '初期余额',
      rules: z.number().min(0, '初期余额不能为负数').optional(),
    },
    {
      component: 'Textarea',
      componentProps: {
        placeholder: '请输入备注',
        rows: 3,
      },
      fieldName: 'remark',
      label: '备注',
      formItemClass: 'col-span-full',
    },
    {
      component: 'RadioGroup',
      componentProps: {
        options: [
          { label: '激活', value: true },
          { label: '冻结', value: false },
        ],
      },
      defaultValue: true,
      fieldName: 'is_active',
      label: '状态',
    },
  ];
}

/**
 * 获取账户类型选项
 */
export function getAccountTypeOptions() {
  return [
    { label: '现金', value: 'cash' },
    { label: '支付宝', value: 'alipay' },
    { label: '微信钱包', value: 'wechat' },
    { label: '银行账户', value: 'bank_account' },
    { label: '其他', value: 'other' },
  ];
}

/**
 * 获取账户类型显示文本
 */
export function getAccountTypeLabel(type: string) {
  const options = getAccountTypeOptions();
  const option = options.find((opt) => opt.value === type);
  return option?.label || type;
}
