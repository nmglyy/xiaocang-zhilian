/**
 * 用户相关 API —— 移动端仅保留与「我的」相关的最小集，对齐 Django
 */
import AuthAPI from '@/api/auth'
import type { UserInfoResult } from '@/api/auth'

export type UserInfo = UserInfoResult & {
  /** 兼容旧页面字段 */
  name?: string
  nickname?: string
}

const UserAPI = {
  getCurrentUserInfo(): Promise<UserInfo> {
    return AuthAPI.getUserInfo().then((info) => ({
      ...info,
      name: info.realName,
      nickname: info.realName,
    }))
  },
}

export default UserAPI
