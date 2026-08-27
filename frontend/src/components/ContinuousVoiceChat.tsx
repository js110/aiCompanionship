import React from 'react'
import { PhoneCall, PhoneOff, Loader2, MessageCircle, Volume2 } from 'lucide-react'
import useContinuousVoice from '../hooks/useContinuousVoice'
import type { VoicePhase } from '../types'

interface ContinuousVoiceChatProps {
  conversationId: string
  onExchangeComplete?: (userText: string, assistantText: string) => void
}

const PHASE_META: Record<VoicePhase, { label: string; color: string; dot: string }> = {
  idle: { label: '未开始', color: 'text-gray-600', dot: 'bg-gray-400' },
  listening: { label: '聆听中，请开口说话', color: 'text-blue-700', dot: 'bg-blue-500' },
  recording: { label: '正在听你说话...', color: 'text-blue-700', dot: 'bg-blue-500 animate-pulse' },
  thinking: { label: '思考中...', color: 'text-amber-700', dot: 'bg-amber-500 animate-pulse' },
  speaking: { label: 'AI回复中（大声说话可打断）', color: 'text-green-700', dot: 'bg-green-500 animate-pulse' },
}

const ContinuousVoiceChat: React.FC<ContinuousVoiceChatProps> = ({
  conversationId,
  onExchangeComplete,
}) => {
  const {
    phase,
    partialUserText,
    assistantText,
    error,
    firstAudioLatencyMs,
    isRunning,
    start,
    stop,
    sendPresetMessage,
  } = useContinuousVoice({
    conversationId,
    onExchangeComplete,
  })

  const meta = PHASE_META[phase]

  return (
    <div className="continuous-voice-chat">
      {/* 状态显示 */}
      <div className="mb-4">
        <div
          className={`flex items-center space-x-2 px-4 py-2 rounded-lg ${
            phase === 'idle'
              ? 'bg-gray-50 border border-gray-200'
              : 'bg-white border border-blue-200 shadow-sm'
          }`}
        >
          <div className={`w-3 h-3 rounded-full ${meta.dot}`}></div>
          <span className={`text-sm font-medium ${meta.color}`}>{meta.label}</span>
          {firstAudioLatencyMs !== null && (
            <span className="ml-auto text-xs text-gray-400">
              首句音频延迟 {firstAudioLatencyMs}ms
            </span>
          )}
        </div>

        {error && (
          <div className="mt-2 p-2 bg-red-50 border border-red-200 rounded-lg">
            <p className="text-sm text-red-600">{error}</p>
          </div>
        )}
      </div>

      {/* 实时字幕 */}
      {(partialUserText || assistantText) && (
        <div className="mb-4 space-y-2">
          {partialUserText && (
            <div className="p-3 bg-blue-50 border border-blue-100 rounded-lg">
              <div className="flex items-center text-xs text-blue-500 mb-1">
                <MessageCircle className="w-3 h-3 mr-1" />
                你说的
              </div>
              <p className="text-sm text-blue-900">{partialUserText}</p>
            </div>
          )}
          {assistantText && (
            <div className="p-3 bg-green-50 border border-green-100 rounded-lg">
              <div className="flex items-center text-xs text-green-600 mb-1">
                <Volume2 className="w-3 h-3 mr-1" />
                AI正在说
              </div>
              <p className="text-sm text-green-900 whitespace-pre-wrap">{assistantText}</p>
            </div>
          )}
        </div>
      )}

      {/* 控制按钮 */}
      <div className="flex flex-wrap gap-3">
        {!isRunning ? (
          <button
            onClick={start}
            className="flex items-center space-x-2 px-5 py-2.5 rounded-lg transition-all bg-gradient-to-r from-green-500 to-emerald-600 text-white hover:from-green-600 hover:to-emerald-700 shadow"
          >
            <PhoneCall className="w-4 h-4" />
            <span className="text-sm font-medium">开始连续对话</span>
          </button>
        ) : (
          <button
            onClick={stop}
            className="flex items-center space-x-2 px-5 py-2.5 rounded-lg transition-all bg-gradient-to-r from-red-500 to-pink-600 text-white hover:from-red-600 hover:to-pink-700 shadow"
          >
            <PhoneOff className="w-4 h-4" />
            <span className="text-sm font-medium">结束对话</span>
          </button>
        )}

        {isRunning && phase === 'idle' && (
          <div className="flex items-center text-xs text-gray-400">
            <Loader2 className="w-3 h-3 animate-spin mr-1" />
            正在准备麦克风...
          </div>
        )}
      </div>

      {/* 使用说明 */}
      <div className="mt-4 p-3 bg-blue-50 border border-blue-200 rounded-lg">
        <h4 className="text-sm font-medium text-blue-800 mb-2">连续对话说明：</h4>
        <ul className="text-xs text-blue-700 space-y-1">
          <li>• 点击"开始连续对话"后无需任何按键，直接说话即可</li>
          <li>• 停顿约1秒自动发送；AI回复完自动回到聆听状态</li>
          <li>• AI说话时你可以随时插话打断（建议戴耳机避免回声干扰）</li>
          <li>• 人格设置来自"回复风格"页面的当前激活人格</li>
        </ul>
      </div>

      {/* 快捷测试语料 */}
      {!isRunning && (
        <div className="mt-3 flex flex-wrap gap-2">
          {['你好呀，今天过得怎么样？', '给我讲个笑话吧', '我最近有点累，想聊聊'].map((t) => (
            <button
              key={t}
              onClick={() => void sendPresetMessage(t)}
              className="px-3 py-1.5 text-xs border border-gray-200 rounded-full hover:bg-gray-50 transition-colors text-gray-600"
            >
              🎯 {t}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

export default ContinuousVoiceChat
