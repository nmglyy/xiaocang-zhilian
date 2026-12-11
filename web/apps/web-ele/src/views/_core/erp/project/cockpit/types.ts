import type { ProjectPortfolio } from '#/api/core/erp-project';

/** 组合项目行：/pm/portfolio 的 projects 元素。 */
export type PortfolioProjectRow = ProjectPortfolio['projects'][number];

/** 驾驶舱表格筛选条件。 */
export interface CockpitFilters {
  /** all | draft | active | completed | closed */
  status: string;
  /** all | healthy | warning | danger */
  health: string;
  keyword: string;
}

export const DEFAULT_FILTERS: CockpitFilters = {
  status: 'all',
  health: 'all',
  keyword: '',
};

/** 健康分色阶，阈值与后端 portfolio_cockpit 保持一致（80 / 60）。 */
export function healthLevel(health?: number): 'danger' | 'healthy' | 'warning' {
  const value = Number(health || 0);
  if (value >= 80) return 'healthy';
  if (value >= 60) return 'warning';
  return 'danger';
}

export function healthLabel(health?: number): string {
  return { healthy: '健康', warning: '预警', danger: '危险' }[
    healthLevel(health)
  ];
}

/** 预算执行率；无预算时返回 0，避免除零。 */
export function executeRate(spent?: number, budget?: number): number {
  const base = Number(budget || 0);
  if (base <= 0) return 0;
  return Math.round((Number(spent || 0) / base) * 1000) / 10;
}
