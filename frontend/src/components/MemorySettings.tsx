import React, { useState } from 'react'
import { ArrowLeft, Brain, Save, RefreshCw } from 'lucide-react'

interface MemorySettingsProps {
  onBack: () => void
  onSave: (settings: MemorySettings) => void
}

interface MemorySettings {
  maxMemories: number
  memoryDays: number
  autoSave: boolean
  smartRecall: boolean
  contextWindow: number
}

const MemorySettings: React.FC<MemorySettingsProps> = ({ onBack, onSave }) => {
  const [settings, setSettings] = useState<MemorySettings>({
    maxMemories: 100,
    memoryDays: 30,
    autoSave: true,
    smartRecall: true,
    contextWindow: 10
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
      maxMemories: 100,
      memoryDays: 30,
      autoSave: true,
      smartRecall: true,
      contextWindow: 10
    })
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
          <Brain className="w-5 h-5 text-blue-600" />
          <h2 className="font-semibold text-gray-800">记忆能力设置</h2>
        </div>
      </div>

      {/* 设置内容 */}
      <div className="flex-1 overflow-y-auto p-4 space-y-6">
        <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
          <h3 className="font-medium text-blue-900 mb-2">关于记忆能力</h3>
          <p className="text-sm text-blue-700">
            AI助手会记住你们的对话内容，并在后续对话中引用这些信息，让交流更加自然和个性化。
          </p>
        </div>

        {/* 最大记忆数量 */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            最大记忆数量
          </label>
          <div className="flex items-center space-x-3">
            <input
              type="range"
              min="50"
              max="500"
              step="50"
              value={settings.maxMemories}
              onChange={(e) => setSettings({ ...settings, maxMemories: parseInt(e.target.value) })}
              className="flex-1"
            />
            <span className="text-sm font-medium text-gray-600 w-12">
              {settings.maxMemories}
            </span>
          </div>
          <p className="text-xs text-gray-500 mt-1">
            AI助手最多保存的记忆条目数量
          </p>
        </div>

        {/* 记忆保存天数 */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            记忆保存天数
          </label>
          <div className="flex items-center space-x-3">
            <input
              type="range"
              min="7"
              max="90"
              step="7"
              value={settings.memoryDays}
              onChange={(e) => setSettings({ ...settings, memoryDays: parseInt(e.target.value) })}
              className="flex-1"
            />
            <span className="text-sm font-medium text-gray-600 w-12">
              {settings.memoryDays}
            </span>
          </div>
          <p className="text-xs text-gray-500 mt-1">
            记忆保存的天数，超过天数将被自动清理
          </p>
        </div>

        {/* 上下文窗口大小 */}
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            上下文窗口大小
          </label>
          <div className="flex items-center space-x-3">
            <input
              type="range"
              min="5"
              max="20"
              step="1"
              value={settings.contextWindow}
              onChange={(e) => setSettings({ ...settings, contextWindow: parseInt(e.target.value) })}
              className="flex-1"
            />
            <span className="text-sm font-medium text-gray-600 w-12">
              {settings.contextWindow}
            </span>
          </div>
          <p className="text-xs text-gray-500 mt-1">
            每次对话时参考的历史记忆条目数量
          </p>
        </div>

        {/* 开关选项 */}
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <div className="text-sm font-medium text-gray-700">自动保存记忆</div>
              <div className="text-xs text-gray-500">对话结束后自动保存到记忆库</div>
            </div>
            <button
              onClick={() => setSettings({ ...settings, autoSave: !settings.autoSave })}
              className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
                settings.autoSave ? 'bg-blue-600' : 'bg-gray-200'
              }`}
            >
              <span
                className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                  settings.autoSave ? 'translate-x-6' : 'translate-x-1'
                }`}
              />
            </button>
          </div>

          <div className="flex items-center justify-between">
            <div>
              <div className="text-sm font-medium text-gray-700">智能召回</div>
              <div className="text-xs text-gray-500">根据对话内容智能相关记忆</div>
            </div>
            <button
              onClick={() => setSettings({ ...settings, smartRecall: !settings.smartRecall })}
              className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
                settings.smartRecall ? 'bg-blue-600' : 'bg-gray-200'
              }`}
            >
              <span
                className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
                  settings.smartRecall ? 'translate-x-6' : 'translate-x-1'
                }`}
              />
            </button>
          </div>
        </div>

        {/* 预设方案 */}
        <div>
          <h3 className="text-sm font-medium text-gray-700 mb-3">快速预设</h3>
          <div className="grid grid-cols-2 gap-3">
            <button
              onClick={() => setSettings({
                maxMemories: 50,
                memoryDays: 7,
                autoSave: true,
                smartRecall: false,
                contextWindow: 5
              })}
              className="p-3 border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors text-left"
            >
              <div className="font-medium text-sm">轻量模式</div>
              <div className="text-xs text-gray-500">最少记忆占用</div>
            </button>
            <button
              onClick={() => setSettings({
                maxMemories: 200,
                memoryDays: 60,
                autoSave: true,
                smartRecall: true,
                contextWindow: 15
              })}
              className="p-3 border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors text-left"
            >
              <div className="font-medium text-sm">标准模式</div>
              <div className="text-xs text-gray-500">平衡性能与记忆</div>
            </button>
            <button
              onClick={() => setSettings({
                maxMemories: 500,
                memoryDays: 90,
                autoSave: true,
                smartRecall: true,
                contextWindow: 20
              })}
              className="p-3 border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors text-left"
            >
              <div className="font-medium text-sm">增强模式</div>
              <div className="text-xs text-gray-500">最强记忆能力</div>
            </button>
            <button
              onClick={handleReset}
              className="p-3 border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors text-left"
            >
              <div className="font-medium text-sm text-gray-600">默认设置</div>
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
            className="flex-1 flex items-center justify-center space-x-2 py-2 px-4 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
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

export default MemorySettings