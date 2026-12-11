export interface PageQuery {
  page?: number;
  pageSize?: number;
  [key: string]: any;
}

export interface PageResult<T> {
  items: T[];
  total: number;
}
