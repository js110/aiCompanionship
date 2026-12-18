import { useState } from 'react'
import { PortraitPicker } from './Portrait'
import { portraitFor, savePortrait } from '../lib/portrait'
import { api, failure } from '../lib/api'
import { modes, type Dialect, type PersonaSkill, type PersonaStyleParameters, type PersonaUpdateRequest } from '../types'

interface Props {
  profile: PersonaSkill
  creating: boolean
  dialects: Dialect[]
  onSave: (p: PersonaSkill, warning?: string) => void
  onDelete: () => void
}

const params: Record<keyof PersonaStyleParameters, string> = {
  tone: '语气强度', creativity: '想象力', formality: '正式程度', humor: '幽默感', empathy: '共情程度',
}

export default function ReplyStyle({ profile, creating, dialects, onSave, onDelete }: Props) {
  const [portrait, setPortrait] = useState(() => creating ? '5' : portraitFor(profile.id))
  const [reading, setReading] = useState(false)
  const [name, setName] = useState(creating ? '' : profile.name)
  const [mode, setMode] = useState<PersonaSkill['mode']>(creating ? 'companion' : profile.mode)
  const [dialect, setDialect] = useState(creating ? 'mandarin' : profile.dialect)
  const [description, setDescription] = useState(creating ? '' : profile.description)
  const [samples, setSamples] = useState('')
  const [instructions, setInstructions] = useState(creating ? '' : profile.custom_instructions)
  const [style, setStyle] = useState<PersonaStyleParameters>(creating
    ? { tone: 40, creativity: 50, formality: 20, humor: 45, empathy: 75 } : profile.style_parameters)
  const [feedback, setFeedback] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)

  async function work(action: () => Promise<void>) {
    setBusy(true)
    setNotice('')
    try { await action() } catch (e) { setNotice(failure(e)) } finally { setBusy(false) }
  }

  async function save() {
    function commit(persona: PersonaSkill) {
      try { savePortrait(persona.id, portrait) }
      catch { return onSave(persona, '设定已保存，但浏览器空间不足，头像未保存。') }
      onSave(persona)
    }
    const patch: PersonaUpdateRequest = {
      name: name.trim(), description, mode, dialect, custom_instructions: instructions,
    }
    if (!creating) return commit(await api.updatePersona(profile.id, { ...patch, style_parameters: style }))
    if (samples.trim()) {
      if (samples.trim().length < 10) return setNotice('请至少提供 10 个字的说话示例。')
      const derived = await api.distillPersona(samples.trim(), name.trim())
      commit(await api.updatePersona(derived.id, patch))
    } else {
      commit(await api.createPersona({ ...patch, name: name.trim(), style_parameters: style }))
    }
  }

  return <fieldset className="settings" disabled={busy || reading}>
    <PortraitPicker value={portrait} onChange={setPortrait} onReading={setReading}/>
    <label>称呼<input value={name} onChange={e => setName(e.target.value)} placeholder="给伴侣起个名字" maxLength={100}/></label>
    <div><h3>陪伴方式</h3>
      <div className="switches">{(Object.keys(modes) as PersonaSkill['mode'][]).map(k =>
        <button key={k} aria-pressed={mode === k} onClick={() => setMode(k)}>{modes[k]}</button>)}</div>
      <p className="hint">{mode === 'memorial' ? '把真实往事放进记忆册，AI 陪你回忆，不代表亲人本人。' :
        mode === 'idol' ? '以喜欢的舞台气质为灵感，互动内容属于虚构。' : '一起聊日常，也可以说说最近的心事。'}</p>
    </div>
    <label>说话方言<select value={dialect} onChange={e => setDialect(e.target.value)}>
      {dialects.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
    </select></label>
    <label>性格与背景<textarea rows={3} value={description} onChange={e => setDescription(e.target.value)} maxLength={500}
      placeholder="比如性格慢热，喜欢老歌，擅长用生活里的小事安慰人"/></label>
    <label>相处习惯<textarea rows={2} value={instructions} onChange={e => setInstructions(e.target.value)} maxLength={5000}
      placeholder="我难过时，先陪我聊一会儿，再问我要不要建议。"/></label>
    {creating && <label>从说话示例学习风格（可选）
      <textarea rows={3} value={samples} onChange={e => setSamples(e.target.value)} maxLength={8000} placeholder="粘贴获得授权并去除隐私的对话片段"/>
      <span className="hint">提供示例后会自动提取风格。配置了对话模型时，示例会发给该模型，否则按句长和用词估算。</span>
    </label>}
    {!samples.trim() && <div>
      {(Object.keys(params) as (keyof PersonaStyleParameters)[]).map(k => <label key={k} className="slider">
        {params[k]}<input type="range" min={0} max={100} value={style[k]}
          onChange={e => setStyle({ ...style, [k]: Number(e.target.value) })}/><span>{style[k]}</span>
      </label>)}
    </div>}
    <button className="primary full" disabled={!name.trim()} onClick={() => void work(save)}>
      {busy ? '处理中…' : creating ? '创建并开始聊天' : '保存设定'}
    </button>
    {!creating && <details>
      <summary>用模型评估或调整已保存的性格</summary>
      <p className="hint">基于上次保存的设定，调整后会直接应用。未保存的编辑不会参与。</p>
      <textarea rows={2} placeholder="比如少用感叹号，偶尔开个小玩笑" value={feedback} onChange={e => setFeedback(e.target.value)} maxLength={2000}/>
      <div className="row">
        <button className="secondary" disabled={!feedback.trim()} onClick={() => void work(async () => onSave(await api.optimizePersona(profile.id, feedback)))}>应用反馈</button>
        <button className="secondary" onClick={() => void work(async () => {
          const result = await api.evaluatePersona(profile.id)
          setNotice('模型评分 ' + result.overall + '/100 · ' + result.comments)
        })}>评估性格</button>
      </div>
    </details>}
    {!creating && !profile.is_builtin && <button className="danger" onClick={() => {
      if (confirm('删除这位伴侣及其聊天和记忆？共享音色将保留。')) void work(async () => {
        await api.deletePersona(profile.id)
        savePortrait(profile.id)
        localStorage.removeItem('companion.session.' + profile.id)
        onDelete()
      })
    }}>删除这位伴侣</button>}
    {notice && <p className="notice" role="status">{notice}</p>}
  </fieldset>
}
