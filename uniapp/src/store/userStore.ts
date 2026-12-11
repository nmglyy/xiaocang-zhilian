import type { LoginFormData, LoginResult, UserInfoResult } from '@/api/auth'
import AuthAPI from '@/api/auth'
import { APP_ACCESS_TOKEN_KEY, APP_REFRESH_TOKEN_KEY, APP_USER_INFO } from '@/constants'
import { Storage } from '@/utils/storage'
import { defineStore } from 'pinia'

export type UserInfo = UserInfoResult & {
  name?: string
  nickname?: string
}

export const useUserStore = defineStore('appUserInfo', {
  state: () => ({
    userInfo: Storage.get<UserInfo>(APP_USER_INFO),
    isLoggingIn: false,
  }),

  getters: {
    isLogin: (state) => !!(state.userInfo && Storage.get(APP_ACCESS_TOKEN_KEY)),
  },

  actions: {
    getAccessToken(): string | null {
      return Storage.get<string>(APP_ACCESS_TOKEN_KEY) || null
    },

    setAccessToken(token: string): void {
      Storage.set(APP_ACCESS_TOKEN_KEY, token)
    },

    getRefreshToken(): string | null {
      return Storage.get<string>(APP_REFRESH_TOKEN_KEY) || null
    },

    setRefreshToken(token: string): void {
      Storage.set(APP_REFRESH_TOKEN_KEY, token)
    },

    clearTokens(): void {
      Storage.remove(APP_ACCESS_TOKEN_KEY)
      Storage.remove(APP_REFRESH_TOKEN_KEY)
    },

    setUserInfo(userInfo: Partial<UserInfo>): void {
      const merged = { ...(this.userInfo || {}), ...userInfo } as UserInfo
      if (merged.realName) {
        merged.name = merged.realName
        merged.nickname = merged.realName
      }
      Storage.set(APP_USER_INFO, merged)
      this.userInfo = merged
    },

    clearUserInfo(): void {
      Storage.remove(APP_USER_INFO)
      this.userInfo = undefined as any
    },

    clearAll(): void {
      this.clearTokens()
      this.clearUserInfo()
    },

    checkLogin(silent: boolean = false): boolean {
      const accessToken = this.getAccessToken()
      const isLoggedIn = !!(accessToken && this.userInfo)

      if (!isLoggedIn && !silent) {
        uni.reLaunch({ url: '/pages/login/index' })
      }
      return isLoggedIn
    },

    isLoggedIn(): boolean {
      return this.checkLogin(true)
    },

    requireLogin(): void {
      if (!this.getAccessToken() || !this.userInfo) {
        this.clearAll()
        uni.reLaunch({ url: '/pages/login/index' })
      }
    },

    async handleLogin(loginFn: () => Promise<LoginResult>): Promise<LoginResult> {
      if (this.isLoggingIn)
        throw new Error('登录中，请稍后')

      this.isLoggingIn = true
      try {
        const result = await loginFn()
        this.setAccessToken(result.accessToken)
        this.setRefreshToken(result.refreshToken)
        this.setUserInfo({
          id: result.id,
          username: result.username,
          realName: result.realName,
        })
        // 再拉一次完整 userinfo（含头像）
        await this.getInfo()
        return result
      } finally {
        this.isLoggingIn = false
      }
    },

    async login(data: LoginFormData): Promise<LoginResult> {
      return this.handleLogin(() => AuthAPI.login(data))
    },

    async getInfo(): Promise<UserInfo | null> {
      try {
        const info = await AuthAPI.getUserInfo()
        this.setUserInfo(info)
        return this.userInfo
      } catch (error) {
        console.error('获取用户信息失败', error)
        return null
      }
    },

    async logout(): Promise<void> {
      try {
        await AuthAPI.logout()
      } catch (error) {
        console.error('登出失败', error)
      } finally {
        this.clearAll()
        uni.reLaunch({ url: '/pages/login/index' })
      }
    },
  },
})
