import { useState } from 'react'
import { BookHeart, Menu, Moon, Phone, Settings2, Sun } from 'lucide-react'
import { modes, type PersonaSkill } from '../types'

interface Props {
  profile: PersonaSkill
  dialect: string
  openMenu: () => void
  onCall: () => void
  onNotes: () => void
  onSettings: () => void
  disabled: boolean
}

export default function Header({ profile, dialect, openMenu, onCall, onNotes, onSettings, disabled }: Props) {
  const [night, setNight] = useState(() => document.documentElement.classList.contains('dark'))
  const themeLabel = night ? '切换到日间模式' : '切换到夜间模式'
  return <header className="chat-head">
    <button className="icon mobile" aria-label="切换伴侣" onClick={openMenu}><Menu /></button>
    <div className="flex-1 min-w-0">
      <button className="profile-title" onClick={onSettings} disabled={disabled} title="性格与设定">
        <strong className="truncate">{profile.name}</strong><Settings2 size={15}/>
      </button>
      <p className="sub truncate">AI 模拟 · {modes[profile.mode]} · {dialect}</p>
    </div>
    <button className="icon" aria-label={themeLabel} title={themeLabel} onClick={() => {
      document.documentElement.classList.toggle('dark', !night)
      setNight(!night)
      localStorage.setItem('companion.theme', night ? 'light' : 'dark')
    }}>{night ? <Sun/> : <Moon/>}</button>
    <button className="quiet" onClick={onNotes} disabled={disabled} aria-label="记忆册"><BookHeart/><span className="desktop">记忆册</span></button>
    <button className="primary" onClick={onCall} disabled={disabled} aria-label="语音通话"><Phone/><span className="desktop">语音通话</span></button>
  </header>
}
