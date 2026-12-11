import type { VbenFormSchema } from '#/adapter/form';
import type { User } from '#/api/core/user';

import { requestClient } from '#/api/request';

import { z } from '#/adapter/form';

/**
 * 获取仓库表单配置
 */
export function useWarehouseFormSchema(): VbenFormSchema[] {
  return [
    {
      component: 'Input',
      fieldName: 'name',
      label: '仓库名称',
      rules: z
        .string()
        .min(2, '仓库名称长度至少为2')
        .max(100, '仓库名称长度最多为100'),
    },
    {
      component: 'Input',
      fieldName: 'number',
      label: '仓库编号',
      rules: z
        .string()
        .min(1, '仓库编号不能为空')
        .max(50, '仓库编号长度最多为50'),
    },
    {
      component: 'ApiSelect',
      componentProps: {
        api: getUserOptionsApi,
        labelField: 'name',
        placeholder: '请选择管理员',
        valueField: 'id',
      },
      fieldName: 'manager_id',
      label: '管理员',
    },
    {
      component: 'Input',
      fieldName: 'phone',
      label: '手机号',
      rules: z.string().regex(/^1[3-9]\d{9}$/, '请输入正确的手机号').optional(),
    },
    {
      component: 'Input',
      fieldName: 'address',
      label: '地址',
      rules: z.string().max(200, '地址长度最多为200').optional(),
      formItemClass: 'col-span-full',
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
 * 获取用户选项API
 */
async function getUserOptionsApi() {
  // 这里需要调用用户列表API
  // 暂时返回空数组，后续需要集成用户API
  return requestClient.get<User[]>('/api/core/user-all');
}
