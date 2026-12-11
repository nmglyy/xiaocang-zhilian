import type { VbenFormSchema } from '#/adapter/form';

import { z } from '#/adapter/form';

export interface ClientLevelOption {
  label: string;
  value: string;
}

const defaultLevelOptions: ClientLevelOption[] = [
  { label: '普通会员', value: 'normal' },
  { label: '银卡会员', value: 'silver' },
  { label: '金卡会员', value: 'gold' },
  { label: '白金会员', value: 'platinum' },
  { label: '钻石会员', value: 'diamond' },
];

/**
 * 获取客户表单配置
 */
export function useClientFormSchema(levelOptions: ClientLevelOption[] = defaultLevelOptions): VbenFormSchema[] {
  return [
    {
      component: 'Input',
      fieldName: 'name',
      label: '客户名称',
      rules: z.string().min(2, '客户名称长度至少为2').max(100, '客户名称长度最多为100'),
    },
    {
      component: 'Input',
      fieldName: 'number',
      label: '客户编号',
      rules: z.string().min(1, '客户编号不能为空').max(50, '客户编号长度最多为50'),
    },
    {
      component: 'Select',
      componentProps: {
        options: levelOptions,
        placeholder: '请选择客户等级',
      },
      defaultValue: levelOptions[0]?.value ?? 'normal',
      fieldName: 'level',
      label: '客户等级',
    },
    {
      component: 'Input',
      fieldName: 'contact',
      label: '联系人',
      rules: z.string().max(50, '联系人长度最多为50').optional(),
    },
    {
      component: 'Input',
      fieldName: 'phone',
      label: '手机号',
      rules: z.string().max(32, '手机号长度最多为32').optional(),
    },
    {
      component: 'Input',
      fieldName: 'email',
      label: '邮箱',
      rules: z.string().email('请输入正确的邮箱').optional(),
    },
    {
      component: 'Input',
      fieldName: 'address',
      label: '地址',
      rules: z.string().max(200, '地址长度最多为200').optional(),
      formItemClass: 'col-span-full',
    },
    {
      component: 'InputNumber',
      componentProps: {
        placeholder: '请输入初期欠款金额',
        precision: 2,
        style: { width: '100%' },
      },
      fieldName: 'initial_arrears_amount',
      label: '初期欠款',
      rules: z.coerce.number().min(0, '初期欠款金额不能为负数').optional(),
    },
    {
      component: 'InputNumber',
      componentProps: {
        placeholder: '0 表示不限制',
        precision: 2,
        min: 0,
        style: { width: '100%' },
      },
      fieldName: 'credit_limit',
      label: '信用额度',
      rules: z.coerce.number().min(0, '信用额度不能为负数').optional(),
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
