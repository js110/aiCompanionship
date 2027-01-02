import { useEffect, useRef, useState } from 'react'
import { Mic, Square, PhoneOff } from 'lucide-react'
import { api, audioSrc, failure, streamVoice } from '../lib/api'
import type { PersonaSkill } from '../types'

interface Props {
  conversationId: string
  profile: PersonaSkill
  onExchangeComplete: (user: string, reply: string) => void
}

// A turn-based fallback: no microphone recording during playback, no claim
// of full duplex. The native S2S mode remains the preferred full-duplex path.
export default function CascadeVoiceChat({ conversationId, profile, onExchangeComplete }: Props) {
  const [phase, setPhase] = useState<'idle'|'recording'|'thinking'|'speaking'>('idle')
  const [user, setUser] = useState('')
  const [reply, setReply] = useState('')
  const [notice, setNotice] = useState('')
  const [latency, setLatency] = useState<number>()
  const context = useRef<AudioContext>()
  const media = useRef<MediaStream>()
  const recorder = useRef<MediaRecorder>()
  const request = useRef<AbortController>()
  const generation = useRef(0)
  const nodes = useRef(new Set<AudioBufferSourceNode>())
  const cursor = useRef(0)
  const recordTimeout = useRef<number>()

  function stop() {
    generation.current++
    request.current?.abort()
    request.current = undefined
    window.clearTimeout(recordTimeout.current)
    if (recorder.current?.state === 'recording') {
      recorder.current.onstop = null
      recorder.current.stop()
    }
    media.current?.getTracks().forEach(t => t.stop())
    nodes.current.forEach(n => { n.onended = null; try { n.stop() } catch { /* already ended */ } n.disconnect() })
    nodes.current.clear()
    cursor.current = 0
    setPhase('idle')
  }

  useEffect(() => () => {
    stop()
    void context.current?.close()
  }, [])

  function queue(buffer: AudioBuffer, current: number, ended: number) {
    const ctx = context.current
    if (!ctx || current !== generation.current) return
    const start = Math.max(ctx.currentTime + 0.06, cursor.current)
    if (start - ctx.currentTime > 45) throw new Error('音频播放积压，请重新通话')
    const node = ctx.createBufferSource()
    node.buffer = buffer
    node.connect(ctx.destination)
    if (!nodes.current.size && !cursor.current) setLatency(Math.round(performance.now() - ended + (start-ctx.currentTime)*1000))
    nodes.current.add(node)
    node.onended = () => { nodes.current.delete(node); node.disconnect() }
    node.start(start)
    cursor.current = start + buffer.duration
    setPhase('speaking')
  }

  async function process(file: File, current: number, ended: number) {
    if (current !== generation.current) return
    const controller = request.current = new AbortController()
    setPhase('thinking')
    try {
      const { text } = await api.stt(file, controller.signal)
      if (current !== generation.current) return
      setUser(text)
      let full = ''
      await streamVoice({ message: text, persona_id: profile.id, conversation_id: conversationId }, controller.signal, async event => {
        if (current !== generation.current) return
        if (event.type === 'text_chunk') setReply(old => old + event.content)
        else if (event.type === 'audio_pcm') {
          const ctx = context.current
          if (!ctx) return
          const raw = atob(event.pcm)
          if (!raw.length || raw.length % 2 || event.sample_rate < 8000 || event.sample_rate > 48000) throw new Error('收到无效音频')
          const buffer = ctx.createBuffer(1, raw.length / 2, event.sample_rate)
          const channel = buffer.getChannelData(0)
          for (let i=0; i<channel.length; i++) {
            const sample = raw.charCodeAt(i*2) | raw.charCodeAt(i*2+1) << 8
            channel[i] = (sample >= 32768 ? sample - 65536 : sample) / 32768
          }
          queue(buffer, current, ended)
        } else if (event.type === 'audio_chunk') {
          const src = await audioSrc(event.audio_url)
          try {
            const bytes = await (await fetch(src, { signal: controller.signal })).arrayBuffer()
            if (context.current) queue(await context.current.decodeAudioData(bytes), current, ended)
          } finally { URL.revokeObjectURL(src) }
        } else if (event.type === 'audio_error') setNotice(event.error)
        else if (event.type === 'complete') { full = event.full_response; setReply(full) }
      })
      if (current !== generation.current) return
      if (full) onExchangeComplete(text, full)
      while (nodes.current.size && current === generation.current) await new Promise(resolve => setTimeout(resolve, 40))
      if (current === generation.current) { cursor.current = 0; setPhase('idle') }
    } catch (e) {
      if (current === generation.current) { stop(); setNotice(failure(e)) }
    }
  }

  async function start() {
    stop()
    const current = generation.current
    setNotice(''); setUser(''); setReply(''); setLatency(undefined)
    try {
      const ctx = context.current ?? (context.current = new AudioContext({ latencyHint: 'interactive' }))
      await ctx.resume()
      if (!navigator.mediaDevices || !window.MediaRecorder) throw new Error('请在 HTTPS 或 localhost 的支持录音的浏览器中使用')
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true } })
      if (current !== generation.current) { stream.getTracks().forEach(t => t.stop()); return }
      media.current = stream
      const rec = recorder.current = new MediaRecorder(stream)
      const chunks: Blob[] = []
      rec.ondataavailable = e => { if (e.data.size) chunks.push(e.data) }
      rec.onerror = () => { if (current === generation.current) { stop(); setNotice('录音失败') } }
      rec.onstop = () => {
        window.clearTimeout(recordTimeout.current)
        stream.getTracks().forEach(t => t.stop())
        if (current !== generation.current) return
        const blob = new Blob(chunks, { type: rec.mimeType })
        if (!blob.size) { setPhase('idle'); return }
        void process(new File([blob], 'voice.webm', { type: blob.type }), current, performance.now())
      }
      rec.start()
      setPhase('recording')
      recordTimeout.current = window.setTimeout(() => { if (rec.state === 'recording') rec.stop() }, 60000)
    } catch (e) { if (current === generation.current) { stop(); setNotice(failure(e)) } }
  }

  return <section className="call">
    <div className="call-info"><strong>低延迟语音 · 分轮对话</strong>
      <p>点击开始说话，结束后自动识别并边生成边播放。可随时停止；不是全双工 S2S。</p></div>
    {notice && <p className="notice" role="alert">{notice}</p>}
    {user && <p><small>你：</small>{user}</p>}
    {reply && <p><small>{profile.name} · AI：</small>{reply}</p>}
    {latency !== undefined && <p>录音结束至预计首音频播放 {latency} ms</p>}
    <div className="call-controls">
      {phase === 'idle' ? <button className="primary" onClick={start}><Mic/>开始说话</button>
        : phase === 'recording' ? <button className="primary" onClick={() => recorder.current?.stop()}><Square/>结束说话</button>
        : <><span role="status">{phase === 'thinking' ? '正在识别与回应…' : '正在播放…'}</span><button onClick={stop}><PhoneOff/>停止</button></>}
    </div>
  </section>
}
