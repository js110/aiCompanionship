import { useState } from 'react'
import GrowthEditor from './GrowthEditor'
import { PortraitPicker } from './Portrait'
import { portraitFor, savePortrait } from '../lib/portrait'
import { api, failure } from '../lib/api'
import { modes, type Dialect, type GrowthChange, type PersonaSkill, type PersonaStyleParameters, type PersonaUpdateRequest } from '../types'

interface Props {
  profile: PersonaSkill
  creating: boolean
  session: string
  dialects: Dialect[]
  onSave: (p: PersonaSkill, warning?: string) => void
  onDelete: () => void
}

const params: Record<keyof PersonaStyleParameters, string> = {
  tone: '语气强度', creativity: '想象力', formality: '正式程度', humor: '幽默感', empathy: '共情程度',
}

export default function ReplyStyle({ profile, creating, session, dialects, onSave, onDelete }: Props) {
  const [portrait, setPortrait] = useState(() => creating ? '5' : portraitFor(profile.id))
  const [reading, setReading] = useState(false)
  const [name, setName] = useState(creating ? '' : profile.name)
  const [mode, setMode] = useState<PersonaSkill['mode']>(creating ? 'companion' : profile.mode)
  const [dialect, setDialect] = useState(creating ? 'mandarin' : profile.dialect)
  const [description, setDescription] = useState(creating ? '' : profile.description)
  const [learning, setLearning] = useState(false)
  const [instructions, setInstructions] = useState(creating ? '' : profile.custom_instructions)
  const [style, setStyle] = useState<PersonaStyleParameters>(creating
    ? { tone: 40, creativity: 50, formality: 20, humor: 45, empathy: 75 } : profile.style_parameters)
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)

  async function work(action: () => Promise<void>) {
    setBusy(true)
    setNotice('')
    try { await action() } catch (e) { setNotice(failure(e)) } finally { setBusy(false) }
  }

  async function save(change?: GrowthChange) {
    function commit(persona: PersonaSkill) {
      try { savePortrait(persona.id, portrait) }
      catch { return onSave(persona, '设定已保存，但浏览器空间不足，头像未保存。') }
      onSave(persona)
    }
    const patch: PersonaUpdateRequest = {
      name: name.trim(), description, mode, dialect, custom_instructions: instructions,
    }
    if (creating) {
      commit(await api.createPersona({ ...patch, name: name.trim(), style_parameters: style, initial_style: change?.text }))
    } else {
      commit(await api.updatePersona(profile.id, { ...patch, style_parameters: style, growth_change: change }))
    }
  }

  return <fieldset className="settings" disabled={busy || reading}>
    <div className="switches profile-tabs">
      <button aria-pressed={!learning} onClick={() => setLearning(false)}>基础设定</button>
      <button aria-pressed={learning} onClick={() => setLearning(true)}>性格成长</button>
    </div>
    <div hidden={!learning}>
      <GrowthEditor profile={creating ? undefined : profile} session={session} named={Boolean(name.trim())}
        onSave={change => void work(() => save(change))} onReading={setReading}/>
    </div>
    {!learning && <>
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
      <button className="learn-link" onClick={() => setLearning(true)}>从对话或示例学习说话风格 →</button>
      <div>
        {(Object.keys(params) as (keyof PersonaStyleParameters)[]).map(k => <label key={k} className="slider">
          {params[k]}<input type="range" min={0} max={100} value={style[k]}
            onChange={e => setStyle({ ...style, [k]: Number(e.target.value) })}/><span>{style[k]}</span>
        </label>)}
      </div>
      <button className="primary full" disabled={!name.trim()} onClick={() => void work(() => save())}>
        {busy ? '处理中…' : creating ? '创建并开始聊天' : '保存设定'}
      </button>
      {!creating && <details>
        <summary>评估已保存的性格</summary>
        <p className="hint">会将已保存的设定与测试问题发给对话模型。</p>
        <div className="row">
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
    </>}
    {notice && <p className="notice" role="status">{notice}</p>}
  </fieldset>
}
