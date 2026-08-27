import { useState, useEffect, useRef } from 'react'
import ChatInterface from './components/ChatInterface'
import Sidebar from './components/Sidebar'
import Header from './components/Header'
import ContinuousVoiceChat from './components/ContinuousVoiceChat'
import LiveKitVoiceChat from './components/LiveKitVoiceChat'
import { Message } from './types'
import { api } from './lib/api'
import { Volume2, VolumeX, Square } from 'lucide-react'

// LiveKit配置
const LIVEKIT_URL = import.meta.env.VITE_LIVEKIT_URL || 'ws://localhost:7880'
const LIVEKIT_TOKEN = import.meta.env.VITE_LIVEKIT_TOKEN || ''

type VoiceMode = 'text' | 'continuous' | 'livekit'

function App() {
  const [messages, setMessages] = useState<Message[]>([
    {
      id: '1',
      role: 'assistant',
      content: '你好！我是你的AI陪伴助手"小伴"。你可以选择传统文字聊天，也可以使用实时语音对话功能。有什么想聊的吗？',
      timestamp: new Date(),
    }
  ])
  const [isLoading, setIsLoading] = useState(false)
  const [conversationId, setConversationId] = useState<string>('')
  const [isRecording, setIsRecording] = useState(false)
  const [isPlayingAudio, setIsPlayingAudio] = useState(false)
  const [audioEnabled, setAudioEnabled] = useState(true)
  const [voiceEnabled, setVoiceEnabled] = useState(true)
  const [voiceMode, setVoiceMode] = useState<VoiceMode>('text')
  
  const audioRef = useRef<HTMLAudioElement>(null)
  const mediaRecorderRef = useRef<MediaRecorder | null>(null)
  const audioChunksRef = useRef<Blob[]>([])

  // 初始化对话ID
  useEffect(() => {
    if (!conversationId) {
      const newId = `conv_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
      setConversationId(newId)
    }
  }, [conversationId])

  // 检查后端健康状态
  useEffect(() => {
    const checkHealth = async () => {
      try {
        await api.health()
        console.log('后端服务正常')
      } catch (error) {
        console.warn('后端服务未启动，请先启动后端服务')
      }
    }
    
    checkHealth()
  }, [])

  const handleSendMessage = async (content: string) => {
    if (!content.trim() || isLoading) return

    // 添加用户消息
    const userMessage: Message = {
      id: Date.now().toString(),
      role: 'user',
      content,
      timestamp: new Date(),
    }
    setMessages(prev => [...prev, userMessage])
    setIsLoading(true)

    try {
      // 发送到后端
      const response = await api.sendMessage({
        message: content,
        conversation_id: conversationId,
        voice_input: voiceEnabled,
        stream: false,
      })

      // 添加AI回复
      const aiMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: response.message,
        timestamp: new Date(),
        audioUrl: response.audio_url,
      }
      setMessages(prev => [...prev, aiMessage])

      // 播放音频
      if (audioEnabled && response.audio_url) {
        await playAudio(response.audio_url)
      }
    } catch (error) {
      console.error('发送消息失败:', error)
      // 添加错误消息
      const errorMessage: Message = {
        id: (Date.now() + 2).toString(),
        role: 'assistant',
        content: '抱歉，我暂时无法处理你的请求。请检查网络连接或稍后再试。',
        timestamp: new Date(),
      }
      setMessages(prev => [...prev, errorMessage])
    } finally {
      setIsLoading(false)
    }
  }

  const playAudio = async (audioUrl: string) => {
    if (!audioRef.current) return
    
    try {
      setIsPlayingAudio(true)
      audioRef.current.src = audioUrl
      await audioRef.current.play()
      
      audioRef.current.onended = () => {
        setIsPlayingAudio(false)
      }
    } catch (error) {
      console.error('播放音频失败:', error)
      setIsPlayingAudio(false)
    }
  }

  const stopAudio = () => {
    if (audioRef.current) {
      audioRef.current.pause()
      audioRef.current.currentTime = 0
      setIsPlayingAudio(false)
    }
  }

  const startRecording = async () => {
    try {
      // 指定音频参数，符合百度语音API要求
      // 注意：浏览器对sampleSize的支持不一致，我们主要依赖后端转换
      const audioConstraints = {
        audio: {
          channelCount: 1, // 单声道
          sampleRate: { ideal: 16000 }, // 优先16kHz
          // 不指定sampleSize，让浏览器选择最佳值，后端会转换
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true
        }
      }
      
      console.log('请求麦克风权限，参数:', audioConstraints)
      const stream = await navigator.mediaDevices.getUserMedia(audioConstraints)
      console.log('麦克风访问成功')
      
      // 获取音频轨道设置
      const audioTrack = stream.getAudioTracks()[0]
      const settings = audioTrack.getSettings()
      console.log('音频设置:', settings)
      
      // 设置录音格式 - 优先使用WAV格式
      const options = { mimeType: 'audio/wav' }
      
      // 如果浏览器不支持WAV，尝试其他格式
      if (!MediaRecorder.isTypeSupported('audio/wav')) {
        console.log('浏览器不支持audio/wav，尝试其他格式')
        const supportedTypes = [
          'audio/webm;codecs=opus',
          'audio/webm',
          'audio/ogg;codecs=opus',
          'audio/mp4'
        ]
        
        for (const mimeType of supportedTypes) {
          if (MediaRecorder.isTypeSupported(mimeType)) {
            options.mimeType = mimeType
            console.log('使用支持的格式:', mimeType)
            break
          }
        }
      }
      
      console.log('最终录音格式:', options.mimeType)
      
      // 设置比特率，确保音频质量
      const audioBitsPerSecond = 16000 // 16kbps
      mediaRecorderRef.current = new MediaRecorder(stream, {
        ...options,
        audioBitsPerSecond
      })
      audioChunksRef.current = []

      mediaRecorderRef.current.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data)
          console.log('录音数据块大小:', event.data.size, 'bytes')
        }
      }

      mediaRecorderRef.current.onstop = async () => {
        console.log('录音停止，总数据块:', audioChunksRef.current.length)
        if (audioChunksRef.current.length === 0) {
          console.error('没有录音数据')
          stream.getTracks().forEach(track => track.stop())
          return
        }
        
        const audioBlob = new Blob(audioChunksRef.current, { type: options.mimeType })
        console.log('音频Blob大小:', audioBlob.size, 'bytes')
        
        // 停止所有轨道
        stream.getTracks().forEach(track => track.stop())
        
        // 如果音频太小，提示用户
        if (audioBlob.size < 1000) {
          console.warn('音频太小，可能录音时间太短')
          alert('录音时间太短，请至少说2-3秒')
          return
        }
        
        // 发送语音识别请求
        await handleVoiceInput(audioBlob)
      }

      mediaRecorderRef.current.start()
      setIsRecording(true)
      console.log('开始录音，格式:', options.mimeType)
      
      // 设置自动停止，避免录音时间太短
      setTimeout(() => {
        if (mediaRecorderRef.current?.state === 'recording') {
          console.log('自动停止录音（5秒后）')
          mediaRecorderRef.current.stop()
          setIsRecording(false)
        }
      }, 5000)
      
    } catch (error) {
      console.error('无法访问麦克风:', error)
      alert('无法访问麦克风，请检查权限设置')
    }
  }

  const stopRecording = () => {
    if (mediaRecorderRef.current?.state === 'recording') {
      mediaRecorderRef.current.stop()
      setIsRecording(false)
    }
  }

  const handleVoiceInput = async (audioBlob: Blob) => {
    setIsLoading(true)
    
    try {
      // 语音转文本
      const sttResult = await api.speechToText(audioBlob)
      
      if (sttResult.text) {
        // 发送识别到的文本
        await handleSendMessage(sttResult.text)
      } else {
        // 添加错误消息
        const errorMessage: Message = {
          id: Date.now().toString(),
          role: 'assistant',
          content: '抱歉，我没有听清楚你说的话。可以再说一遍吗？',
          timestamp: new Date(),
        }
        setMessages(prev => [...prev, errorMessage])
      }
    } catch (error) {
      console.error('语音识别失败:', error)
      const errorMessage: Message = {
        id: Date.now().toString(),
        role: 'assistant',
        content: '语音识别服务暂时不可用，请尝试输入文字。',
        timestamp: new Date(),
      }
      setMessages(prev => [...prev, errorMessage])
    } finally {
      setIsLoading(false)
    }
  }

  const toggleVoiceInput = () => {
    if (isRecording) {
      stopRecording()
    } else {
      startRecording()
    }
  }

  const clearConversation = () => {
    setMessages([
      {
        id: '1',
        role: 'assistant',
        content: '你好！我是你的AI陪伴助手"小伴"。我们可以开始新的对话了。',
        timestamp: new Date(),
      }
    ])
    const newId = `conv_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`
    setConversationId(newId)
    
    // 清除后端记忆
    if (conversationId) {
      api.clearMemories(conversationId).catch(console.error)
    }
  }

  // 连续语音对话：一轮结束后同步到聊天记录
  const handleVoiceExchangeComplete = (userText: string, assistantText: string) => {
    const now = Date.now()
    setMessages((prev) => [
      ...prev,
      {
        id: now.toString(),
        role: 'user',
        content: userText,
        timestamp: new Date(),
      },
      {
        id: (now + 1).toString(),
        role: 'assistant',
        content: assistantText,
        timestamp: new Date(),
      },
    ])
  }

  return (
    <div className="flex flex-col h-screen bg-gradient-to-br from-gray-50 to-blue-50">
      <Header />
      
      <div className="flex flex-1 overflow-hidden">
        <Sidebar 
          conversationId={conversationId}
          onClearConversation={clearConversation}
        />
        
        <main className="flex-1 flex flex-col">
          <div className="flex-1 overflow-hidden">
            <ChatInterface 
              messages={messages}
              isLoading={isLoading}
              onSendMessage={handleSendMessage}
              onVoiceInput={toggleVoiceInput}
              isRecording={isRecording}
            />
          </div>
          
          {/* 语音控制面板 */}
          <div className="border-t bg-gradient-to-r from-blue-50/50 to-purple-50/50 backdrop-blur-sm">
            <div className="max-w-4xl mx-auto px-4 py-3">
              {/* 模式切换 */}
              <div className="mb-4">
                <div className="flex items-center space-x-2 mb-3">
                  <div className="text-sm font-medium text-gray-700">对话模式：</div>
                  <div className="flex bg-gray-100 rounded-lg p-1">
                    {([
                      ['text', '传统模式'],
                      ['continuous', '连续语音'],
                      ['livekit', 'LiveKit(实验)'],
                    ] as [VoiceMode, string][]).map(([mode, label]) => (
                      <button
                        key={mode}
                        onClick={() => setVoiceMode(mode)}
                        className={`px-3 py-1 rounded-md text-sm font-medium transition-all ${
                          voiceMode === mode
                            ? 'bg-white text-gray-900 shadow-sm'
                            : 'text-gray-600 hover:text-gray-900'
                        }`}
                      >
                        {label}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {/* 语音内容区域 */}
              {voiceMode === 'continuous' ? (
                <ContinuousVoiceChat
                  conversationId={conversationId}
                  onExchangeComplete={handleVoiceExchangeComplete}
                />
              ) : voiceMode === 'livekit' ? (
                <LiveKitVoiceChat
                  livekitUrl={LIVEKIT_URL}
                  token={LIVEKIT_TOKEN}
                  onConnected={() => console.log('LiveKit已连接')}
                  onDisconnected={() => console.log('LiveKit已断开')}
                  onError={(error) => console.error('LiveKit错误:', error)}
                />
              ) : (
                <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
                  {/* 音频控制按钮组 */}
                  <div className="flex flex-col sm:flex-row items-start sm:items-center gap-3">
                    <div className="text-sm font-medium text-gray-700 whitespace-nowrap">
                      🎵 音频设置：
                    </div>
                    
                    <div className="flex flex-wrap gap-3">
                      {/* 语音回复控制 */}
                      <div className="flex flex-col items-start">
                        <div className="text-xs text-gray-500 mb-1">AI语音回复</div>
                        <button
                          onClick={() => setVoiceEnabled(!voiceEnabled)}
                          className={`flex items-center space-x-2 px-3 py-2 rounded-lg transition-all ${
                            voiceEnabled 
                              ? 'bg-gradient-to-r from-green-100 to-emerald-100 text-green-700 border border-green-200 hover:from-green-200 hover:to-emerald-200' 
                              : 'bg-gradient-to-r from-gray-100 to-slate-100 text-gray-600 border border-gray-200 hover:from-gray-200 hover:to-slate-200'
                          }`}
                          title={voiceEnabled ? '关闭语音回复' : '开启语音回复'}
                        >
                          {voiceEnabled ? (
                            <>
                              <Volume2 className="w-4 h-4" />
                              <span className="text-sm font-medium">开启</span>
                            </>
                          ) : (
                            <>
                              <VolumeX className="w-4 h-4" />
                              <span className="text-sm font-medium">关闭</span>
                            </>
                          )}
                        </button>
                        <div className="text-xs text-gray-400 mt-1">
                          {voiceEnabled ? 'AI回复将生成语音' : '仅文字回复'}
                        </div>
                      </div>
                      
                      {/* 音频播放控制 */}
                      <div className="flex flex-col items-start">
                        <div className="text-xs text-gray-500 mb-1">自动播放</div>
                        <button
                          onClick={() => setAudioEnabled(!audioEnabled)}
                          className={`flex items-center space-x-2 px-3 py-2 rounded-lg transition-all ${
                            audioEnabled 
                              ? 'bg-gradient-to-r from-green-100 to-emerald-100 text-green-700 border border-green-200 hover:from-green-200 hover:to-emerald-200' 
                              : 'bg-gradient-to-r from-gray-100 to-slate-100 text-gray-600 border border-gray-200 hover:from-gray-200 hover:to-slate-200'
                          }`}
                          title={audioEnabled ? '关闭自动播放' : '开启自动播放'}
                        >
                          {audioEnabled ? (
                            <>
                              <Volume2 className="w-4 h-4" />
                              <span className="text-sm font-medium">自动</span>
                            </>
                          ) : (
                            <>
                              <VolumeX className="w-4 h-4" />
                              <span className="text-sm font-medium">手动</span>
                            </>
                          )}
                        </button>
                        <div className="text-xs text-gray-400 mt-1">
                          {audioEnabled ? '收到回复自动播放' : '需手动点击播放'}
                        </div>
                      </div>

                      {/* 停止播放按钮 */}
                      {isPlayingAudio && (
                        <div className="flex flex-col items-start">
                          <div className="text-xs text-gray-500 mb-1">停止播放</div>
                          <button
                            onClick={stopAudio}
                            className="flex items-center space-x-2 px-3 py-2 rounded-lg transition-all bg-gradient-to-r from-red-100 to-pink-100 text-red-700 border border-red-200 hover:from-red-200 hover:to-pink-200"
                            title="停止播放"
                          >
                            <Square className="w-4 h-4" />
                            <span className="text-sm font-medium">停止</span>
                          </button>
                          <div className="text-xs text-gray-400 mt-1">
                            立即停止播放
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                  
                  {/* 状态指示器 */}
                  <div className="flex flex-col items-end">
                    {isRecording && (
                      <div className="flex items-center space-x-2 px-3 py-2 bg-red-50 border border-red-100 rounded-lg">
                        <div className="w-2 h-2 bg-red-500 rounded-full animate-pulse"></div>
                        <span className="text-sm text-red-600 font-medium">🎤 正在录音...</span>
                      </div>
                    )}
                    {isPlayingAudio && (
                      <div className="flex items-center space-x-2 px-3 py-2 bg-green-50 border border-green-100 rounded-lg">
                        <div className="w-2 h-2 bg-green-500 rounded-full animate-pulse"></div>
                        <span className="text-sm text-green-600 font-medium">🔊 正在播放...</span>
                      </div>
                    )}
                    {!isRecording && !isPlayingAudio && (
                      <div className="text-xs text-gray-400 px-3 py-2">
                        就绪
                      </div>
                    )}
                  </div>
                </div>
              )}

              {/* 功能说明 */}
              <div className="mt-3 pt-3 border-t border-gray-100">
                <div className="text-xs text-gray-500 flex flex-wrap gap-4">
                  {voiceMode !== 'text' ? (
                    <>
                      <div className="flex items-center gap-1">
                        <div className="w-3 h-3 rounded-full bg-green-100 border border-green-200 flex items-center justify-center">
                          <Volume2 className="w-2 h-2 text-green-600" />
                        </div>
                        <span>实时语音：像打电话一样与AI对话</span>
                      </div>
                      <div className="flex items-center gap-1">
                        <div className="w-3 h-3 rounded-full bg-blue-100 border border-blue-200 flex items-center justify-center">
                          <Volume2 className="w-2 h-2 text-blue-600" />
                        </div>
                        <span>边生成边播放，支持插话打断</span>
                      </div>
                    </>
                  ) : (
                    <>
                      <div className="flex items-center gap-1">
                        <div className="w-3 h-3 rounded-full bg-green-100 border border-green-200 flex items-center justify-center">
                          <Volume2 className="w-2 h-2 text-green-600" />
                        </div>
                        <span>语音回复：控制AI是否生成语音</span>
                      </div>
                      <div className="flex items-center gap-1">
                        <div className="w-3 h-3 rounded-full bg-blue-100 border border-blue-200 flex items-center justify-center">
                          <Volume2 className="w-2 h-2 text-blue-600" />
                        </div>
                        <span>自动播放：控制是否自动播放语音</span>
                      </div>
                      {isPlayingAudio && (
                        <div className="flex items-center gap-1">
                          <div className="w-3 h-3 rounded-full bg-red-100 border border-red-200 flex items-center justify-center">
                            <Square className="w-2 h-2 text-red-600" />
                          </div>
                          <span>停止播放：立即停止当前语音</span>
                        </div>
                      )}
                    </>
                  )}
                </div>
              </div>
            </div>
          </div>
        </main>
      </div>

      {/* 隐藏的音频元素 */}
      <audio ref={audioRef} className="hidden" />
    </div>
  )
}

export default App
