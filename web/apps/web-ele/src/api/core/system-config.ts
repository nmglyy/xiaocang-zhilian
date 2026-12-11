import { requestClient } from '#/api/request';

export type SystemConfigMap = Record<string, Record<string, string | null>>;

export interface GroupConfigUpdateInput {
  configs: Record<string, string | null>;
}

/** 获取全部系统配置（密钥已脱敏） */
export async function getAllConfigsApi() {
  return requestClient.get<SystemConfigMap>('/api/core/system-config');
}

/** 获取分组配置 */
export async function getGroupConfigApi(group: string) {
  return requestClient.get<Record<string, string | null>>(
    `/api/core/system-config/${group}`,
  );
}

/** 更新分组配置 */
export async function updateGroupConfigApi(
  group: string,
  data: GroupConfigUpdateInput,
) {
  return requestClient.put<Record<string, string | null>>(
    `/api/core/system-config/${group}`,
    data,
  );
}

/** 重置分组配置 */
export async function deleteGroupConfigApi(group: string) {
  return requestClient.delete<Record<string, string | null>>(
    `/api/core/system-config/${group}`,
  );
}
