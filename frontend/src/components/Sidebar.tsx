import React, { useCallback, useEffect, useState } from 'react'
import { 
  MessageSquare, 
  Trash2, 
  History, 
  Settings, 
  User, 
  Clock,
  ChevronRight,
  Sparkles,
  Brain,
  Palette,
  ImageIcon
} from 'lucide-react'
import { api } from '../lib/api'
import { MemoryItem } from '../types'
import MemorySettings from './MemorySettings'
import ReplyStyle from './ReplyStyle'
import ImageChat from './ImageChat'

interface SidebarProps {
  conversationId: string
  onClearConversation: () => void
}

const Sidebar: React.FC<SidebarProps> = ({ conversationId, onClearConversation }) => {
  const [memories, setMemories] = useState<MemoryItem[]>([])
  const [isLoading, setIsLoading] = useState(false)
  const [activeTab, setActiveTab] = useState<'memories' | 'settings'>('memories')
  const [currentView, setCurrentView] = useState<'main' | 'memory-settings' | 'reply-style' | 'image-chat'>('main')

  const loadMemories = useCallback(async () => {
    setIsLoading(true)
    try {
      const data = await api.getMemories(conversationId)
      setMemories(data.memories || [])
    } catch (error) {
      console.error('加载记忆失败:', error)
    } finally {
      setIsLoading(false)
    }
  }, [conversationId])

  useEffect(() => {
    if (conversationId) {
      void loadMemories()
    }
  }, [conversationId, loadMemories])

  const formatTime = (timestamp: string) => {
    const date = new Date(timestamp)
    const now = new Date()
    const diffMs = now.getTime() - date.getTime()
    const diffMins = Math.floor(diffMs / 60000)
    const diffHours = Math.floor(diffMs / 3600000)
    const diffDays = Math.floor(diffMs / 86400000)

    if (diffMins < 1) return '刚刚'
    if (diffMins < 60) return `${diffMins}分钟前`
    if (diffHours < 24) return `${diffHours}小时前`
    if (diffDays < 7) return `${diffDays}天前`
    return date.toLocaleDateString('zh-CN')
  }

  // 处理记忆设置页面返回
  const handleMemorySettingsBack = () => {
    setCurrentView('main')
  }

  const handleMemorySettingsSave = (settings: any) => {
    console.log('保存记忆设置:', settings)
    // 这里可以调用API保存设置
    setCurrentView('main')
  }

  // 处理回复风格页面返回
  const handleReplyStyleBack = () => {
    setCurrentView('main')
  }

  const handleReplyStyleSave = (settings: any) => {
    console.log('保存回复风格设置:', settings)
    // 这里可以调用API保存设置
    setCurrentView('main')
  }

  // 如果在子页面，渲染对应组件
  if (currentView === 'memory-settings') {
    return (
      <div className="w-80 h-full">
        <MemorySettings
          onBack={handleMemorySettingsBack}
          onSave={handleMemorySettingsSave}
        />
      </div>
    )
  }

  if (currentView === 'reply-style') {
    return (
      <div className="w-80 h-full">
        <ReplyStyle
          onBack={handleReplyStyleBack}
          onSave={handleReplyStyleSave}
        />
      </div>
    )
  }

  if (currentView === 'image-chat') {
    return (
      <div className="w-80 h-full">
        <ImageChat
          conversationId={conversationId}
          onBack={() => setCurrentView('main')}
        />
      </div>
    )
  }

  return (
    <aside className="w-80 border-r bg-white/80 backdrop-blur-sm flex flex-col">
      {/* 顶部信息 */}
      <div className="p-6 border-b">
        <div className="flex items-center space-x-3 mb-4">
          <div className="w-12 h-12 bg-gradient-to-br from-blue-100 to-purple-100 rounded-2xl flex items-center justify-center">
            <User className="w-6 h-6 text-blue-600" />
          </div>
          <div>
            <h2 className="font-semibold text-gray-800">AI陪伴助手</h2>
            <p className="text-sm text-gray-500">你的智能伙伴</p>
          </div>
        </div>
        
        <div className="space-y-3">
          <div className="flex items-center justify-between text-sm">
            <span className="text-gray-600">对话ID</span>
            <code className="px-2 py-1 bg-gray-100 rounded text-xs font-mono">
              {conversationId.substring(0, 8)}...
            </code>
          </div>
          
          <div className="flex items-center justify-between text-sm">
            <span className="text-gray-600">记忆数量</span>
            <span className="font-medium">{memories.length} 条</span>
          </div>
        </div>
      </div>

      {/* 标签切换 */}
      <div className="flex border-b">
        <button
          onClick={() => setActiveTab('memories')}
          className={`flex-1 py-3 flex items-center justify-center space-x-2 transition-colors ${
            activeTab === 'memories'
              ? 'text-blue-600 border-b-2 border-blue-600'
              : 'text-gray-500 hover:text-gray-700'
          }`}
        >
          <History className="w-4 h-4" />
          <span>对话记忆</span>
        </button>
        <button
          onClick={() => setActiveTab('settings')}
          className={`flex-1 py-3 flex items-center justify-center space-x-2 transition-colors ${
            activeTab === 'settings'
              ? 'text-blue-600 border-b-2 border-blue-600'
              : 'text-gray-500 hover:text-gray-700'
          }`}
        >
          <Settings className="w-4 h-4" />
          <span>设置</span>
        </button>
      </div>

      {/* 内容区域 */}
      <div className="flex-1 overflow-y-auto p-4">
        {activeTab === 'memories' ? (
          <div>
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-medium text-gray-700 flex items-center space-x-2">
                <Sparkles className="w-4 h-4" />
                <span>记忆回顾</span>
              </h3>
              <button
                onClick={loadMemories}
                disabled={isLoading}
                className="text-sm text-blue-600 hover:text-blue-700 disabled:opacity-50"
              >
                {isLoading ? '加载中...' : '刷新'}
              </button>
            </div>

            {isLoading ? (
              <div className="space-y-3">
                {[1, 2, 3].map((i) => (
                  <div key={i} className="animate-pulse">
                    <div className="h-16 bg-gray-100 rounded-lg"></div>
                  </div>
                ))}
              </div>
            ) : memories.length > 0 ? (
              <div className="space-y-3">
                {memories.slice(0, 10).map((memory) => (
                  <div
                    key={memory.id}
                    className="p-3 bg-gray-50 rounded-lg hover:bg-gray-100 transition-colors"
                  >
                    <div className="flex items-start space-x-2">
                      <div className={`w-2 h-2 mt-2 rounded-full ${
                        memory.metadata?.role === 'user' ? 'bg-blue-500' : 'bg-green-500'
                      }`}></div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center justify-between mb-1">
                          <span className="text-xs font-medium text-gray-600">
                            {memory.metadata?.role === 'user' ? '你' : '小伴'}
                          </span>
                          <span className="text-xs text-gray-400">
                            <Clock className="w-3 h-3 inline mr-1" />
                            {formatTime(memory.metadata?.timestamp || memory.timestamp)}
                          </span>
                        </div>
                        <p className="text-sm text-gray-700 line-clamp-2">
                          {memory.text}
                        </p>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-center py-8">
                <MessageSquare className="w-12 h-12 text-gray-300 mx-auto mb-3" />
                <p className="text-gray-500 text-sm">暂无对话记忆</p>
                <p className="text-gray-400 text-xs mt-1">开始对话后，AI会记住你们聊过的话题</p>
              </div>
            )}
          </div>
        ) : (
          <div className="space-y-6">
            <div>
              <h3 className="font-medium text-gray-700 mb-3">语音设置</h3>
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-sm text-gray-600">语音回复</span>
                  <div className="w-12 h-6 bg-blue-500 rounded-full relative">
                    <div className="absolute right-1 top-1 w-4 h-4 bg-white rounded-full"></div>
                  </div>
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-sm text-gray-600">音频播放</span>
                  <div className="w-12 h-6 bg-blue-500 rounded-full relative">
                    <div className="absolute right-1 top-1 w-4 h-4 bg-white rounded-full"></div>
                  </div>
                </div>
              </div>
            </div>

            <div>
              <h3 className="font-medium text-gray-700 mb-3">AI设置</h3>
              <div className="space-y-3">
                <button
                  onClick={() => setCurrentView('memory-settings')}
                  className="w-full flex items-center justify-between p-3 hover:bg-gray-50 rounded-lg transition-colors"
                >
                  <div className="flex items-center space-x-3">
                    <Brain className="w-4 h-4 text-blue-600" />
                    <span className="text-sm text-gray-600">记忆能力</span>
                  </div>
                  <ChevronRight className="w-4 h-4 text-gray-400" />
                </button>
                <button
                  onClick={() => setCurrentView('reply-style')}
                  className="w-full flex items-center justify-between p-3 hover:bg-gray-50 rounded-lg transition-colors"
                >
                  <div className="flex items-center space-x-3">
                    <Palette className="w-4 h-4 text-purple-600" />
                    <span className="text-sm text-gray-600">回复风格</span>
                  </div>
                  <ChevronRight className="w-4 h-4 text-gray-400" />
                </button>
                <button
                  onClick={() => setCurrentView('image-chat')}
                  className="w-full flex items-center justify-between p-3 hover:bg-gray-50 rounded-lg transition-colors"
                >
                  <div className="flex items-center space-x-3">
                    <ImageIcon className="w-4 h-4 text-indigo-600" />
                    <span className="text-sm text-gray-600">看图聊天</span>
                  </div>
                  <ChevronRight className="w-4 h-4 text-gray-400" />
                </button>
              </div>
            </div>

            <div className="pt-4 border-t">
              <button
                onClick={onClearConversation}
                className="w-full flex items-center justify-center space-x-2 py-2 px-4 text-red-600 hover:bg-red-50 rounded-lg transition-colors"
              >
                <Trash2 className="w-4 h-4" />
                <span>清空对话</span>
              </button>
              <p className="text-xs text-gray-400 mt-2 text-center">
                这将清除当前对话的所有记忆
              </p>
            </div>
          </div>
        )}
      </div>

      {/* 底部信息 */}
      <div className="p-4 border-t bg-gray-50/50">
        <div className="text-center">
          <p className="text-xs text-gray-500">
            AI Companion v1.0
          </p>
          <p className="text-xs text-gray-400 mt-1">
            持续学习 · 情感陪伴
          </p>
        </div>
      </div>
    </aside>
  )
}

export default Sidebar
