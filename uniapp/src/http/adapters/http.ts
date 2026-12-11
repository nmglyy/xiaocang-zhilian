import type { CustomRequestOptions, IResponse } from '../types'
import { useUserStore } from '@/store/userStore'
import { toLoginPage } from '@/utils/toLoginPage'
import { ResultEnum } from '../tools/enum'

const BASE_URL = import.meta.env.VITE_API_BASE_URL || ''
const API_PREFIX = import.meta.env.VITE_APP_BASE_API || '/api/core'

function isBizWrapped(data: unknown): data is IResponse<unknown> {
  return !!data && typeof data === 'object' && 'code' in (data as object)
}

export function http<T>(options: CustomRequestOptions) {
  return new Promise<T>((resolve, reject) => {
    let url = options.url
    if (!url.startsWith('http://') && !url.startsWith('https://')) {
      url = `${BASE_URL}${API_PREFIX}${url}`
    }

    uni.request({
      ...options,
      url,
      dataType: 'json',
      // #ifndef MP-WEIXIN
      responseType: 'json',
      // #endif
      success: (res) => {
        const body = res.data as any
        const bizCode = isBizWrapped(body) ? body.code : undefined
        const isUnauthorized = res.statusCode === 401 || bizCode === 401 || bizCode === 40100

        if (isUnauthorized) {
          const isAuthPath = /\/login$|\/refresh_token$|\/oauth\//.test(url)
          if (!isAuthPath) {
            try {
              useUserStore().clearAll()
            } catch {
              /* pinia 未就绪 */
            }
            let redirect = ''
            try {
              const pages = getCurrentPages()
              const cur = pages[pages.length - 1] as any
              if (cur?.route) {
                const q = cur.options || cur.$page?.options || {}
                const qs = Object.keys(q)
                  .map(k => `${k}=${encodeURIComponent(q[k])}`)
                  .join('&')
                redirect = `/${cur.route}${qs ? `?${qs}` : ''}`
              }
            } catch {
              /* ignore */
            }
            const queryString = redirect
              ? `?redirect=${encodeURIComponent(redirect)}`
              : ''
            toLoginPage({ mode: 'reLaunch', queryString })
          }
          const msg = body?.msg || body?.detail || body?.message || '未授权'
          return reject(new Error(msg))
        }

        if (res.statusCode >= 200 && res.statusCode < 300) {
          // { code, data, msg } 包装（部分接口 / 业务异常）
          if (isBizWrapped(body) && bizCode !== undefined && bizCode !== null) {
            if (bizCode === ResultEnum.Success0 || bizCode === ResultEnum.Success200) {
              return resolve((body.data !== undefined ? body.data : body) as T)
            }
            if (!options.hideErrorToast) {
              uni.showToast({
                icon: 'none',
                title: body.msg || body.message || body.detail || '请求错误',
              })
            }
            return reject(new Error(body.msg || body.message || '请求错误'))
          }
          // Django Ninja 直接返回 Schema（login / userinfo / CRM 列表等）
          return resolve(body as T)
        }

        if (!options.hideErrorToast) {
          uni.showToast({
            icon: 'none',
            title: body?.msg || body?.detail || '请求错误',
          })
        }
        reject(new Error(body?.msg || body?.detail || `HTTP ${res.statusCode}`))
      },
      fail(err) {
        uni.showToast({
          icon: 'none',
          title: '网络错误，换个网络试试',
        })
        reject(err)
      },
    })
  })
}

export function httpGet<T>(
  url: string,
  query?: Record<string, any>,
  header?: Record<string, any>,
  options?: Partial<CustomRequestOptions>,
) {
  return http<T>({
    url,
    query,
    method: 'GET',
    header,
    ...options,
  })
}

export function httpPost<T>(
  url: string,
  data?: Record<string, any>,
  query?: Record<string, any>,
  header?: Record<string, any>,
  options?: Partial<CustomRequestOptions>,
) {
  return http<T>({
    url,
    query,
    data,
    method: 'POST',
    header,
    ...options,
  })
}

export function httpPut<T>(
  url: string,
  data?: Record<string, any>,
  query?: Record<string, any>,
  header?: Record<string, any>,
  options?: Partial<CustomRequestOptions>,
) {
  return http<T>({
    url,
    data,
    query,
    method: 'PUT',
    header,
    ...options,
  })
}

export function httpDelete<T>(
  url: string,
  query?: Record<string, any>,
  header?: Record<string, any>,
  options?: Partial<CustomRequestOptions>,
) {
  return http<T>({
    url,
    query,
    method: 'DELETE',
    header,
    ...options,
  })
}

http.get = httpGet
http.post = httpPost
http.put = httpPut
http.delete = httpDelete
http.Get = httpGet
http.Post = httpPost
http.Put = httpPut
http.Delete = httpDelete
