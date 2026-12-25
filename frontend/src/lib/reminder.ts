import { Capacitor } from '@capacitor/core'
import { LocalNotifications } from '@capacitor/local-notifications'
import { api } from './api'

type Reminder = { id: string; due_at: string }
function nativeId(id: string) {
  return parseInt(id.slice(0, 7), 16) || 1
}

export async function syncDeviceReminders(requestPermission = false) {
  if (!Capacitor.isNativePlatform()) return
  const permission = requestPermission
    ? await LocalNotifications.requestPermissions()
    : await LocalNotifications.checkPermissions()
  if (permission.display !== 'granted') return
  const pending = (await api.reminders()) as Reminder[]
  const future = pending.filter(item => new Date(item.due_at).getTime() > Date.now()).slice(0, 32)
  const planned = new Set(future.map(item => nativeId(item.id)))
  const { notifications } = await LocalNotifications.getPending()
  const obsolete = notifications.filter(item => !planned.has(item.id))
  if (obsolete.length) await LocalNotifications.cancel({ notifications: obsolete })
  if (future.length) await LocalNotifications.schedule({ notifications: future.map(item => ({
    id: nativeId(item.id),
    title: '小伴有件事想提醒你',
    body: '打开小伴查看提醒',
    schedule: { at: new Date(item.due_at) },
  })) })
}

export async function cancelDeviceReminder(id: string) {
  if (Capacitor.isNativePlatform()) await LocalNotifications.cancel({ notifications: [{ id: nativeId(id) }] })
}
