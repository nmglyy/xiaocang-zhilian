import { http } from '@/http'

export type OAuthProvider = 'dingtalk' | 'wecom'

export interface OAuthAuthorizeResult {
  authorize_url: string
}

export interface OAuthLoginResult {
  access_token: string
  refresh_token: string
  expire_time?: number
  user_info: {
    id: string
    username: string
    name?: string
    email?: string
    avatar?: string
    user_type?: number
    is_superuser?: boolean
  }
}

/** 获取 OAuth 授权 URL；client=h5 走移动端授权 */
export function getOAuthAuthorizeUrl(provider: OAuthProvider, state?: string, client: 'web' | 'h5' = 'h5') {
  return http.Get<OAuthAuthorizeResult>(`/oauth/${provider}/authorize`, {
    state: state || '',
    client,
  })
}

/** 用授权码换本系统 JWT */
export function oauthCallback(provider: OAuthProvider, code: string, state?: string) {
  return http.Post<OAuthLoginResult>(`/oauth/${provider}/callback`, {
    code,
    state: state || undefined,
  })
}
