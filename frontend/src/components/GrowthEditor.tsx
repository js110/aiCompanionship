import { useEffect, useRef, useState } from 'react'
import { Sprout, Undo2 } from 'lucide-react'
import { api, failure } from '../lib/api'
import type { GrowthChange, PersonaSkill } from '../types'

interface Props {
  profile?: PersonaSkill
  session: string
  named: boolean
  onSave: (change: GrowthChange) => void
  onReading: (reading: boolean) => void
}

export default function GrowthEditor({ profile, session, named, onSave, onReading }: Props) {
  const [feedback, setFeedback] = useState('')
  const [examples, setExamples] = useState('')
  const [recent, setRecent] = useState(false)
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<Awaited<ReturnType<typeof api.previewGrowth>>>()
  const [editable, setEditable] = useState(false)
  const [error, setError] = useState('')
  const output = useRef<HTMLDivElement>(null)
  const versions = profile?.growth ?? []
  const latest = versions[versions.length - 1]
  const previous = versions[versions.length - 2]

  const hasResult = Boolean(result)
  useEffect(() => {
    if (hasResult || error) output.current?.scrollIntoView({ block: 'nearest' })
  }, [hasResult, error])

  function reset() { setResult(undefined); setEditable(false); setError('') }

  async function preview() {
    setBusy(true)
    onReading(true)
    reset()
    try {
      const suggestion = await api.previewGrowth({
        persona_id: profile?.id, conversation_id: recent ? session : undefined,
        examples: examples.trim(), feedback: feedback.trim(),
      })
      setResult(suggestion)
      setEditable(Boolean(suggestion.style))
    } catch (e) { setError(failure(e)) }
    finally { setBusy(false); onReading(false) }
  }

  function commit(action: GrowthChange['action']) {
    onSave({ action, expected_updated_at: profile?.updated_at ?? '', text: action === 'apply' ? result?.style.trim() : undefined })
  }

  return <div className="growth">
    <section className="well">
      <div className="row"><Sprout size={17}/><h3>当前说话习惯</h3>
        <small className="ml-auto">{latest ? new Date(latest.at).toLocaleDateString('zh-CN') : '基础设定'}</small>
      </div>
      <p className="style-sample">{latest?.text || '还没有学过新的说话习惯。可以从一次反馈开始。'}</p>
      {latest && <details>
        <summary>查看上个版本或重置</summary>
        <p className="hint">{previous?.text || '上个版本仅使用基础设定。'}</p>
        <div className="row">
          <button className="secondary" disabled={!named} onClick={() => {
            if (confirm('撤回最近一次学习并保存当前基础设定？')) commit('undo')
          }}><Undo2 size={15}/>撤回上次学习</button>
          <button className="danger ml-auto" disabled={!named} onClick={() => {
            if (confirm('清除该伴侣所有学习版本并保存基础设定？聊天和记忆册将保留。')) commit('clear')
          }}>清除学习记录</button>
        </div>
      </details>}
    </section>
    <label>希望我怎么陪你？
      <textarea rows={3} placeholder="比如我说工作很累时，先听我说完，不用马上给建议。" maxLength={2000}
        value={feedback} onChange={e => { reset(); setFeedback(e.target.value) }}/>
    </label>
    <label>说话示例（可选）
      <textarea rows={3} placeholder="粘贴经授权并去除隐私的说话片段，只放目标说话人的话。" maxLength={8000}
        value={examples} onChange={e => { reset(); setExamples(e.target.value) }}/>
    </label>
    <div>
      {profile && <label className="check"><input type="checkbox" checked={recent}
        onChange={e => { reset(); setRecent(e.target.checked) }}/>参考这次聊天的最近 12 条消息</label>}
      <p className="hint">LangMem 会将已学习的说话习惯、反馈、示例{recent ? '和所选聊天文字（含通话字幕）' : ''}发给已配置的对话模型。生成建议不修改设定。</p>
    </div>
    <button className="primary full" disabled={!feedback.trim() && !examples.trim() && !recent}
      onClick={() => void preview()}>{busy ? '正在整理说话习惯…' : '生成性格建议'}</button>
    <div ref={output}>
      {error && <p role="alert" className="notice">{error}</p>}
      {result && (editable ? <section className="well">
        <label>新的说话习惯（可编辑）
          <textarea rows={5} maxLength={600} value={result.style}
            onChange={e => setResult({ ...result, style: e.target.value })}/>
        </label>
        <p className="hint">参考了 {result.message_count} 条聊天消息。请检查建议中是否含有隐私或不准确的内容。应用后会一并保存基础设定。</p>
        {!named && <p className="hint">先去基础设定里填写称呼，建议会保留。</p>}
        <div className="row">
          <button className="quiet" onClick={reset}>放弃建议</button>
          <button className="primary ml-auto" disabled={!named || !result.style.trim()} onClick={() => commit('apply')}>
            {profile ? '应用并保存' : '应用并创建伴侣'}
          </button>
        </div>
      </section> : <p className="hint" role="status">暂时没有需要调整的习惯，原设定已保留。</p>)}
    </div>
  </div>
}
