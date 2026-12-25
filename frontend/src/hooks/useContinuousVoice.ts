import { useEffect, useRef, useState } from 'react'
import { getToken, serverUrl } from '../lib/api'
import captureUrl from '../lib/capture.js?worker&url'
import type { VoicePhase } from '../types'

interface Options {
  conversationId: string
  personaId: string
  onExchangeComplete: (userText: string, assistantText: string) => void
}

interface CallState {
  phase: VoicePhase
  user: string
  reply: string
  error: string
  muted: boolean
  latency?: number
  connectedAt?: number
}

const initial: CallState = { phase: 'idle', user: '', reply: '', error: '', muted: false }

function endpoint({ personaId, conversationId }: Options) {
  const url = new URL((serverUrl()) + '/ws/s2s', location.href)
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:'
  url.searchParams.set('persona_id', personaId)
  url.searchParams.set('conversation_id', conversationId)
  return url.href
}

class VoiceCall {
  private socket?: WebSocket
  private stream?: MediaStream
  private capture?: AudioWorkletNode
  private context?: AudioContext
  private microphone?: AnalyserNode
  private playback?: AnalyserNode

  meter(speaking: boolean) {
    return speaking ? this.playback : this.muted ? undefined : this.microphone
  }

  private timer?: number
  private sources = new Set<AudioBufferSourceNode>()
  private cursor = 0
  private turn = 0
  private completed = false
  private interrupted = false
  private muted = false
  private stopped = false
  private speechEnd = 0

  constructor(private options: Options, private update: (patch: Partial<CallState>) => void) {}

  async open() {
    try {
      if (!navigator.mediaDevices || !window.AudioWorkletNode) {
        return this.stop('请用支持 AudioWorklet 的浏览器，在 localhost 或 HTTPS 下通话。')
      }
      const context = this.context = new AudioContext({ sampleRate: 48000, latencyHint: 'interactive' })
      await context.resume()
      if (this.stopped) return
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      })
      if (this.stopped) return stream.getTracks().forEach(track => track.stop())
      this.stream = stream
      stream.getAudioTracks()[0].onended = () => this.stop('麦克风已断开。')
      await context.audioWorklet.addModule(captureUrl)
      if (this.stopped) return
      const capture = this.capture = new AudioWorkletNode(context, 'mic-capture', {
        channelCount: 1, channelCountMode: 'explicit', outputChannelCount: [1],
      })
      capture.onprocessorerror = () => this.stop('麦克风音频处理失败。')
      const socket = this.socket = new WebSocket(endpoint(this.options), getToken() ? ['xiaoban', 'companion-token.' + btoa(getToken()).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')] : [])
      socket.binaryType = 'arraybuffer'
      this.timer = window.setTimeout(() => this.stop('连接超时，请检查网络和模型配置。'), 25000)
      socket.onclose = () => this.stop('连接已断开，请重新拨打。')
      socket.onerror = () => this.stop('无法连接通话服务，请检查后端和允许的网页来源。')
      socket.onmessage = event => {
        if (this.stopped) return
        try {
          if (event.data instanceof ArrayBuffer) return this.play(event.data)
          const msg = JSON.parse(event.data)
          switch (msg.type) {
            case 'ready': {
              window.clearTimeout(this.timer)
              capture.port.onmessage = ({ data }) => {
                if (this.muted || socket.readyState !== WebSocket.OPEN) return
                if (socket.bufferedAmount > 32000) return this.stop('网络拥堵，请重新拨打。')
                socket.send(data)
              }
              // Tap the microphone without routing its signal to the speakers.
              this.microphone = context.createAnalyser()
              this.playback = context.createAnalyser()
              this.playback.connect(context.destination)
              const mic = context.createMediaStreamSource(stream)
              mic.connect(this.microphone)
              mic.connect(capture).connect(context.destination)
              this.update({ phase: 'listening', connectedAt: performance.now() })
              break
            }
            case 'speech':
              // The model finished, but the queued tail is about to be cut off.
              // Release the previous turn before switching to the new number.
              if (this.completed && this.sources.size && !this.interrupted) this.send('interrupt')
              this.flush()
              this.turn = msg.turn
              this.interrupted = this.completed = false
              this.speechEnd = 0
              this.update({ phase: 'recording', user: '', reply: '', latency: undefined })
              break
            case 'caption':
              this.update({ user: msg.text })
              if (msg.final && !this.sources.size && !this.interrupted && !this.completed) {
                this.speechEnd = performance.now()
                this.update({ phase: 'thinking' })
              }
              break
            case 'reply':
              if (!this.interrupted) this.update({ reply: msg.text })
              break
            case 'audio_end':
              this.completed = true
              this.acknowledge()
              break
            case 'exchange':
              this.options.onExchangeComplete(msg.user, msg.reply)
              break
            case 'interrupted':
              this.interrupt(false)
              break
            case 'closed':
              this.stop()
              break
            case 'error':
              this.stop(msg.message)
          }
        } catch { this.stop('无法处理通话数据，请重新拨打。') }
      }
    } catch { this.stop('无法启动音频，请检查麦克风权限和浏览器支持。') }
  }

