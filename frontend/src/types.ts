export interface Message {
  id: string
  role: 'user' | 'assistant' | 'system'
  content: string
  timestamp: Date
  audioUrl?: string
}

export interface Conversation {
  id: string
  title: string
  lastMessage: string
  timestamp: Date
  messageCount: number
}

export interface ConversationRequest {
  message: string
  conversation_id?: string
  voice_input?: boolean
  stream?: boolean
}

export interface ConversationResponse {
  conversation_id: string
  message: string
  audio_url?: string
  timestamp: string
}

export interface VoiceRequest {
  text: string
  voice_model?: string
  speed?: number
  pitch?: number
}

export interface VoiceResponse {
  audio_url: string
  text: string
  duration: number
}

export interface MemoryItem {
  id: string
  text: string
  metadata: Record<string, any>
  timestamp: string
}

export interface SystemStatus {
  status: string
  llm_available: boolean
  tts_available: boolean
  stt_available: boolean
  memory_available: boolean
  uptime: number
}

export interface ApiError {
  message: string
  code?: string
  details?: any
}