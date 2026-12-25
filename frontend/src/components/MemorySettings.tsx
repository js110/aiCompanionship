import { useEffect, useRef, useState } from 'react'
import { BookHeart, MessageCircle, Pencil, Plus, Search, Trash2 } from 'lucide-react'
import { api, failure } from '../lib/api'
import type { Note, PersonaSkill } from '../types'

interface Props {
  profile: PersonaSkill
  session: string
  draft: string
  update: (profile: PersonaSkill) => void
  cleared: () => void
  discuss: (text: string) => void
}

const kinds = { fact: '关于我', story: '往事', style: '说话习惯' }
const filters = { all: '全部', ...kinds }
const date = new Intl.DateTimeFormat('zh-CN', { dateStyle: 'long' })
const time = new Intl.DateTimeFormat('zh-CN', { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })

export default function MemorySettings({ profile, session, draft, update, cleared, discuss }: Props) {
  const [notes, setNotes] = useState<Note[]>([])
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState<keyof typeof filters>('all')
  const [text, setText] = useState(draft.slice(0, 400))
  const defaultKind = profile.mode === 'memorial' ? 'story' : 'fact'
  const [kind, setKind] = useState<Note['kind']>(defaultKind)
  const [editing, setEditing] = useState<string>()
  const [composing, setComposing] = useState(Boolean(draft))
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(true)
  const editor = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let current = true
    api.notes(profile.id).then(result => { if (current) setNotes(result) })
      .catch(e => { if (current) setError(failure(e)) }).finally(() => { if (current) setBusy(false) })
    return () => { current = false }
  }, [profile.id])

  useEffect(() => {
    if (composing) editor.current?.scrollIntoView({ block: 'nearest' })
  }, [composing, editing])

  async function change(action: () => Promise<void>) {
    setBusy(true)
    setError('')
    try { await action() } catch (e) { setError(failure(e)) } finally { setBusy(false) }
  }

  function reset() {
    setEditing(undefined)
    setText('')
    setComposing(false)
    setError('')
  }

  const days = new Map<string, Note[]>()
  const needle = query.trim().toLowerCase()
  for (const note of notes) {
    if (filter !== 'all' && note.kind !== filter) continue
    if (needle && !note.text.toLowerCase().includes(needle)) continue
    const day = date.format(new Date(note.updated))
    if (!days.has(day)) days.set(day, [])
    days.get(day)!.push(note)
  }

  return <fieldset className="settings" disabled={busy}>
    <div>
      <label className="check"><input type="checkbox" checked={profile.auto_memory} onChange={e => {
        const auto_memory = e.target.checked
        void change(async () => update(await api.updatePersona(profile.id, { auto_memory })))
      }}/>从聊天中自动记住偏好</label>
      <p className="hint">试试说“以后叫我小禾”或“以后回复简短一点”。关闭后仍保留聊天记录和已有记忆。</p>
    </div>
    <div className="row">
      <BookHeart size={18}/><h3>长期记忆 · {notes.length}</h3>
      {!composing && <button className="primary ml-auto" onClick={() => {
        setKind(filter === 'all' ? defaultKind : filter)
        setComposing(true)
      }}><Plus/>写一条</button>}
    </div>
    {composing && <div className="well" id="note-editor" ref={editor}>
      <div className="switches" role="group" aria-label="记忆类型">
        {(Object.keys(kinds) as Note['kind'][]).map(k => <button key={k} aria-pressed={kind === k}
          onClick={() => setKind(k)}>{kinds[k]}</button>)}
      </div>
      <textarea rows={3} aria-label="记忆内容" value={text} onChange={e => setText(e.target.value)} maxLength={400}
        placeholder={kind === 'story' ? '小时候，每个周末奶奶都会带我去早市。' : kind === 'style' ? '聊到工作时，先听我说完。' : '我爱喝冻柠茶，少糖少冰。'}/>
      <div className="row">
        <small>{text.length}/400</small>
        <button className="quiet" onClick={reset}>取消</button>
        <button className="primary ml-auto" disabled={!text.trim()} onClick={() => void change(async () => {
          setNotes(await api.saveNote(profile.id, text.trim(), kind, editing))
          reset()
          setFilter('all')
          setQuery('')
        })}>{editing ? '保存修改' : '记下来'}</button>
      </div>
    </div>}
    {error && <p role="alert" className="notice">{error}</p>}
    <div className="journal">
      {notes.length > 0 && <>
        <div className="note-search">
          <Search size={16}/>
          <input type="search" placeholder="搜索记忆…" aria-label="搜索记忆" value={query} onChange={e => setQuery(e.target.value)}/>
        </div>
        <div className="switches" role="group" aria-label="筛选记忆">
          {(Object.keys(filters) as (keyof typeof filters)[]).map(k => <button key={k} aria-pressed={filter === k}
            onClick={() => setFilter(k)}>{filters[k]}</button>)}
        </div>
      </>}
      {!busy && !error && !days.size && <p className="hint empty">
        {notes.length ? '没有找到匹配的记忆。' : '想留住哪一刻？写下你们的第一条记忆。'}
      </p>}
      {[...days].map(([day, entries]) => <section className="journal-day" key={day}>
        <h4>{day}</h4>
        {entries.map(n => <article key={n.id}>
          <div className="row">
            <small>{kinds[n.kind]} · {n.source === 'chat' ? '聊天中记住' : '手动记录'} · <time dateTime={n.updated}>{time.format(new Date(n.updated))}</time></small>
            <button className="icon ml-auto" aria-label="编辑记忆" disabled={composing} onClick={() => {
              setEditing(n.id); setText(n.text); setKind(n.kind); setComposing(true)
            }}><Pencil/></button>
            <button className="icon" aria-label="删除记忆" onClick={() => {
              if (confirm('删除这条长期记忆？原聊天记录会保留。')) void change(async () => {
                setNotes(await api.removeNote(profile.id, n.id))
                if (editing === n.id) reset()
              })
            }}><Trash2/></button>
          </div>
          <p>{n.text}</p>
          {n.kind === 'story' && <button className="quiet" disabled={composing} onClick={() => discuss(n.text)}>
            <MessageCircle/>聊聊这段往事
          </button>}
        </article>)}
      </section>)}
    </div>
    <div>
      <p className="hint">按最近更新时间排列，仅供这位伴侣跨对话使用。修改或删除记忆后，原聊天里仍可能有同一内容。</p>
      <details>
        <summary>管理聊天记录</summary>
        <div className="row">
          <button className="danger" onClick={() => {
            if (confirm('清除本次聊天记录？长期记忆将保留。')) void change(async () => { await api.clearMemories(session, profile.id); cleared() })
          }}>清除本次聊天</button>
          <button className="danger ml-auto" onClick={() => {
            if (confirm('清空这位伴侣所有对话、长期记忆、提醒和导入范例？声音与性格设定将保留。')) void change(async () => { await api.forgetAll(profile.id); cleared() })
          }}>清空全部聊天和记忆</button>
        </div>
      </details>
    </div>
  </fieldset>
}
