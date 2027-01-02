import axios from 'axios'
import type {
  ConversationRequest,
  ConversationResponse,
  MemoryItem,
  SystemStatus,
  VoiceRequest,
  VoiceResponse,
  PersonaSkill,
  PersonaCreateRequest,
  PersonaUpdateRequest,
  PersonaEvaluation,
  Note, Clone, CloneResult, Dialect,
} from '../types'

interface RawMemoriesResponse {
  conversation_id: string
  memories: Array<{
    id: string
    role: string
    content: string
    timestamp: string
  }>
  count: number
}

interface MemoriesResponse {
  conversation_id: string
  memories: MemoryItem[]
  count: number
}

const configured = import.meta.env.VITE_API_BASE_URL ?? ''
export function serverUrl() { return localStorage.getItem('companion.server') || configured }
export function setServerUrl(value: string) {
  const url = value.trim().replace(/\/+$/, '')
  if (url && !/^https:\/\/[^/]+$/.test(url) && !/^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(url)) {
    throw new Error('请填写 HTTPS 服务地址（本机调试可用 localhost）。')
  }
  if (url) localStorage.setItem('companion.server', url)
  else localStorage.removeItem('companion.server')
}
export function getToken() { return sessionStorage.getItem('companion.token') ?? '' }
export function setToken(value: string) {
  if (value.trim() && !/^[!-~]+$/.test(value.trim())) throw new Error('访问密钥请使用可打印的英文字符和数字')
  if (value.trim()) sessionStorage.setItem('companion.token', value.trim())
  else sessionStorage.removeItem('companion.token')
}
const client = axios.create({ timeout: 180_000 })
client.interceptors.request.use(config => {
  config.baseURL = serverUrl()
  const token = getToken()
  if (token) config.headers.set('Authorization', 'Bearer ' + token)
  return config
})

export async function audioSrc(url: string) {
  if (!url.startsWith('/audio/')) throw new Error('音频地址无效')
  const { data } = await client.get<Blob>(url, { responseType: 'blob' })
  return URL.createObjectURL(data)
}

export function failure(e: unknown) {
  const detail = axios.isAxiosError(e) ? e.response?.data?.detail : null
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return '请检查填写的内容或录音文件大小'
  if (!axios.isAxiosError(e) && e instanceof Error) return e.message
  return '暂时无法完成，请检查后端连接后重试'
}

function encodedAudio(file: File) {
  return new Promise<string>((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result).split(',')[1])
    reader.onerror = () => reject(reader.error)
    reader.readAsDataURL(file)
  })
}

