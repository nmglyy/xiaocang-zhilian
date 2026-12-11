/** 当前账套：写入 localStorage，请求头 X-Account-Book-Id 读取 */

const STORAGE_KEY = 'zq_account_book_id';
const NAME_KEY = 'zq_account_book_name';

export function getAccountBookId(): string {
  try {
    return localStorage.getItem(STORAGE_KEY) || '';
  } catch {
    return '';
  }
}

export function getAccountBookName(): string {
  try {
    return localStorage.getItem(NAME_KEY) || '';
  } catch {
    return '';
  }
}

export function setAccountBook(id: string, name?: string) {
  try {
    if (id) {
      localStorage.setItem(STORAGE_KEY, id);
      if (name) localStorage.setItem(NAME_KEY, name);
    } else {
      localStorage.removeItem(STORAGE_KEY);
      localStorage.removeItem(NAME_KEY);
    }
    window.dispatchEvent(
      new CustomEvent('zq-account-book-changed', { detail: { id, name } }),
    );
  } catch {
    /* ignore */
  }
}
