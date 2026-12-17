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
  StreamEvent, Note, Clone, Dialect,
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

const client = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? '',
  timeout: 180_000,
})

export function audioSrc(url: string) {
  return (import.meta.env.VITE_API_BASE_URL ?? '') + url
}

export function failure(e: unknown) {
  const detail = axios.isAxiosError(e) ? e.response?.data?.detail : null
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return '请检查填写的内容或录音文件大小'
  return '暂时无法完成，请检查后端连接后重试'
}

export const api = {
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
    const audio = await new Promise<string>((resolve, reject) => {
      const reader = new FileReader()
      reader.onload = () => resolve(String(reader.result).split(',')[1])
      reader.onerror = reject
      reader.readAsDataURL(file)
    })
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

  async speechToText(audio: Blob, signal?: AbortSignal): Promise<{ text: string }> {
    const form = new FormData()
    const extension = audio.type.includes('webm') ? 'webm' : audio.type.includes('ogg') ? 'ogg' : 'wav'
    form.append('file', audio, `recording.${extension}`)
    const { data } = await client.post<{ text: string }>('/api/stt', form, { signal })
    return data
  },

  /**
   * SSE流式对话：产出 text_chunk / audio_chunk / audio_end / complete / error 事件
   */
  async *streamConversation(
    request: ConversationRequest,
    signal?: AbortSignal,
  ): AsyncGenerator<StreamEvent> {
    const base = import.meta.env.VITE_API_BASE_URL ?? ''
    const response = await fetch(`${base}/stream/conversation/sse`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: request.message,
        persona_id: request.persona_id,
        conversation_id: request.conversation_id,
        voice_input: request.voice_input ?? false,
      }),
      signal,
    })

    if (!response.ok || !response.body) {
      throw new Error(`SSE请求失败: ${response.status}`)
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })

      let boundary: number
      while ((boundary = buffer.indexOf('\n\n')) !== -1) {
        const rawEvent = buffer.slice(0, boundary)
        buffer = buffer.slice(boundary + 2)
        for (const line of rawEvent.split('\n')) {
          if (!line.startsWith('data: ')) continue
          try {
            yield JSON.parse(line.slice(6)) as StreamEvent
          } catch {
            // 忽略无法解析的事件
          }
        }
      }
    }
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
