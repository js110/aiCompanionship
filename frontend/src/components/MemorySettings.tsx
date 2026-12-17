import { useEffect, useState } from 'react'
import { Pencil, Trash2 } from 'lucide-react'
import { api, failure } from '../lib/api'
import type { Note, PersonaSkill } from '../types'

interface Props {
  profile: PersonaSkill
  session: string
  draft: string
  update: (profile: PersonaSkill) => void
  cleared: () => void
}

const kinds = { fact: '关于我', story: '往事', style: '说话习惯' }

export default function MemorySettings({ profile, session, draft, update, cleared }: Props) {
  const [notes, setNotes] = useState<Note[]>([])
  const [text, setText] = useState(draft.slice(0, 400))
  const [kind, setKind] = useState<Note['kind']>(profile.mode === 'memorial' ? 'story' : 'fact')
  const [editing, setEditing] = useState<string>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(true)

  useEffect(() => {
    let current = true
    api.notes(profile.id).then(result => { if (current) setNotes(result) })
      .catch(e => setError(failure(e))).finally(() => { if (current) setBusy(false) })
    return () => { current = false }
  }, [profile.id])

  async function change(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    try { await action() } catch (e) { setError(failure(e)) } finally { setBusy(false) }
  }

  function reset() { setEditing(undefined); setText('') }

  return <fieldset className="settings" disabled={busy}>
    <div>
      <label className="check"><input type="checkbox" checked={profile.auto_memory} onChange={e => {
        const auto_memory = e.target.checked
        void change(async () => update(await api.updatePersona(profile.id, { auto_memory })))
      }}/>从聊天中自动记住偏好</label>
      <p className="hint">会识别“我喜欢…”“记住…”“以后回复简短一点”等明确表达。关闭后仍保留聊天记录和已有记忆。</p>
    </div>
    <div className="well" id="note-editor">
      <div className="switches">{(Object.keys(kinds) as Note['kind'][]).map(k => <button key={k} aria-pressed={kind === k} onClick={() => setKind(k)}>{kinds[k]}</button>)}</div>
      <textarea rows={3} aria-label="记忆内容" value={text} onChange={e => setText(e.target.value)} maxLength={400}
        placeholder={kind === 'story' ? '小时候，每个周末奶奶都会带我去早市。' : kind === 'style' ? '聊到工作时，先听我说完。' : '我爱喝冻柠茶，少糖少冰。'}/>
      <div className="row">
        <small>{text.length}/400</small>
        {editing && <button className="quiet" onClick={reset}>取消</button>}
        <button className="primary ml-auto" disabled={!text.trim()} onClick={() => void change(async () => {
          setNotes(await api.saveNote(profile.id, text.trim(), kind, editing))
          reset()
        })}>{editing ? '保存修改' : '记下来'}</button>
      </div>
    </div>
    {error && <p role="alert" className="notice">{error}</p>}
    <div>
      <h3>长期记忆 · {notes.length}</h3>
      <p className="hint">仅供这位伴侣跨对话使用。修改或删除记忆后，原聊天里仍可能有同一内容。</p>
      {notes.map(n => <article className="note" key={n.id}>
        <div className="row">
          <small>{kinds[n.kind]} · {n.source === 'chat' ? '聊天中记住' : '手动记录'}</small>
          <button className="icon ml-auto" aria-label="编辑记忆" onClick={() => {
            setEditing(n.id); setText(n.text); setKind(n.kind)
            document.getElementById('note-editor')?.scrollIntoView()
          }}><Pencil/></button>
          <button className="icon" aria-label="删除记忆" onClick={() => void change(async () => {
            setNotes(await api.removeNote(profile.id, n.id))
            if (editing === n.id) reset()
          })}><Trash2/></button>
        </div>
        <p>{n.text}</p>
      </article>)}
    </div>
    <div className="row">
      <button className="danger" onClick={() => {
        if (confirm('清除本次聊天记录？长期记忆将保留。')) void change(async () => { await api.clearMemories(session, profile.id); cleared() })
      }}>清除本次聊天</button>
      <button className="danger ml-auto" onClick={() => {
        if (confirm('清空这位伴侣所有对话和长期记忆？声音与性格设定将保留。')) void change(async () => { await api.forgetAll(profile.id); cleared() })
      }}>清空全部聊天和记忆</button>
    </div>
  </fieldset>
}