export const api = {
  async sessions(id: string): Promise<Array<{ session_id: string; message_count: number; updated_at: string }>> {
    return (await client.get('/api/persona/' + encodeURIComponent(id) + '/sessions')).data
  },

  async reminders() { return (await client.get('/api/reminders')).data as Array<{ id: string; due_at: string }> },

  async dueReminders(): Promise<Array<{ id: string; persona_id: string; title: string; message: string; due_at: string }>> {
    return (await client.get('/api/reminders/due')).data
  },

  async addReminder(persona_id: string, title: string, message: string, due_at: string) {
    return (await client.post('/api/reminders', { persona_id, title, message, due_at })).data
  },

  async dismissReminder(id: string) { await client.post('/api/reminders/' + encodeURIComponent(id) + '/dismiss') },

  async consolidate(id: string, conversation_id: string): Promise<{ saved_notes: string[] }> {
    return (await client.post('/api/persona/' + encodeURIComponent(id) + '/memory/consolidate', { conversation_id })).data
  },

  async importCorpus(id: string, raw_text: string, target_speaker: string) {
    return (await client.post('/api/persona/' + encodeURIComponent(id) + '/corpus', { raw_text, target_speaker })).data as { imported: number; skipped: number }
  },

  async exportBackup(passphrase: string): Promise<{ archive: string }> {
    return (await client.post('/api/backup/export', { passphrase })).data
  },

  async importBackup(passphrase: string, archive: string): Promise<void> {
    await client.post('/api/backup/import', { passphrase, archive, confirm_replace: true })
  },

  async stt(file: File, signal?: AbortSignal): Promise<{ text: string }> {
    const form = new FormData()
    form.append('file', file)
    return (await client.post('/api/stt', form, { timeout: 120_000, signal })).data
  },

  async checkDoubao(speaker_id: string): Promise<CloneResult> {
    return (await client.post('/api/voice-clone/doubao/status', { speaker_id })).data
  },

  async registerDoubao(speaker_id: string, file: File, authorized: boolean, confirm_training: boolean): Promise<CloneResult> {
    return (await client.post('/api/voice-clone/doubao/register', {
      speaker_id, audio_data: await encodedAudio(file), authorized, confirm_training,
    })).data
  },

  async previewGrowth(request: { persona_id?: string; conversation_id?: string; examples: string; feedback: string }):
    Promise<{ style: string; message_count: number; engine: string }> {
    return (await client.post('/api/persona/growth/preview', request)).data
  },

  async dialects(): Promise<Dialect[]> {
    return (await client.get('/api/persona/dialects')).data
  },

  async localVoiceStatus(): Promise<{ ready: boolean; model_id: string; device: string; hint: string }> {
    return (await client.get('/api/voice-clone/voxcpm/status')).data
  },

  async clones(): Promise<Clone[]> {
    return (await client.get('/api/voice-clone/voxcpm')).data.clones
  },

  async addVoice(file: File, name: string, transcript: string, authorized: boolean): Promise<{ voice_id: string }> {
    const audio = await encodedAudio(file)
    return (await client.post('/api/voice-clone/voxcpm', {
      audio_data: audio, voice_name: name, transcript, authorized,
    })).data
  },

  async removeVoice(id: string) {
    await client.delete('/api/voice-clone/voxcpm/' + encodeURIComponent(id))
  },

  async notes(id: string): Promise<Note[]> {
    return (await client.get('/api/persona/' + encodeURIComponent(id) + '/notes')).data
  },

  async saveNote(id: string, text: string, kind: Note['kind'], noteId?: string): Promise<Note[]> {
    const url = '/api/persona/' + encodeURIComponent(id) + '/notes'
    return (noteId ? await client.put(url + '/' + encodeURIComponent(noteId), { text, kind })
      : await client.post(url, { text, kind })).data
  },

  async removeNote(id: string, noteId: string): Promise<Note[]> {
    return (await client.delete('/api/persona/' + encodeURIComponent(id) + '/notes/' + encodeURIComponent(noteId))).data
  },

  async forgetAll(id: string) {
    await client.delete('/api/persona/' + encodeURIComponent(id) + '/memory')
  },

  async health(): Promise<SystemStatus> {
    const { data } = await client.get<SystemStatus>('/health')
    return data
  },

  async sendMessage(request: ConversationRequest): Promise<ConversationResponse> {
    const { data } = await client.post<ConversationResponse>('/api/conversation', request)
    return data
  },

  async textToSpeech(request: VoiceRequest): Promise<VoiceResponse> {
    const { data } = await client.post<VoiceResponse>('/api/tts', request)
    return data
  },

  // ==================== 人格 ====================

  async listPersonas(): Promise<{ personas: PersonaSkill[] }> {
    const { data } = await client.get<{ personas: PersonaSkill[] }>('/api/persona')
    return data
  },

  async getActivePersona(): Promise<{ persona: PersonaSkill }> {
    const { data } = await client.get<{ persona: PersonaSkill }>('/api/persona/active')
    return data
  },

  async activatePersona(personaId: string): Promise<{ persona: PersonaSkill }> {
    const { data } = await client.post<{ persona: PersonaSkill }>(
      `/api/persona/${encodeURIComponent(personaId)}/activate`,
    )
    return data
  },

  async createPersona(request: PersonaCreateRequest): Promise<PersonaSkill> {
    const { data } = await client.post<PersonaSkill>('/api/persona', request)
    return data
  },

  async updatePersona(personaId: string, request: PersonaUpdateRequest): Promise<PersonaSkill> {
    const { data } = await client.put<PersonaSkill>(
      `/api/persona/${encodeURIComponent(personaId)}`,
      request,
    )
    return data
  },

  async deletePersona(personaId: string): Promise<void> {
    await client.delete(`/api/persona/${encodeURIComponent(personaId)}`)
  },

  async distillPersona(sourceText: string, personaName: string): Promise<PersonaSkill> {
    const { data } = await client.post<PersonaSkill>('/api/persona/distill', {
      source_text: sourceText,
      persona_name: personaName,
    })
    return data
  },

  async evaluatePersona(personaId: string): Promise<PersonaEvaluation> {
    const { data } = await client.post<PersonaEvaluation>(
      `/api/persona/${encodeURIComponent(personaId)}/evaluate`,
      {},
      { timeout: 180_000 },
    )
    return data
  },

  async optimizePersona(personaId: string, feedback?: string): Promise<PersonaSkill> {
    const { data } = await client.post<PersonaSkill>(
      `/api/persona/${encodeURIComponent(personaId)}/optimize`,
      { feedback },
      { timeout: 120_000 },
    )
    return data
  },

  // ==================== 多模态 ====================

  async visionChat(image: File, prompt: string, conversationId: string, personaId: string): Promise<{ conversation_id: string; reply: string; image_name?: string }> {
    const form = new FormData()
    form.append('file', image)
    form.append('prompt', prompt)
    form.append('conversation_id', conversationId)
    form.append('persona_id', personaId)
    const { data } = await client.post('/api/multimodal/image', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
      timeout: 120_000,
    })
    return data
  },

  // ==================== 记忆 ====================

  async getMemories(conversationId: string, personaId: string): Promise<MemoriesResponse> {
    const { data } = await client.get<RawMemoriesResponse>(`/api/memories/${encodeURIComponent(conversationId)}`, { params: { persona_id: personaId } })
    return {
      conversation_id: data.conversation_id,
      count: data.count,
      memories: data.memories.map((memory) => ({
        id: memory.id,
        text: memory.content,
        timestamp: memory.timestamp,
        metadata: {
          role: memory.role,
          timestamp: memory.timestamp,
        },
      })),
    }
  },

  async clearMemories(conversationId: string, personaId: string): Promise<void> {
    await client.delete(`/api/memories/${encodeURIComponent(conversationId)}`, { params: { persona_id: personaId } })
  },
}

