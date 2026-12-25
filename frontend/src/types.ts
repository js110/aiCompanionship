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
  persona_id?: string
  message: string
  conversation_id?: string
  voice_input?: boolean
  stream?: boolean
}

export interface ConversationResponse {
  conversation_id: string
  message: string
  audio_url?: string
  audio_error?: string
  remembered?: string
  timestamp: string
}

export interface VoiceRequest {
  text: string
  voice_model?: string
  voice_id?: string | null
  dialect?: string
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
  s2s_configured: boolean
  memory_available: boolean
  auth_required: boolean
  uptime: number
}

export interface ApiError {
  message: string
  code?: string
  details?: any
}

// ==================== 人格Skill系统 ====================

export interface PersonaStyleParameters {
  tone: number
  creativity: number
  formality: number
  humor: number
  empathy: number
}

export const modes = { companion: '日常陪伴', idol: '偶像灵感', memorial: '亲人纪念' }

export interface CompanionSettings {
  mode: keyof typeof modes
  dialect: string
  voice_id: string | null
  call_voice: string
  auto_memory: boolean
}

export interface Dialect { id: string; name: string; example: string }
export interface Clone { clone_id: string; name: string; authorized?: boolean; audio_exists: boolean }
export interface Note {
  id: string
  text: string
  kind: 'fact' | 'story' | 'style'
  source: 'manual' | 'chat' | 'consolidated'
  updated: string
}

export interface GrowthChange {
  action: 'apply' | 'undo' | 'clear'
  text?: string
  expected_updated_at: string
}

export interface CloneResult {
  speaker_id: string
  status: number
  ready: boolean
  remaining: number | null
  demo_url: string | null
}

export interface PersonaSkill extends CompanionSettings {
  growth: { text: string; at: string }[]
  id: string
  name: string
  avatar?: string | null
  active_session_id: string
  description: string
  version: string
  author: string
  system_prompt: string
  style_parameters: PersonaStyleParameters
  custom_instructions: string
  tags: string[]
  is_builtin: boolean
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface PersonaCreateRequest extends Partial<CompanionSettings> {
  initial_style?: string
  avatar?: string | null
  name: string
  description?: string
  system_prompt?: string
  style_parameters?: PersonaStyleParameters
  custom_instructions?: string
  tags?: string[]
}

export interface PersonaUpdateRequest extends Partial<CompanionSettings> {
  growth_change?: GrowthChange
  avatar?: string | null
  active_session_id?: string | null
  name?: string
  description?: string
  system_prompt?: string
  style_parameters?: PersonaStyleParameters
  custom_instructions?: string
  tags?: string[]
}

// 连续语音状态机
export type VoicePhase = 'idle' | 'connecting' | 'listening' | 'recording' | 'thinking' | 'speaking'

// 人格质量评估
export interface PersonaEvaluation {
  persona_id: string
  consistency: number
  naturalness: number
  distinctiveness: number
  overall: number
  comments: string
  sample_replies: string[]
  evaluated_at: string
}

export interface PersonaHistoryEntry {
  kind: 'evaluation' | 'optimization'
  summary: string
  data: Record<string, any>
  at: string
}