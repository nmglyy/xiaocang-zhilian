/** 检测是否运行在钉钉 / 企业微信内置浏览器（H5） */
export type ImClient = 'dingtalk' | 'wecom' | 'other'

export function detectImClient(): ImClient {
  // #ifdef H5
  const ua = (typeof navigator !== 'undefined' ? navigator.userAgent : '').toLowerCase()
  if (/dingtalk/i.test(ua))
    return 'dingtalk'
  if (/wxwork/i.test(ua) || /micromessenger/i.test(ua) && /wxwork/i.test(ua))
    return 'wecom'
  // 企微 UA 含 wxwork
  if (ua.includes('wxwork'))
    return 'wecom'
  // #endif
  return 'other'
}

/** 组装 OAuth state：provider|h5|redirectPath */
export function buildOAuthState(provider: ImClient | string, redirectPath: string): string {
  const path = redirectPath || '/pages/work/index'
  return `${provider}|h5|${path}`
}

export function parseOAuthState(state: string): { provider: string, redirect: string } {
  const raw = state || ''
  const parts = raw.split('|')
  if (parts.length >= 3 && parts[1] === 'h5') {
    return {
      provider: parts[0] || '',
      redirect: parts.slice(2).join('|') || '/pages/work/index',
    }
  }
  // 兼容纯 provider
  if (raw === 'dingtalk' || raw === 'wecom')
    return { provider: raw, redirect: '/pages/work/index' }
  return { provider: '', redirect: '/pages/work/index' }
}
