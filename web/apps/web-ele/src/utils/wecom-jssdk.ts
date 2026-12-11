/**
 * 企微侧边栏 JS-SDK：自动获取当前外部联系人 external_userid
 */
import { getCrmWecomJsapiSignatureApi } from '#/api/core/crm';

const WW_SDK_SRC = 'https://wwcdn.weixin.qq.com/node/open/js/wecom-jssdk-2.0.2.js';

type WwSdk = {
  register: (opts: Record<string, unknown>) => void;
  getCurExternalContact: () => Promise<{ userId?: string }>;
};

declare global {
  interface Window {
    ww?: WwSdk;
  }
}

let sdkLoading: Promise<WwSdk> | null = null;

function pageUrlForSign(): string {
  // 官方要求：签名 URL 不含 #hash
  return window.location.href.split('#')[0] || window.location.href;
}

function loadWwSdk(): Promise<WwSdk> {
  if (window.ww?.register) {
    return Promise.resolve(window.ww);
  }
  if (sdkLoading) return sdkLoading;
  sdkLoading = new Promise((resolve, reject) => {
    const existed = document.querySelector(`script[src="${WW_SDK_SRC}"]`);
    if (existed) {
      const t = window.setInterval(() => {
        if (window.ww?.register) {
          window.clearInterval(t);
          resolve(window.ww);
        }
      }, 50);
      window.setTimeout(() => {
        window.clearInterval(t);
        reject(new Error('企微 JS-SDK 加载超时'));
      }, 8000);
      return;
    }
    const s = document.createElement('script');
    s.src = WW_SDK_SRC;
    s.async = true;
    s.onload = () => {
      if (window.ww?.register) resolve(window.ww);
      else reject(new Error('企微 JS-SDK 未挂载 window.ww'));
    };
    s.onerror = () => reject(new Error('企微 JS-SDK 脚本加载失败'));
    document.head.appendChild(s);
  });
  return sdkLoading;
}

function isLikelyWeComEnv(): boolean {
  const ua = navigator.userAgent || '';
  return /wxwork/i.test(ua) || /MicroMessenger/i.test(ua);
}

/**
 * 在企微客户端内获取当前外部联系人 userid；非企微环境返回 null。
 */
export async function getWecomCurExternalUserid(): Promise<string | null> {
  if (!isLikelyWeComEnv()) {
    return null;
  }
  const url = pageUrlForSign();
  const sign = await getCrmWecomJsapiSignatureApi(url);
  if (!sign?.corpId || !sign?.signature || !sign?.agentSignature) {
    throw new Error('JS-SDK 签名不完整');
  }

  const ww = await loadWwSdk();
  ww.register({
    corpId: sign.corpId,
    agentId: sign.agentId,
    jsApiList: sign.jsApiList || ['getCurExternalContact'],
    getConfigSignature: async () => ({
      timestamp: sign.timestamp,
      nonceStr: sign.nonceStr,
      signature: sign.signature,
    }),
    getAgentConfigSignature: async () => ({
      timestamp: sign.timestamp,
      nonceStr: sign.nonceStr,
      signature: sign.agentSignature,
    }),
  });

  const res = await ww.getCurExternalContact();
  const uid = (res?.userId || '').trim();
  return uid || null;
}
