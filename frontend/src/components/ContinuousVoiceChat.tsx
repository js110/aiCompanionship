import { useEffect, useRef, useState } from 'react'
import { AudioLines, Subtitles, Mic, MicOff, PhoneCall, PhoneOff, SlidersHorizontal, Square } from 'lucide-react'
import useContinuousVoice from '../hooks/useContinuousVoice'
import { api } from '../lib/api'
import { callVoices } from '../lib/callVoices'
import type { PersonaSkill, VoicePhase } from '../types'
import Portrait from './Portrait'
import CascadeVoiceChat from './CascadeVoiceChat'

interface Props {
  conversationId: string
  profile: PersonaSkill
  dialect: string
  onSettings: () => void
  onExchangeComplete: (userText: string, assistantText: string) => void
}

const labels: Record<VoicePhase, string> = {
  idle: '准备通话', connecting: '正在连接…', listening: '已接通，请说话',
  recording: '正在听你说', thinking: '等待回应', speaking: '正在回应',
}

function Duration({ since }: { since: number }) {
  const [seconds, setSeconds] = useState(0)
  useEffect(() => {
    const id = window.setInterval(() => setSeconds(Math.floor((performance.now() - since) / 1000)), 500)
    return () => clearInterval(id)
  }, [since])
  return <time>{[Math.floor(seconds / 60), seconds % 60].map(n => String(n).padStart(2, '0')).join(':')}</time>
}

// Draw a short history of the actual signal, keeping audio frames out of React state.
function Waveform({ meter }: { meter?: AnalyserNode }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  useEffect(() => {
    const ctx = canvas.current?.getContext('2d')
    if (!ctx) return
    const samples = new Float32Array(meter?.fftSize ?? 0)
    const peaks = new Float32Array(39)
    let frame = 0, previous = -50
    const reduced = matchMedia('(prefers-reduced-motion: reduce)')
    function draw(now: number) {
      if (!ctx) return
      if (meter && !reduced.matches) frame = requestAnimationFrame(draw)
      if (now - previous < 40) return
      previous = now
      meter?.getFloatTimeDomainData(samples)
      let energy = 0
      for (const s of samples) energy += s * s
      peaks.copyWithin(0, 1)
      peaks[peaks.length - 1] = Math.min(1, Math.sqrt(energy / (samples.length || 1)) * 7)
      ctx.clearRect(0, 0, 390, 90)
      ctx.strokeStyle = getComputedStyle(ctx.canvas).color
      ctx.lineWidth = 6
      ctx.lineCap = 'round'
      ctx.beginPath()
      peaks.forEach((peak, i) => {
        const extent = 1 + peak * 39
        ctx.moveTo(i * 10 + 5, 45 - extent)
        ctx.lineTo(i * 10 + 5, 45 + extent)
      })
      ctx.stroke()
    }
    draw(0)
    return () => cancelAnimationFrame(frame)
  }, [meter])
  return <canvas ref={canvas} width={390} height={90} aria-hidden="true"/>
}

function CaptionsPanel({ user, reply, name }: { user: string; reply: string; name: string }) {
  const box = useRef<HTMLDivElement>(null)
  const follow = useRef(true)
  useEffect(() => {
    if (box.current && follow.current) box.current.scrollTop = box.current.scrollHeight
  }, [user, reply])
  return <div className="subtitles" ref={box} onScroll={e => {
    const el = e.currentTarget
    follow.current = el.scrollHeight - el.scrollTop - el.clientHeight < 24
  }}>
    {user && <p><small>你</small>{user}</p>}
    {reply && <p><small>{name} · AI</small>{reply}</p>}
  </div>
}

export default function ContinuousVoiceChat({ conversationId, profile, dialect, onSettings, onExchangeComplete }: Props) {
  const [status, setStatus] = useState<'checking' | 'ready' | 'cascade' | 'missing' | 'error'>('checking')
  const [showText, setShowText] = useState(true)
  const call = useContinuousVoice({ conversationId, personaId: profile.id, onExchangeComplete })
  const idle = call.phase === 'idle'
  const connecting = call.phase === 'connecting'
  const busy = call.phase === 'speaking' || call.phase === 'thinking'

  useEffect(() => {
    api.health().then(data => setStatus(data.s2s_configured ? 'ready' : data.llm_available && data.stt_available && data.tts_available ? 'cascade' : 'missing'))
      .catch(() => setStatus('error'))
  }, [])

  if (status === 'cascade') return <CascadeVoiceChat conversationId={conversationId} profile={profile} onExchangeComplete={onExchangeComplete}/>

  return <section className="call" data-phase={call.phase}>
    <div className="call-stage">
      <div className="call-face"><Portrait profile={profile}/></div>
      <h2 className="truncate">{profile.name}</h2>
      <p className="call-details">AI 模拟 · {dialect} · <span>{callVoices[profile.call_voice] ?? '豆包复刻音色'}</span></p>
      {idle ? <button className="quiet" onClick={onSettings}><SlidersHorizontal/>调整音色</button> : <>
        <div className="call-state">
          {call.connectedAt !== undefined && <Duration since={call.connectedAt}/>}
          <span role="status">{call.muted && !busy ? '麦克风已静音' : labels[call.phase]}</span>
        </div>
        <Waveform meter={call.meter}/>
      </>}
    </div>
    <div className="call-body">
      {status === 'missing' && <p className="notice" role="alert">请在后端 backend/.env 中设置 DOUBAO_API_KEY，重启后端后重新打开通话。</p>}
      {status === 'error' && <p className="notice" role="alert">无法连接后端，请检查服务并重新打开通话。</p>}
      {call.error && <p className="notice" role="alert">{call.error}</p>}
      {idle && <div className="call-info">
        <strong><AudioLines size={17}/>豆包实时语音 · Seeduplex</strong>
        <p>接通后可随时插话。麦克风音频、角色设定、近期对话和部分记忆会发给豆包。完整播放的对话会以文字保存在聊天中。</p>
      </div>}
      {!idle && showText && (call.user || call.reply) && <CaptionsPanel user={call.user} reply={call.reply} name={profile.name}/>}
    </div>
    <div className="call-footer">
      {idle ? <button className="primary dial" disabled={status !== 'ready'} onClick={call.start}>
        <PhoneCall/>{status === 'checking' ? '正在检查服务…' : '开始通话'}
      </button> : <div className="call-controls">
        {!connecting && <>
          <button aria-pressed={call.muted} onClick={call.toggleMute}>
            <span>{call.muted ? <MicOff/> : <Mic/>}</span>{call.muted ? '取消静音' : '静音'}
          </button>
          <button aria-pressed={showText} onClick={() => setShowText(!showText)}>
            <span><Subtitles/></span>{showText ? '隐藏字幕' : '显示字幕'}
          </button>
          <button disabled={!busy} onClick={call.interrupt}><span><Square size={18}/></span>打断</button>
        </>}
        <button className="hangup" onClick={call.stop}>
          <span><PhoneOff/></span>{connecting ? '取消连接' : '结束通话'}
        </button>
      </div>}
      <p>{idle ? '建议佩戴耳机' : '关闭页面即挂断'}{call.latency !== undefined && ' · 语音结束至首包 ' + call.latency + ' ms'}</p>
    </div>
  </section>
}
