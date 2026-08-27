import React, { useState, useEffect } from 'react'
import {
  ArrowLeft,
  Palette,
  Save,
  RefreshCw,
  Heart,
  Zap,
  Coffee,
  Flower2,
  Bot,
  Check,
  Loader2,
  Gauge,
  Wand2,
} from 'lucide-react'
import { api } from '../lib/api'
import type { PersonaSkill, PersonaEvaluation } from '../types'

interface ReplyStyleProps {
  onBack: () => void
  onSave?: (persona: PersonaSkill) => void
}

const PERSONA_ICONS: Record<string, React.ReactNode> = {
  persona_default: <Bot className="w-4 h-4 text-purple-500" />,
  persona_friend: <Heart className="w-4 h-4 text-red-500" />,
  persona_energetic: <Zap className="w-4 h-4 text-yellow-500" />,
  persona_advisor: <Coffee className="w-4 h-4 text-amber-600" />,
  persona_calm: <Flower2 className="w-4 h-4 text-green-500" />,
}

const ReplyStyle: React.FC<ReplyStyleProps> = ({ onBack, onSave }) => {
  const [personas, setPersonas] = useState<PersonaSkill[]>([])
  const [activePersona, setActivePersona] = useState<PersonaSkill | null>(null)
  const [isSaving, setIsSaving] = useState(false)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // 人格调优状态
  const [evaluation, setEvaluation] = useState<PersonaEvaluation | null>(null)
  const [isEvaluating, setIsEvaluating] = useState(false)
  const [optimizeFeedback, setOptimizeFeedback] = useState('')
  const [isOptimizing, setIsOptimizing] = useState(false)

  // 加载人格列表和当前激活人格
  useEffect(() => {
    let cancelled = false

    const load = async () => {
      try {
        setIsLoading(true)
        setError(null)
        const [{ personas: list }, { persona: active }] = await Promise.all([
          api.listPersonas(),
          api.getActivePersona(),
        ])
        if (!cancelled) {
          setPersonas(list)
          setActivePersona(active)
        }
      } catch (e) {
        console.error('加载人格设置失败:', e)
        if (!cancelled) {
          setError('无法连接后端服务，请确认后端已启动')
        }
      } finally {
        if (!cancelled) setIsLoading(false)
      }
    }

    load()
    return () => {
      cancelled = true
    }
  }, [])

  // 切换并激活人格（立即生效）
  const handleActivatePersona = async (personaId: string) => {
    if (activePersona?.id === personaId) return
    try {
      const { persona } = await api.activatePersona(personaId)
      setActivePersona(persona)
      setPersonas((prev) =>
        prev.map((p) => ({ ...p, is_active: p.id === personaId })),
      )
    } catch (e) {
      console.error('激活人格失败:', e)
      alert('激活人格失败，请重试')
    }
  }

  // 更新滑块（本地状态，保存时提交）
  const updateStyleParam = (key: keyof PersonaSkill['style_parameters'], value: number) => {
    setActivePersona((prev) =>
      prev
        ? { ...prev, style_parameters: { ...prev.style_parameters, [key]: value } }
        : prev,
    )
  }

  // 更新自定义指令（本地状态）
  const updateCustomInstructions = (value: string) => {
    setActivePersona((prev) => (prev ? { ...prev, custom_instructions: value } : prev))
  }

  // 保存当前人格的风格设置到后端
  const handleSave = async () => {
    if (!activePersona) return
    setIsSaving(true)
    try {
      const updated = await api.updatePersona(activePersona.id, {
        style_parameters: activePersona.style_parameters,
        custom_instructions: activePersona.custom_instructions,
      })
      setActivePersona(updated)
      onSave?.(updated)
    } catch (error) {
      console.error('保存设置失败:', error)
      alert('保存失败，请重试')
    } finally {
      setIsSaving(false)
    }
  }

  // 重置为后端已存的值（放弃本地未保存的修改）
  const handleReset = async () => {
    try {
      const { persona } = await api.getActivePersona()
      setActivePersona(persona)
      setPersonas((prev) =>
        prev.map((p) => ({ ...p, is_active: p.id === persona.id })),
      )
    } catch (e) {
      console.error('重置失败:', e)
    }
  }

  // 评估当前人格质量
  const handleEvaluate = async () => {
    if (!activePersona || isEvaluating) return
    setIsEvaluating(true)
    setEvaluation(null)
    try {
      const result = await api.evaluatePersona(activePersona.id)
      setEvaluation(result)
    } catch (e: any) {
      console.error('评估失败:', e)
      alert(e?.response?.data?.detail ?? '评估失败，请确认后端LLM可用')
    } finally {
      setIsEvaluating(false)
    }
  }

  // 基于反馈优化人格
  const handleOptimize = async () => {
    if (!activePersona || isOptimizing) return
    if (
      optimizeFeedback.trim() &&
      !window.confirm('将根据反馈自动调整风格参数并升版本，继续？')
    ) {
      return
    }
    setIsOptimizing(true)
    try {
      const updated = await api.optimizePersona(
        activePersona.id,
        optimizeFeedback.trim() || undefined,
      )
      setActivePersona(updated)
      setOptimizeFeedback('')
      alert(`已应用优化（v${updated.version}）`)
    } catch (e: any) {
      console.error('优化失败:', e)
      alert(e?.response?.data?.detail ?? '优化失败，请确认后端LLM可用')
    } finally {
      setIsOptimizing(false)
    }
  }

  const scoreBar = (label: string, value: number) => (
    <div className="flex items-center space-x-2 text-xs">
      <span className="w-10 text-gray-500">{label}</span>
      <div className="flex-1 h-2 bg-gray-100 rounded-full overflow-hidden">
        <div
          className="h-full bg-gradient-to-r from-purple-400 to-indigo-500 rounded-full"
          style={{ width: `${value}%` }}
        />
      </div>
      <span className="w-8 text-right font-medium text-gray-700">{value}</span>
    </div>
  )

  const sliderConfig = [
    { key: 'tone', label: '语气强度', left: '温和', right: '强烈' },
    { key: 'creativity', label: '创意程度', left: '保守', right: '创新' },
    { key: 'formality', label: '正式程度', left: '随意', right: '正式' },
    { key: 'humor', label: '幽默程度', left: '严肃', right: '幽默' },
    { key: 'empathy', label: '共情能力', left: '理性', right: '感性' },
  ] as const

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
        {isLoading ? (
          <div className="flex items-center justify-center py-12 text-gray-400">
            <Loader2 className="w-6 h-6 animate-spin mr-2" />
            <span>加载中...</span>
          </div>
        ) : error ? (
          <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-sm text-red-600">
            {error}
          </div>
        ) : (
          <>
            <div className="bg-purple-50 border border-purple-200 rounded-lg p-4">
              <h3 className="font-medium text-purple-900 mb-2">关于人格技能</h3>
              <p className="text-sm text-purple-700">
                选择AI的人格设定，并可精细调节风格维度。切换人格立即生效，点击底部保存可持久化滑块与自定义指令。
              </p>
            </div>

            {/* 人格选择 */}
            <div>
              <h3 className="text-sm font-medium text-gray-700 mb-3">人格预设</h3>
              <div className="grid grid-cols-2 gap-3">
                {personas.map((persona) => (
                  <button
                    key={persona.id}
                    onClick={() => handleActivatePersona(persona.id)}
                    className={`relative p-3 border rounded-lg transition-all text-left ${
                      activePersona?.id === persona.id
                        ? 'border-purple-500 bg-purple-50'
                        : 'border-gray-200 hover:bg-gray-50'
                    }`}
                  >
                    {persona.is_active && (
                      <span className="absolute top-2 right-2 flex items-center text-[10px] font-medium text-purple-600">
                        <Check className="w-3 h-3 mr-0.5" />
                        使用中
                      </span>
                    )}
                    <div className="flex items-center space-x-2 mb-1">
                      {PERSONA_ICONS[persona.id] ?? (
                        <Bot className="w-4 h-4 text-gray-400" />
                      )}
                      <span className="font-medium text-sm">{persona.name}</span>
                    </div>
                    <div className="text-xs text-gray-500">{persona.description}</div>
                  </button>
                ))}
              </div>
            </div>

            {/* 个性化调节 */}
            <div>
              <h3 className="text-sm font-medium text-gray-700 mb-3">
                个性化调节{activePersona ? `（${activePersona.name}）` : ''}
              </h3>
              <div className="space-y-4">
                {sliderConfig.map(({ key, label, left, right }) => (
                  <div key={key}>
                    <div className="flex items-center justify-between mb-2">
                      <label className="text-sm font-medium text-gray-700">{label}</label>
                      <span className="text-sm text-gray-500">
                        {activePersona?.style_parameters[key] ?? 50}%
                      </span>
                    </div>
                    <div className="flex items-center space-x-2">
                      <span className="text-xs text-gray-400">{left}</span>
                      <input
                        type="range"
                        min="0"
                        max="100"
                        value={activePersona?.style_parameters[key] ?? 50}
                        onChange={(e) => updateStyleParam(key, parseInt(e.target.value))}
                        className="flex-1"
                        disabled={!activePersona}
                      />
                      <span className="text-xs text-gray-400">{right}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* 人格调优 */}
            <div>
              <h3 className="text-sm font-medium text-gray-700 mb-3">人格调优</h3>
              <div className="space-y-3">
                <button
                  onClick={handleEvaluate}
                  disabled={isEvaluating || !activePersona}
                  className="w-full flex items-center justify-center space-x-2 py-2 border border-indigo-200 text-indigo-700 bg-indigo-50 hover:bg-indigo-100 rounded-lg transition-colors disabled:opacity-50"
                >
                  {isEvaluating ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Gauge className="w-4 h-4" />
                  )}
                  <span className="text-sm font-medium">
                    {isEvaluating ? '评估中（采样+评审）...' : '评估人格质量'}
                  </span>
                </button>

                {evaluation && (
                  <div className="p-3 bg-gray-50 rounded-lg space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-medium text-gray-600">综合评分</span>
                      <span className="text-lg font-bold text-indigo-600">
                        {evaluation.overall}
                      </span>
                    </div>
                    {scoreBar('一致性', evaluation.consistency)}
                    {scoreBar('自然度', evaluation.naturalness)}
                    {scoreBar('独特性', evaluation.distinctiveness)}
                    {evaluation.comments && (
                      <p className="text-xs text-gray-500 pt-1">{evaluation.comments}</p>
                    )}
                  </div>
                )}

                <input
                  value={optimizeFeedback}
                  onChange={(e) => setOptimizeFeedback(e.target.value)}
                  placeholder="可选：告诉AI怎么改，如'回复再简短些'"
                  className="w-full p-2.5 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-purple-500"
                />
                <button
                  onClick={handleOptimize}
                  disabled={isOptimizing || !activePersona}
                  className="w-full flex items-center justify-center space-x-2 py-2 border border-purple-200 text-purple-700 bg-purple-50 hover:bg-purple-100 rounded-lg transition-colors disabled:opacity-50"
                >
                  {isOptimizing ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Wand2 className="w-4 h-4" />
                  )}
                  <span className="text-sm font-medium">
                    {isOptimizing ? '优化中...' : '根据反馈自动调优'}
                  </span>
                </button>
              </div>
            </div>

            {/* 自定义指令 */}
            <div>
              <h3 className="text-sm font-medium text-gray-700 mb-3">自定义指令</h3>
              <textarea
                value={activePersona?.custom_instructions ?? ''}
                onChange={(e) => updateCustomInstructions(e.target.value)}
                placeholder="可以输入特定的回复要求，比如：请用诗词的形式回复、多用emoji表情等..."
                className="w-full p-3 border border-gray-200 rounded-lg resize-none focus:outline-none focus:ring-2 focus:ring-purple-500"
                rows={4}
                disabled={!activePersona}
              />
              <p className="text-xs text-gray-500 mt-1">
                自定义指令会与人格的系统提示词、风格参数结合使用
              </p>
            </div>

            {/* 快速操作 */}
            <div>
              <h3 className="text-sm font-medium text-gray-700 mb-3">快速操作</h3>
              <button
                onClick={handleReset}
                className="w-full p-3 border border-gray-200 rounded-lg hover:bg-gray-50 transition-colors text-left"
              >
                <div className="flex items-center space-x-2 mb-1">
                  <RefreshCw className="w-4 h-4 text-gray-500" />
                  <span className="font-medium text-sm text-gray-600">放弃修改</span>
                </div>
                <div className="text-xs text-gray-500">恢复为服务器上已保存的配置</div>
              </button>
            </div>
          </>
        )}
      </div>

      {/* 底部操作 */}
      <div className="p-4 border-t bg-gray-50">
        <button
          onClick={handleSave}
          disabled={isSaving || !activePersona}
          className="w-full flex items-center justify-center space-x-2 py-2 px-4 bg-purple-600 text-white rounded-lg hover:bg-purple-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
        >
          {isSaving ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <Save className="w-4 h-4" />
          )}
          <span>{isSaving ? '保存中...' : '保存设置'}</span>
        </button>
      </div>
    </div>
  )
}

export default ReplyStyle
