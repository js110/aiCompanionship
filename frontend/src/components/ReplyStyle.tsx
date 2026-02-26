import React, { useState } from 'react'
import { ArrowLeft, Palette, Save, RefreshCw, Smile, Heart, Zap, Coffee } from 'lucide-react'

interface ReplyStyleProps {
  onBack: () => void
  onSave: (settings: ReplyStyleSettings) => void
}

interface ReplyStyleSettings {
  style: 'professional' | 'friendly' | 'energetic' | 'calm' | 'custom'
  tone: number
  creativity: number
  formality: number
  humor: number
  empathy: number
  customPrompt: string
}

const ReplyStyle: React.FC<ReplyStyleProps> = ({ onBack, onSave }) => {
  const [settings, setSettings] = useState<ReplyStyleSettings>({
    style: 'friendly',
    tone: 50,
    creativity: 50,
    formality: 30,
    humor: 40,
    empathy: 70,
    customPrompt: ''
  })

  const [isSaving, setIsSaving] = useState(false)

  const handleSave = async () => {
    setIsSaving(true)
    try {
      // 这里可以调用API保存设置
      await new Promise(resolve => setTimeout(resolve, 1000))
      onSave(settings)
      alert('设置已保存')
    } catch (error) {
      console.error('保存设置失败:', error)
      alert('保存失败，请重试')
    } finally {
      setIsSaving(false)
    }
  }

  const handleReset = () => {
    setSettings({
      style: 'friendly',
      tone: 50,
      creativity: 50,
      formality: 30,
      humor: 40,
      empathy: 70,
      customPrompt: ''
    })
  }

  const styleOptions = [
    {
      value: 'professional',
      label: '专业严谨',
      icon: '💼',
      description: '专业、准确、逻辑性强',
      defaults: { tone: 60, creativity: 30, formality: 80, humor: 20, empathy: 40 }
    },
    {
      value: 'friendly',
      label: '亲切友好',
      icon: '😊',
      description: '温暖、亲和、善解人意',
      defaults: { tone: 50, creativity: 50, formality: 30, humor: 40, empathy: 70 }
    },
    {
      value: 'energetic',
      label: '活泼热情',
      icon: '🎉',
      description: '充满活力、积极向上',
      defaults: { tone: 70, creativity: 70, formality: 20, humor: 60, empathy: 60 }
    },
    {
      value: 'calm',
      label: '沉稳温和',
      icon: '🌸',
      description: '平静、理性、深思熟虑',
      defaults: { tone: 40, creativity: 40, formality: 50, humor: 30, empathy: 80 }
    }
  ]

  const handleStyleChange = (style: string) => {
    const option = styleOptions.find(opt => opt.value === style)
    if (option) {
      setSettings({
        ...settings,
        style: style as any,
        ...option.defaults
      })
    }
  }

  return (
    <div className="h-full flex flex-col bg-white">
      {/* 顶部导航 */}
      <div className="flex items-center p-4 border-b">
        <button
          onClick={onBack}
          className="p-2 hover:bg-gray-100 rounded-lg transition-colors"
        >
          <ArrowLeft className="w-5 h-5" />
        </button>
        <div className="flex items-center space-x-2 ml-4">
          <Palette className="w-5 h-5 text-purple-600" />
          <h2 className="font-semibold text-gray-800">回复风格设置</h2>
        </div>
      </div>

      {/* 设置内容 */}
      <div className="flex-1 overflow-y-auto p-4 space-y-6">
        <div className="bg-purple-50 border border-purple-200 rounded-lg p-4">
          <h3 className="font-medium text-purple-900 mb-2">关于回复风格</h3>
          <p className="text-sm text-purple-700">
            调整AI助手的回复风格，让对话更符合您的喜好。包括语气、创意度、正式程度等多个维度。
          </p>
        </div>

        {/* 风格选择 */}
        <div>
          <h3 className="text-sm font-medium text-gray-700 mb-3">预设风格</h3>
          <div className="grid grid-cols-2 gap-3">
            {styleOptions.map((option) => (
              <button
                key={option.value}
                onClick={() => handleStyleChange(option.value)}
                className={`p-3 border rounded-lg transition-all text-left ${
                  settings.style === option.value
                    ? 'border-purple-500 bg-purple-50'
                    : 'border-gray-200 hover:bg-gray-50'
                }`}
              >
                <div className="flex items-center space-x-2 mb-1">
                  <span className="text-lg">{option.icon}</span>
                  <span className="font-medium text-sm">{option.label}</span>
                </div>
                <div className="text-xs text-gray-500">{option.description}</div>
              </button>
            ))}
          </div>
        </div>

        {/* 个性化调节 */}
        <div>
          <h3 className="text-sm font-medium text-gray-700 mb-3">个性化调节</h3>
          <div className="space-y-4">
            {/* 语气强度 */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-sm font-medium text-gray-700">语气强度</label>
                <span className="text-sm text-gray-500">{settings.tone}%</span>
              </div>
              <div className="flex items-center space-x-2">
                <span className="text-xs text-gray-400">温和</span>
                <input
                  type="range"
                  min="0"
                  max="100"
                  value={settings.tone}
                  onChange={(e) => setSettings({ ...settings, tone: parseInt(e.target.value) })}
                  className="flex-1"
                />
                <span className="text-xs text-gray-400">强烈</span>
              </div>
            </div>

            {/* 创意程度 */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-sm font-medium text-gray-700">创意程度</label>
                <span className="text-sm text-gray-500">{settings.creativity}%</span>
              </div>
              <div className="flex items-center space-x-2">
                <span className="text-xs text-gray-400">保守</span>
                <input
                  type="range"
                  min="0"
                  max="100"
                  value={settings.creativity}
                  onChange={(e) => setSettings({ ...settings, creativity: parseInt(e.target.value) })}
                  className="flex-1"
                />
                <span className="text-xs text-gray-400">创新</span>
              </div>
            </div>

            {/* 正式程度 */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-sm font-medium text-gray-700">正式程度</label>
                <span className="text-sm text-gray-500">{settings.formality}%</span>
              </div>
              <div className="flex items-center space-x-2">
                <span className="text-xs text-gray-400">随意</span>
                <input
                  type="range"
                  min="0"
                  max="100"
                  value={settings.formality}
                  onChange={(e) => setSettings({ ...settings, formality: parseInt(e.target.value) })}
                  className="flex-1"
                />
                <span className="text-xs text-gray-400">正式</span>
              </div>
            </div>

            {/* 幽默程度 */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-sm font-medium text-gray-700">幽默程度</label>
                <span className="text-sm text-gray-500">{settings.humor}%</span>
              </div>
              <div className="flex items-center space-x-2">
                <span className="text-xs text-gray-400">严肃</span>
                <input
                  type="range"
                  min="0"
                  max="100"
                  value={settings.humor}
                  onChange={(e) => setSettings({ ...settings, humor: parseInt(e.target.value) })}
                  className="flex-1"
                />
                <span className="text-xs text-gray-400">幽默</span>
              </div>
            </div>

            {/* 共情能力 */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <label className="text-sm font-medium text-gray-700">共情能力</label>
                <span className="text-sm text-gray-500">{settings.empathy}%</span>
              </div>
              <div className="flex items-center space-x-2">
                <span className="text-xs text-gray-400">理性</span>
                <input
                  type="range"
                  min="0"
                  max="100"
                  value={settings.empathy}
                  onChange={(e) => setSettings({ ...settings, empathy: parseInt(e.target.value) })}
                  className="flex-1"
                />
                <span className="text-xs text-gray-400">感性</span>
              </div>
            </div>
          </div>
        </div>

        {/* 自定义指令 */}
        <div>
          <h3 className="text-sm font-medium text-gray-700 mb-3">自定义指令</h3>
          <textarea
            value={settings.customPrompt}
            onChange={(e) => setSettings({ ...settings, customPrompt: e.target.value })}
            placeholder="可以输入特定的回复要求，比如：请用诗词的形式回复、多用emoji表情等..."
            className="w-full p-3 border border-gray-200 rounded-lg resize-none focus:outline-none focus:ring-2 focus:ring-purple-500"
            rows={4}
          />
          <p className="text-xs text-gray-500 mt-1">
            自定义指令会与其他风格设置结合使用
          </p>
        </div>

        {/* 快速预设 */}
        <div>
          <h3 className="text-sm font-medium text-gray-700 mb-3">角色预设</h3>
          <div className="grid grid-cols-2 gap-3">
            <button
              onClick={() => setSettings({
                style: 'friendly',
                tone: 60,
                creativity: 60,
                formality: 20,
                humor: 50,
                empathy: 80,
                customPrompt: '像一个知心朋友一样，温暖、体贴、善解人意'
              })}
              className="p-3 border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors text-left"
            >
              <div className="flex items-center space-x-2 mb-1">
                <Heart className="w-4 h-4 text-red-500" />
                <span className="font-medium text-sm">知心朋友</span>
              </div>
              <div className="text-xs text-gray-500">温暖体贴的倾听者</div>
            </button>
            <button
              onClick={() => setSettings({
                style: 'energetic',
                tone: 80,
                creativity: 80,
                formality: 10,
                humor: 70,
                empathy: 60,
                customPrompt: '充满正能量，积极向上，多用鼓励的话语'
              })}
              className="p-3 border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors text-left"
            >
              <div className="flex items-center space-x-2 mb-1">
                <Zap className="w-4 h-4 text-yellow-500" />
                <span className="font-medium text-sm">活力伙伴</span>
              </div>
              <div className="text-xs text-gray-500">积极向上的鼓励者</div>
            </button>
            <button
              onClick={() => setSettings({
                style: 'professional',
                tone: 50,
                creativity: 40,
                formality: 70,
                humor: 30,
                empathy: 50,
                customPrompt: '专业严谨，逻辑清晰，提供准确有用的信息'
              })}
              className="p-3 border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors text-left"
            >
              <div className="flex items-center space-x-2 mb-1">
                <Coffee className="w-4 h-4 text-brown-500" />
                <span className="font-medium text-sm">专业顾问</span>
              </div>
              <div className="text-xs text-gray-500">知识渊博的专家</div>
            </button>
            <button
              onClick={handleReset}
              className="p-3 border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors text-left"
            >
              <div className="flex items-center space-x-2 mb-1">
                <RefreshCw className="w-4 h-4 text-gray-500" />
                <span className="font-medium text-sm text-gray-600">默认设置</span>
              </div>
              <div className="text-xs text-gray-500">恢复初始配置</div>
            </button>
          </div>
        </div>
      </div>

      {/* 底部操作 */}
      <div className="p-4 border-t bg-gray-50">
        <div className="flex space-x-3">
          <button
            onClick={handleSave}
            disabled={isSaving}
            className="flex-1 flex items-center justify-center space-x-2 py-2 px-4 bg-purple-600 text-white rounded-lg hover:bg-purple-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {isSaving ? (
              <RefreshCw className="w-4 h-4 animate-spin" />
            ) : (
              <Save className="w-4 h-4" />
            )}
            <span>{isSaving ? '保存中...' : '保存设置'}</span>
          </button>
        </div>
      </div>
    </div>
  )
}

export default ReplyStyle