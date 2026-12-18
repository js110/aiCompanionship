import { useEffect, useState } from 'react'
import { Mic, MicOff, PhoneCall, PhoneOff, SlidersHorizontal, Square } from 'lucide-react'
import useContinuousVoice from '../hooks/useContinuousVoice'
import { api } from '../lib/api'
import { callVoices } from '../lib/callVoices'
import type { PersonaSkill, VoicePhase } from '../types'

interface Props {
  conversationId: string
  profile: PersonaSkill
  onSettings: () => void
  onExchangeComplete: (userText: string, assistantText: string) => void
}

const labels: Record<VoicePhase, string> = {
  idle: '准备通话', connecting: '正在连接…', listening: '已接通，请说话',
  recording: '正在听你说', thinking: '等待回应', speaking: '正在回应',
}

export default function ContinuousVoiceChat({ conversationId, profile, onSettings, onExchangeComplete }: Props) {
  const [status, setStatus] = useState<'checking' | 'ready' | 'missing' | 'error'>('checking')
  const call = useContinuousVoice({ conversationId, personaId: profile.id, onExchangeComplete })
  const idle = call.phase === 'idle'
  const connecting = call.phase === 'connecting'
  const busy = call.phase === 'speaking' || call.phase === 'thinking'

  useEffect(() => {
    api.health().then(data => setStatus(data.s2s_configured ? 'ready' : 'missing'))
      .catch(() => setStatus('error'))
  }, [])

  return <>
    <div className="well">
      <div className="flex items-center justify-between gap-2">
        <h3 className="flex-1" role="status">{call.muted && !busy ? '麦克风已静音' : labels[call.phase]}</h3>
        <small>豆包 · Seeduplex</small>
      </div>
      <div className="row">
        <span className="text-sm">{callVoices[profile.call_voice] ?? '豆包复刻音色'}</span>
        {idle && <button className="quiet ml-auto" onClick={onSettings}><SlidersHorizontal/>调整音色</button>}
        {call.latency !== undefined && <small className="ml-auto">语音结束至首包 {call.latency} ms</small>}
      </div>
    </div>
    {status === 'missing' && <p className="notice" role="alert">请在后端 backend/.env 中设置 DOUBAO_API_KEY，重启后端后重新打开通话。</p>}
    {status === 'error' && <p className="notice" role="alert">无法连接后端，请检查服务并重新打开通话。</p>}
    {call.error && <p className="notice" role="alert">{call.error}</p>}
    {idle ? <button className="primary full" disabled={status !== 'ready'} onClick={call.start}>
      <PhoneCall/>{status === 'checking' ? '正在检查服务…' : '开始通话'}
    </button> : <div className="flex flex-wrap gap-2">
      {!connecting && <button className="secondary" aria-pressed={call.muted} onClick={call.toggleMute}>
        {call.muted ? <MicOff size={16}/> : <Mic size={16}/>}{call.muted ? '取消静音' : '静音'}
      </button>}
      {busy && <button className="secondary" onClick={call.interrupt}><Square size={14}/>打断</button>}
      <button className="secondary text-red-700 ml-auto" onClick={call.stop}>
        <PhoneOff size={16}/>{connecting ? '取消连接' : '结束通话'}
      </button>
    </div>}
    {(call.user || call.reply) && <div className="break-words">
      {call.user && <div className="note"><small>你</small><p>{call.user}</p></div>}
      {call.reply && <div className="note"><small>{profile.name} · AI</small><p>{call.reply}</p></div>}
    </div>}
    <p className="hint">可以直接插话，建议佩戴耳机。通话时麦克风音频、角色设定、近期对话和部分记忆会发送至豆包。完整播放的对话会以文字保存到当前聊天。关闭面板即挂断。</p>
  </>
}
