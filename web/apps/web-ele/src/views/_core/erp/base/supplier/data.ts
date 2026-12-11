import type { VbenFormSchema } from '#/adapter/form';

import { z } from '#/adapter/form';

/**
 * 获取供应商表单配置
 */
export function useSupplierFormSchema(): VbenFormSchema[] {
  return [
    {
      component: 'Input',
      fieldName: 'name',
      label: '供应商名称',
      rules: z
        .string()
        .min(2, '供应商名称长度至少为2')
        .max(100, '供应商名称长度最多为100'),
    },
    {
      component: 'Input',
      fieldName: 'number',
      label: '供应商编号',
      rules: z
        .string()
        .min(1, '供应商编号不能为空')
        .max(50, '供应商编号长度最多为50'),
    },
    {
      component: 'Input',
      fieldName: 'contact',
      label: '联系人',
      rules: z.string().max(50, '联系人长度最多为50').optional(),
    },
    {
      component: 'Input',
      fieldName: 'mobile',
      label: '手机号',
      rules: z.string().regex(/^1[3-9]\d{9}$/, '请输入正确的手机号').optional(),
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
      component: 'Input',
      fieldName: 'bank_name',
      label: '开户行',
      rules: z.string().max(100, '开户行长度最多为100').optional(),
    },
    {
      component: 'Input',
      fieldName: 'bank_account',
      label: '银行账号',
      rules: z.string().max(50, '银行账号长度最多为50').optional(),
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
      component: 'InputNumber',
      componentProps: {
        placeholder: '0=不覆盖商品提前期',
        precision: 0,
        min: 0,
        style: { width: '100%' },
      },
      fieldName: 'lead_time_days',
      label: '默认提前期(天)',
      rules: z.coerce.number().min(0, '提前期不能为负数').optional(),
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
  ];
}