export type VoiceStreamEvent =
  | { type: 'text_chunk'; content: string }
  | { type: 'audio_pcm'; pcm: string; sample_rate: number; first_chunk_latency_ms: number }
  | { type: 'audio_chunk'; audio_url: string }
  | { type: 'audio_error' | 'error'; error: string }
  | { type: 'audio_end' }
  | { type: 'complete'; full_response: string; remembered?: string }

export async function streamVoice(request: ConversationRequest, signal: AbortSignal, onEvent: (event: VoiceStreamEvent) => void | Promise<void>) {
  const token = getToken()
  const response = await fetch(serverUrl() + '/stream/conversation/sse', {
    method: 'POST', signal, headers: {
      'Content-Type': 'application/json', ...(token ? { Authorization: 'Bearer ' + token } : {}),
    },
    body: JSON.stringify({ ...request, voice_input: true, low_latency_audio: true }),
  })
  if (!response.ok || !response.body) throw new Error('无法连接流式语音服务')
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let pending = '', complete = false
  try {
    while (true) {
      const { done, value } = await reader.read()
      pending += decoder.decode(value, { stream: !done })
      const lines = pending.split('\n')
      pending = lines.pop() ?? ''
      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        const event = JSON.parse(line.slice(6)) as VoiceStreamEvent
        if (event.type === 'error') throw new Error(event.error)
        await onEvent(event)
        if (event.type === 'complete') complete = true
      }
      if (done) break
    }
    if (!complete) throw new Error('语音对话未完成')
  } finally {
    await reader.cancel().catch(() => {})
    reader.releaseLock()
  }
}
