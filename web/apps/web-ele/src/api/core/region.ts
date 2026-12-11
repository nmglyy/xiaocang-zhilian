import { requestClient } from '#/api/request';

/**
 * 行政区划节点
 */
export interface RegionNode {
  code: string;
  name: string;
  children?: RegionNode[];
}

/**
 * 省市区街道村庄 API
 * 约定后端路径前缀：/api/core/regions
 */
export const RegionApi = {
  /** 获取省级列表 */
  getProvinces() {
    return requestClient.get<RegionNode[]>('/api/core/regions/provinces');
  },

  /** 根据省 code 获取市级列表 */
  getCities(provinceCode: string) {
    return requestClient.get<RegionNode[]>(
      `/api/core/regions/cities/${provinceCode}`,
    );
  },

  /** 根据市 code 获取区县列表 */
  getAreas(cityCode: string) {
    return requestClient.get<RegionNode[]>(
      `/api/core/regions/areas/${cityCode}`,
    );
  },

  /** 根据区县 code 获取街道列表 */
  getStreets(areaCode: string) {
    return requestClient.get<RegionNode[]>(
      `/api/core/regions/streets/${areaCode}`,
    );
  },

  /** 根据街道 code 获取村庄列表 */
  getVillages(streetCode: string) {
    return requestClient.get<RegionNode[]>(
      `/api/core/regions/villages/${streetCode}`,
    );
  },

  /** 按父级 code 拉取下级（通用） */
  getChildren(parentCode?: string) {
    return requestClient.get<RegionNode[]>('/api/core/regions', {
      params: parentCode ? { parent_code: parentCode } : undefined,
    });
  },
};

export default RegionApi;
