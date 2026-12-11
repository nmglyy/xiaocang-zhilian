import type { VxeTableGridOptions } from '@vben/plugins/vxe-table';

import type { VbenFormSchema } from '#/adapter/form';
import type { OnActionClickFn } from '#/adapter/vxe-table';
import type { Role, RoleUser } from '#/api/core/role';

import { $t } from '@vben/locales';

import { z } from '#/adapter/form';
import { getDeptTreeApi } from '#/api/core/dept';

/**
 * 获取搜索表单的字段配置
 */
export function useSearchFormSchema(): VbenFormSchema[] {
  return [
    {
      component: 'Input',
      fieldName: 'name',
      label: $t('system.user.userName'),
    },
    {
      component: 'Input',
      fieldName: 'username',
      label: $t('system.user.account'),
    },
  ];
}

/**
 * 获取角色类型选项
 */
export function getRoleTypeOptions() {
  return [
    { label: $t('role.types.system'), value: 0 },
    { label: $t('role.types.custom'), value: 1 },
  ];
}

/**
 * 数据范围选项（与后端 Role.DATA_SCOPE_CHOICES 一致）
 * 0 本人 / 1 本部门 / 2 本部门及下级 / 3 全部 / 4 自定义
 */
export function getDataScopeOptions() {
  return [
    { label: $t('role.dataScopes.self'), value: 0 },
    { label: $t('role.dataScopes.dept'), value: 1 },
    { label: $t('role.dataScopes.deptAndSub'), value: 2 },
    { label: $t('role.dataScopes.all'), value: 3 },
    { label: $t('role.dataScopes.custom'), value: 4 },
  ];
}

/**
 * 获取角色树列配置
 */
export function useRoleTreeColumns(
  _onActionClick?: OnActionClickFn<Role>,
): VxeTableGridOptions<Role>['columns'] {
  return [
    {
      field: 'name',
      title: $t('system.role.roleName'),
      minWidth: 150,
    },
  ];
}

export function useFormSchema(): VbenFormSchema[] {
  return [
    {
      component: 'Input',
      fieldName: 'name',
      label: $t('system.role.roleName'),
      rules: z
        .string()
        .min(2, $t('ui.formRules.minLength', [$t('system.role.roleName'), 2]))
        .max(
          64,
          $t('ui.formRules.maxLength', [$t('system.role.roleName'), 64]),
        ),
    },
    {
      component: 'Input',
      fieldName: 'code',
      label: $t('system.role.roleCode'),
      rules: z
        .string()
        .min(2, $t('ui.formRules.minLength', [$t('system.role.roleCode'), 2]))
        .max(64, $t('ui.formRules.maxLength', [$t('system.role.roleCode'), 64]))
        .regex(/^\w+$/, $t('role.codeFormatError')),
    },
    {
      component: 'Select',
      componentProps: {
        options: getRoleTypeOptions(),
      },
      defaultValue: 1,
      fieldName: 'role_type',
      label: $t('role.roleType'),
    },
    {
      component: 'Select',
      componentProps: {
        class: 'w-full',
        options: getDataScopeOptions(),
      },
      defaultValue: 0,
      fieldName: 'data_scope',
      label: $t('role.dataScope'),
      help: $t('role.dataScopeHelp'),
    },
    {
      component: 'ApiTreeSelect',
      componentProps: {
        api: getDeptTreeApi,
        checkStrictly: true,
        class: 'w-full',
        childrenField: 'children',
        labelField: 'name',
        multiple: true,
        showCheckbox: true,
        showSearch: true,
        valueField: 'id',
      },
      dependencies: {
        show: (values) => values.data_scope === 4,
        triggerFields: ['data_scope'],
      },
      fieldName: 'dept',
      label: $t('role.customDepts'),
      help: $t('role.customDeptsHelp'),
    },
    {
      component: 'InputNumber',
      componentProps: {
        min: 0,
        max: 9999,
      },
      defaultValue: 0,
      fieldName: 'priority',
      label: $t('role.priority'),
      help: $t('role.priorityHelp'),
      rules: z.number().min(0).max(9999),
    },
    {
      component: 'RadioGroup',
      componentProps: {
        options: [
          { label: $t('common.enabled'), value: true },
          { label: $t('common.disabled'), value: false },
        ],
      },
      defaultValue: true,
      fieldName: 'status',
      label: $t('system.role.status'),
    },
  ];
}

/**
 * 获取用户表格列配置
 */
export function useUserColumns(
  onActionClick?: OnActionClickFn<RoleUser>,
): VxeTableGridOptions<RoleUser>['columns'] {
  return [
    {
      type: 'checkbox',
      minWidth: 60,
      align: 'center',
      fixed: 'left',
    },
    {
      field: 'username',
      title: $t('system.user.account'),
      minWidth: 120,
    },
    {
      field: 'name',
      title: $t('system.user.userName'),
      minWidth: 120,
    },
    {
      field: 'email',
      title: $t('system.user.email'),
      minWidth: 180,
    },
    {
      align: 'right',
      cellRender: {
        attrs: {
          nameField: 'name',
          nameTitle: $t('system.user.userName'),
          onClick: onActionClick,
        },
        name: 'CellOperation',
        options: ['edit', 'delete'],
      },
      field: 'operation',
      fixed: 'right',
      headerAlign: 'center',
      showOverflow: false,
      title: $t('system.user.operation'),
      minWidth: 150,
    },
  ];
}