  private send(type: string) {
    if (this.socket?.readyState === WebSocket.OPEN) {
      this.socket.send(JSON.stringify({ type, turn: this.turn }))
    }
  }

  private play(bytes: ArrayBuffer) {
    const ctx = this.context
    if (!ctx || this.interrupted) return
    if (this.cursor - ctx.currentTime > 30) return this.stop('音频播放积压，请重新拨打。')
    const samples = new DataView(bytes)
    const buffer = ctx.createBuffer(1, bytes.byteLength / 2, 24000)
    const floats = buffer.getChannelData(0)
    for (let i = 0; i < floats.length; i++) floats[i] = samples.getInt16(2 * i, true) / 32768
    const node = ctx.createBufferSource()
    node.buffer = buffer
    node.connect(this.playback ?? ctx.destination)
    this.sources.add(node)
    node.onended = () => {
      node.disconnect()
      this.sources.delete(node)
      this.acknowledge()
    }
    const start = Math.max(ctx.currentTime + 0.025, this.cursor)
    node.start(start)
    this.cursor = start + buffer.duration
    if (this.speechEnd) {
      this.update({ latency: Math.round(performance.now() - this.speechEnd) })
      this.speechEnd = 0
    }
    if (this.sources.size === 1) this.update({ phase: 'speaking' })
  }

  private acknowledge() {
    if (this.completed && !this.sources.size && !this.interrupted && !this.stopped) {
      this.send('played')
      this.update({ phase: 'listening' })
    }
  }

  private flush() {
    this.sources.forEach(node => {
      node.onended = null
      node.stop()
      node.disconnect()
    })
    this.sources.clear()
    this.cursor = 0
  }

  interrupt(notify = true) {
    this.interrupted = true
    this.flush()
    if (notify) this.send('interrupt')
    this.update({ phase: 'listening', reply: '' })
  }

  toggleMute() {
    this.muted = !this.muted
    this.stream?.getAudioTracks().forEach(track => { track.enabled = !this.muted })
    this.send(this.muted ? 'mute' : 'unmute')
    this.update({ muted: this.muted })
  }

  stop(error = '') {
    if (this.stopped) return
    this.stopped = true
    window.clearTimeout(this.timer)
    this.flush()
    this.capture?.port.close()
    this.capture?.disconnect()
    this.microphone?.disconnect()
    this.playback?.disconnect()
    this.stream?.getTracks().forEach(track => track.stop())
    if (this.context) void this.context.close()
    this.send('stop')
    this.socket?.close()
    this.update({ ...initial, latency: undefined, connectedAt: undefined, error })
  }
}

export default function useContinuousVoice(options: Options) {
  const [state, setState] = useState(initial)
  const current = useRef<VoiceCall>()
  useEffect(() => {
    const stop = () => current.current?.stop()
    window.addEventListener('pagehide', stop)
    return () => {
      window.removeEventListener('pagehide', stop)
      stop()
    }
  }, [options.personaId, options.conversationId])

  function start() {
    current.current?.stop()
    const call = current.current = new VoiceCall(options, patch => {
      setState(old => ({ ...old, ...patch }))
    })
    setState({ ...initial, phase: 'connecting' })
    void call.open()
  }

  return {
    ...state, start,
    meter: current.current?.meter(state.phase === 'speaking'),
    stop: () => current.current?.stop(),
    interrupt: () => current.current?.interrupt(),
    toggleMute: () => current.current?.toggleMute(),
  }
}
