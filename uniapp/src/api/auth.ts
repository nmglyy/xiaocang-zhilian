/**
 * 对接 Django Ninja 认证（/api/core/*）
 * 与 web-ele AuthApi 对齐：login / refresh_token / logout / userinfo
 */
import { http } from '@/http'

const AuthAPI = {
  /** 账号密码登录 */
  login(body: LoginFormData): Promise<LoginResult> {
    return http.Post<LoginResult>('/login', {
      username: body.username,
      password: body.password,
    })
  },

  /**
   * 刷新令牌：后端从 Authorization Bearer 读取 refreshToken
   */
  refreshToken(refreshToken: string): Promise<LoginResult> {
    return http.Post<LoginResult>(
      '/refresh_token',
      {},
      undefined,
      {
        Authorization: `Bearer ${refreshToken}`,
      },
    )
  },

  /** 登出（当前 accessToken 入黑名单） */
  logout(): Promise<{ msg?: string }> {
    return http.Get('/logout')
  },

  /** 当前用户信息 */
  getUserInfo(): Promise<UserInfoResult> {
    return http.Get('/userinfo')
  },
}

export default AuthAPI

/** 登录表单 */
export interface LoginFormData {
  username: string
  password: string
}

/** 登录 / 刷新响应（Django LoginOut） */
export interface LoginResult {
  id: string
  accessToken: string
  refreshToken: string
  expireTime: number
  username: string
  realName: string
}

/** 用户信息（Django UserInfoOut） */
export interface UserInfoResult {
  id: string
  username: string
  realName: string
  avatar?: string | null
}

/** @deprecated 旧模板验证码，Django 登录无需 */
export interface CaptchaInfo {
  enable: boolean
  key: string
  img_base: string
}
