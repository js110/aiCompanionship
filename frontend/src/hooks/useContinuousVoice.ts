import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../lib/api'
import type { VoicePhase } from '../types'

interface UseContinuousVoiceOptions {
  conversationId: string
  onExchangeComplete?: (userText: string, assistantText: string) => void
  silenceThreshold?: number // RMS静音阈值（0-1）
  silenceDurationMs?: number // 静音多久判定说完
}

interface ContinuousVoiceState {
  phase: VoicePhase
  partialUserText: string
  assistantText: string
  error: string | null
  firstAudioLatencyMs: number | null
}

const RMS_POLL_MS = 80

export function useContinuousVoice({
  conversationId,
  onExchangeComplete,
  silenceThreshold = 0.015,
  silenceDurationMs = 900,
}: UseContinuousVoiceOptions) {
  const [state, setState] = useState<ContinuousVoiceState>({
    phase: 'idle',
    partialUserText: '',
    assistantText: '',
    error: null,
    firstAudioLatencyMs: null,
  })

  const setPhase = useCallback((phase: VoicePhase) => {
    setState((prev) => ({ ...prev, phase }))
  }, [])

  const streamRef = useRef<MediaStream | null>(null)
  const audioCtxRef = useRef<AudioContext | null>(null)
  const analyserRef = useRef<AnalyserNode | null>(null)
  const pollTimerRef = useRef<number | null>(null)

  const recorderRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const mimeTypeRef = useRef<string>('audio/webm')

  const speakingRef = useRef(false)
  const speechStartedRef = useRef(false)
  const lastVoiceTsRef = useRef(0)
  const loudCountRef = useRef(0) // 打断检测：连续高电平采样计数

  const abortRef = useRef<AbortController | null>(null)
  const audioQueueRef = useRef<HTMLAudioElement[]>([])
  const playingRef = useRef(false)
  const currentAiTextRef = useRef('')
  const processingRef = useRef(false)
  const stoppedRef = useRef(true)

  // ---------- 音频队列顺序播放 ----------

  const stopAllAudio = useCallback(() => {
    audioQueueRef.current.forEach((a) => {
      a.pause()
      a.src = ''
    })
    audioQueueRef.current = []
    playingRef.current = false
    speakingRef.current = false
  }, [])

  const playQueue = useCallback(async () => {
    if (playingRef.current) return
    playingRef.current = true
    setPhase('speaking')

    while (audioQueueRef.current.length > 0) {
      const audio = audioQueueRef.current.shift()!
      try {
        await new Promise<void>((resolve) => {
          audio.onended = () => resolve()
          audio.onerror = () => resolve()
          audio.play().catch(() => resolve())
        })
      } catch {
        break
      }
    }

    playingRef.current = false
    if (stoppedRef.current) return
    // 播完回到监听态，继续等用户开口
    setState((prev) => ({
      ...prev,
      assistantText: '',
      firstAudioLatencyMs: null,
    }))
    setPhase('listening')
  }, [setPhase])

  const enqueueAudio = useCallback(
    (url: string) => {
      const audio = new Audio(url)
      audioQueueRef.current.push(audio)
      void playQueue()
    },
    [playQueue],
  )

  // ---------- 处理一轮对话：blob -> STT -> SSE -> 播放 ----------

  const processUtterance = useCallback(
    async (blob: Blob) => {
      if (processingRef.current || stoppedRef.current) return
      processingRef.current = true
      setPhase('thinking')
      setState((prev) => ({ ...prev, partialUserText: '', assistantText: '' }))

      let userText = ''
      try {
        const sttResult = await api.speechToText(blob, abortRef.current?.signal)
        userText = (sttResult.text ?? '').trim()
        setState((prev) => ({ ...prev, partialUserText: userText }))

        if (!userText) {
          setState((prev) => ({ ...prev, error: '没有听清，请再说一遍' }))
          setPhase('listening')
          return
        }
      } catch (e: any) {
        if (e?.name === 'CanceledError' || e?.name === 'AbortError') return
        console.error('语音识别失败:', e)
        setState((prev) => ({ ...prev, error: '语音识别服务不可用' }))
        setPhase('listening')
        return
      }

      // 流式对话 + 分句音频
      currentAiTextRef.current = ''
      abortRef.current = new AbortController()
      let firstAudioTs: number | null = null

      try {
        for await (const event of api.streamConversation(
          {
            message: userText,
            conversation_id: conversationId,
            voice_input: true,
          },
          abortRef.current.signal,
        )) {
          switch (event.type) {
            case 'text_chunk':
              currentAiTextRef.current += event.content
              setState((prev) => ({ ...prev, assistantText: currentAiTextRef.current }))
              break
            case 'audio_chunk': {
              if (firstAudioTs === null && event.first_chunk_latency_ms) {
                firstAudioTs = event.first_chunk_latency_ms
                setState((prev) => ({ ...prev, firstAudioLatencyMs: event.first_chunk_latency_ms }))
              }
              enqueueAudio(event.audio_url)
              break
            }
            case 'audio_info':
              enqueueAudio(event.audio_url)
              break
            case 'error':
              setState((prev) => ({ ...prev, error: event.error }))
              break
            case 'complete':
              onExchangeComplete?.(userText, event.full_response)
              break
          }
        }
      } catch (e: any) {
        if (e?.name !== 'AbortError') {
          console.error('流式对话失败:', e)
          setState((prev) => ({ ...prev, error: '对话服务出错，请重试' }))
        }
      } finally {
        processingRef.current = false
        // 若没有音频事件且未被中断，回到监听
        if (!speakingRef.current && !playingRef.current) {
          setPhase('listening')
        }
      }
    },
    [conversationId, enqueueAudio, onExchangeComplete, setPhase],
  )

  // ---------- 录音 ----------

  const startNewRecorder = useCallback(() => {
    if (!streamRef.current) return
    chunksRef.current = []

    const options = { mimeType: 'audio/webm;codecs=opus' }
    if (!MediaRecorder.isTypeSupported(options.mimeType)) {
      const fallbacks = ['audio/webm', 'audio/ogg;codecs=opus', 'audio/mp4']
      for (const t of fallbacks) {
        if (MediaRecorder.isTypeSupported(t)) {
          ;(options as any).mimeType = t
          break
        }
      }
    }
    mimeTypeRef.current = options.mimeType

    const recorder = new MediaRecorder(streamRef.current, options)
    recorder.ondataavailable = (e) => {
      if (e.data.size > 0) chunksRef.current.push(e.data)
    }
    recorder.onstop = () => {
      const blob = new Blob(chunksRef.current, { type: mimeTypeRef.current })
      chunksRef.current = []
      if (stoppedRef.current) return
      if (blob.size < 800) {
        // 太短忽略，轮询会自动重启新一轮
        return
      }
      void processUtterance(blob)
    }

    recorder.start()
    recorderRef.current = recorder
    speechStartedRef.current = false
    lastVoiceTsRef.current = 0
    loudCountRef.current = 0
  }, [processUtterance])

  // ---------- VAD 轮询 ----------

  const pollRms = useCallback(() => {
    const analyser = analyserRef.current
    if (!analyser || stoppedRef.current) return

    const data = new Float32Array(analyser.fftSize)
    analyser.getFloatTimeDomainData(data)
    let sum = 0
    for (let i = 0; i < data.length; i++) sum += data[i] * data[i]
    const rms = Math.sqrt(sum / data.length)

    const now = Date.now()

    // AI说话时的打断检测（barge-in）：持续大音量
    if (speakingRef.current || playingRef.current) {
      if (rms > silenceThreshold * 3.5) {
        loudCountRef.current += 1
        if (loudCountRef.current >= 6) {
          // ~480ms 高电平 → 判定用户插话
          stopAllAudio()
          abortRef.current?.abort()
          loudCountRef.current = 0
          setPhase('listening')
          setState((prev) => ({ ...prev, assistantText: '', error: null }))
        }
      } else {
        loudCountRef.current = Math.max(0, loudCountRef.current - 1)
      }
      return
    }

    // 正常对话轮次检测
    if (!processingRef.current && !playingRef.current && audioQueueRef.current.length === 0) {
      // 空闲时自动开启新一轮录音（上一轮已被stop触发处理）
      if (recorderRef.current?.state === 'inactive') {
        startNewRecorder()
        return
      }
      if (recorderRef.current?.state === 'recording') {
        if (rms > silenceThreshold) {
          if (!speechStartedRef.current) {
            speechStartedRef.current = true
            setPhase('recording')
          }
          lastVoiceTsRef.current = now
        } else if (speechStartedRef.current && now - lastVoiceTsRef.current >= silenceDurationMs) {
          // 说完了 → 结束录音触发处理
          speechStartedRef.current = false
          recorderRef.current?.stop()
          setPhase('thinking')
        }
      }
    }
  }, [silenceThreshold, silenceDurationMs, stopAllAudio, startNewRecorder, setPhase])

  // ---------- 开始 / 停止 ----------

  const start = useCallback(async () => {
    try {
      setState((prev) => ({ ...prev, error: null }))

      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      })
      streamRef.current = stream
      stoppedRef.current = false

      const ctx = new AudioContext()
      audioCtxRef.current = ctx
      const source = ctx.createMediaStreamSource(stream)
      const analyser = ctx.createAnalyser()
      analyser.fftSize = 1024
      source.connect(analyser)
      analyserRef.current = analyser

      setPhase('listening')
      startNewRecorder()
      pollTimerRef.current = window.setInterval(pollRms, RMS_POLL_MS)
    } catch (e) {
      console.error('启动麦克风失败:', e)
      setState((prev) => ({ ...prev, error: '无法访问麦克风，请检查权限设置' }))
      setPhase('idle')
    }
  }, [pollRms, startNewRecorder, setPhase])

  const stop = useCallback(() => {
    stoppedRef.current = true
    abortRef.current?.abort()
    stopAllAudio()
    if (pollTimerRef.current) {
      window.clearInterval(pollTimerRef.current)
      pollTimerRef.current = null
    }
    if (recorderRef.current?.state === 'recording') {
      recorderRef.current.onstop = null
      recorderRef.current.stop()
    }
    recorderRef.current = null
    streamRef.current?.getTracks().forEach((t) => t.stop())
    streamRef.current = null
    void audioCtxRef.current?.close()
    audioCtxRef.current = null
    analyserRef.current = null
    processingRef.current = false
    setPhase('idle')
    setState((prev) => ({ ...prev, partialUserText: '', assistantText: '' }))
  }, [setPhase, stopAllAudio])

  // 卸载清理
  useEffect(() => {
    return () => {
      stop()
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const sendPresetMessage = useCallback(
    async (text: string) => {
      if (processingRef.current || playingRef.current || stoppedRef.current) return
      stopAllAudio()
      processingRef.current = true
      setPhase('thinking')
      setState((prev) => ({ ...prev, partialUserText: text, assistantText: '', error: null }))
      currentAiTextRef.current = ''
      abortRef.current = new AbortController()
      try {
        for await (const event of api.streamConversation(
          { message: text, conversation_id: conversationId, voice_input: true },
          abortRef.current.signal,
        )) {
          if (event.type === 'text_chunk') {
            currentAiTextRef.current += event.content
            setState((prev) => ({ ...prev, assistantText: currentAiTextRef.current }))
          } else if (event.type === 'audio_chunk') {
            enqueueAudio(event.audio_url)
          } else if (event.type === 'complete') {
            onExchangeComplete?.(text, event.full_response)
          } else if (event.type === 'error') {
            setState((prev) => ({ ...prev, error: event.error }))
          }
        }
      } catch (e: any) {
        if (e?.name !== 'AbortError') {
          console.error('文本对话失败:', e)
          setState((prev) => ({ ...prev, error: '对话服务出错，请重试' }))
        }
      } finally {
        processingRef.current = false
        setState((prev) => ({ ...prev, partialUserText: '' }))
        // 无音频时由pollRms自动回到listening；有音频时playQueue负责
        if (!playingRef.current && audioQueueRef.current.length === 0 && !speakingRef.current) {
          setPhase('listening')
        }
      }
    },
    [conversationId, enqueueAudio, onExchangeComplete, setPhase, stopAllAudio],
  )

  return {
    ...state,
    isRunning: state.phase !== 'idle',
    start,
    stop,
    sendPresetMessage,
  }
}

export default useContinuousVoice
