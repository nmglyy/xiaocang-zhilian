/**
 * 站内消息 / 公告
 */
import { http } from '@/http'
import type { Paginated } from '@/api/crm'

export interface SysMessage {
  id: string
  title: string
  content: string
  msg_type: string
  status: string
  link_type?: string
  link_id?: string
  sender_name?: string
  read_at?: string | null
  created_at?: string
  sys_create_datetime?: string
}

export function getMessageList(params?: {
  page?: number
  pageSize?: number
  msg_type?: string
  status?: string
}) {
  return http.Get<Paginated<SysMessage>>('/message/list', params)
}

export function getMessageUnreadCount() {
  return http.Get<{ total: number; by_type?: Record<string, number> }>('/message/unread-count')
}

export function getMessageDetail(id: string) {
  return http.Get<SysMessage>(`/message/${id}`)
}

export function markMessageRead(id: string) {
  return http.Post(`/message/${id}/read`, {})
}

export function markAllMessagesRead() {
  return http.Post('/message/read-all', {})
}

export interface UserAnnouncement {
  id: string
  title: string
  content?: string
  status?: string
  is_read?: boolean
  published_at?: string | null
  sys_create_datetime?: string
}

export function getMyAnnouncementList(params?: { page?: number; pageSize?: number }) {
  return http.Get<Paginated<UserAnnouncement>>('/announcement/user/list', params)
}

export function getAnnouncementUnreadCount() {
  return http.Get<{ total?: number; count?: number } | number>('/announcement/user/unread-count')
}

export function getMyAnnouncementDetail(id: string) {
  return http.Get<UserAnnouncement>(`/announcement/user/${id}`)
}

export function markAnnouncementRead(id: string) {
  return http.Post(`/announcement/user/${id}/read`, {})
}
