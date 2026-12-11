import { defineStore } from 'pinia';
export const useAppContextStore = defineStore('app-context', {
  state: () => ({ ready: true }),
});
export default useAppContextStore;
