import { Plus, MessageSquarePlus, AudioLines, Settings2, BookHeart, X, Leaf, Coffee, Heart, Flower2, Sun, Star, Sprout } from 'lucide-react'
import type { PersonaSkill } from '../types'
import { modes } from '../types'

export type Panel = 'create' | 'profile' | 'notes' | 'voice' | 'image' | 'call'

interface Props {
  list: PersonaSkill[]
  profile: PersonaSkill
  select: (p: PersonaSkill) => void
  open: (panel: Panel) => void
  newSession: () => void
  mobile: boolean
  close: () => void
  disabled: boolean
}

export function Portrait({ profile }: { profile: PersonaSkill }) {
  const glyphs: Record<string, typeof Leaf> = {
    persona_default: Leaf, persona_friend: Heart, persona_advisor: Coffee,
    persona_energetic: Sun, persona_calm: Flower2,
  }
  const Glyph = glyphs[profile.id] ?? (profile.mode === 'idol' ? Star : profile.mode === 'memorial' ? Flower2 : Sprout)
  return <div className={'portrait ' + (profile.is_builtin ? profile.id : profile.mode)}><Glyph size={19}/></div>
}

export default function Sidebar({ list, profile, select, open, newSession, mobile, close, disabled }: Props) {
  return <>
    {mobile && <button className="scrim" onClick={close} aria-label="收起列表"/>}
    <aside className={'rail ' + (mobile ? 'shown' : '')}>
      <div className="brand"><div className="mark"><AudioLines size={22} /></div>小伴
        <span>AI Companion</span>
        <button className="icon mobile ml-auto" onClick={close} aria-label="关闭"><X/></button>
      </div>
      <button className="create" disabled={disabled} onClick={() => open('create')}><Plus size={18}/>创建伴侣</button>
      <h2>我的伴侣 <span>{list.length}</span></h2>
      <nav>
        {list.map(p => <button key={p.id} aria-current={profile.id === p.id} disabled={disabled} onClick={() => select(p)}>
          <Portrait profile={p} />
          <span className="truncate">{p.name}<small className="truncate">{p.description || modes[p.mode]}</small></span>
        </button>)}
      </nav>
      <div className="rail-actions">
        <button disabled={disabled} onClick={newSession}><MessageSquarePlus/>新对话</button>
        <button disabled={disabled} onClick={() => open('profile')}><Settings2/>性格与设定</button>
        <button disabled={disabled} onClick={() => open('voice')}><AudioLines/>声音与方言</button>
        <button disabled={disabled} onClick={() => open('notes')}><BookHeart/>记忆册</button>
      </div>
    </aside>
  </>
}
