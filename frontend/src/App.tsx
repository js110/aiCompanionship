import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react'
import { cancelDeviceReminder, syncDeviceReminders } from './lib/reminder'
import { Capacitor } from '@capacitor/core'
import { X } from 'lucide-react'
import ChatInterface from './components/ChatInterface'
import Sidebar, { type Panel } from './components/Sidebar'
import Header from './components/Header'
import ContinuousVoiceChat from './components/ContinuousVoiceChat'
import MemorySettings from './components/MemorySettings'
import ReplyStyle from './components/ReplyStyle'
import VoiceSettings from './components/VoiceSettings'
import ImageChat from './components/ImageChat'
import PrivateTools from './components/PrivateTools'
import type { Dialect, Message, PersonaSkill } from './types'
import { api, audioSrc, failure, serverUrl, setServerUrl, getToken, setToken } from './lib/api'

const LiveKitVoiceChat = lazy(() => import('./components/LiveKitVoiceChat'))
const needsServer = Capacitor.isNativePlatform() || import.meta.env.VITE_EXTERNAL_BACKEND === 'true'
const titles = { create: '创建伴侣', profile: '性格与设定', notes: '记忆册', voice: '声音与方言', call: '语音通话', image: '看图聊天', private: '私有空间' }

export default function App() {
  const [profiles, setProfiles] = useState<PersonaSkill[]>([])
  const [active, setActive] = useState('')
  const [dialects, setDialects] = useState<Dialect[]>([])
  const [error, setError] = useState('')
  const [locked, setLocked] = useState(false)
  const [address, setAddress] = useState(serverUrl())
  const [password, setPassword] = useState('')
  const [showMenu, setShowMenu] = useState(false)


  const load = useCallback(async () => {
    try {
      if (needsServer && !serverUrl()) { setLocked(true); return }
      const health = await api.health()
      if (health.auth_required && !getToken()) { setLocked(true); return }
      const [{ personas }, options] = await Promise.all([api.listPersonas(), api.dialects()])
      const selected = personas.find(p => p.is_active) || personas[0]
      setLocked(false)
      setProfiles(personas)
      setActive(selected.id)
      setDialects(options)
      setError('')
    } catch (e) {
      if (typeof e === 'object' && e && 'response' in e && (e as { response?: { status?: number } }).response?.status === 401) { setLocked(true); setError('访问密钥无效，请重试') }
      else setError(failure(e))
    }
  }, [])

  useEffect(() => { void load() }, [load])

  function update(p: PersonaSkill) {
    setProfiles(list => list.some(x => x.id === p.id) ? list.map(x => x.id === p.id ? p : x) : [p, ...list])
    setActive(p.id)

    setShowMenu(false)
  }

  const profile = profiles.find(p => p.id === active)
  if (locked) return <form className="boot" onSubmit={e => {
    e.preventDefault()
    try {
      setServerUrl(address)
      setToken(password)
      setPassword('')
      setError('')
      setLocked(false)
      void load()
    } catch (err) { setError((err as Error).message) }
  }}>
    <h1>小伴 · 私有空间</h1>
    <label>{needsServer ? '私有后端地址' : '服务地址（网页留空使用本站）'}<input required={needsServer} value={address} onChange={e => setAddress(e.target.value)}
      placeholder="https://your-private-domain.example"/></label>
    <label>访问密钥<input type="password" autoComplete="current-password" value={password}
      onChange={e => setPassword(e.target.value)}/></label>
    {error && <p role="alert">{error}</p>}
    <button type="submit" className="primary">连接</button>
  </form>
  if (!profile || error) return <div className="boot">
    {error || '正在打开小伴…'}
    {error && <button type="button" onClick={() => setLocked(true)}>修改连接设置</button>}
    {error && <button className="primary" onClick={load}>重新连接</button>}
  </div>

  return <Workspace key={active + profile.active_session_id} profile={profile} profiles={profiles} dialects={dialects}
    update={update} refresh={load} showMenu={showMenu} setShowMenu={setShowMenu}
    reset={() => {
      void api.updatePersona(profile.id, { active_session_id: crypto.randomUUID() }).then(update)
        .catch(() => setError('新对话未能同步，请重试'))
    }}/>
}

interface WorkspaceProps {
  profile: PersonaSkill
  profiles: PersonaSkill[]
  dialects: Dialect[]
  update: (p: PersonaSkill) => void
  refresh: () => void
  reset: () => void
  showMenu: boolean
  setShowMenu: (show: boolean) => void
}

function Workspace({ profile, profiles, dialects, update, refresh, reset, showMenu, setShowMenu }: WorkspaceProps) {
  const session = profile.active_session_id
  const [reminders, setReminders] = useState<Array<{ id: string; persona_id: string; title: string; message: string }>>([])
  useEffect(() => {
    const refreshDue = () => { void api.dueReminders().then(setReminders).catch(() => {}) }
    refreshDue()
    void syncDeviceReminders().catch(() => {})
    const timer = setInterval(() => {
      refreshDue()
      void syncDeviceReminders().catch(() => {})
    }, 60_000)
    return () => clearInterval(timer)
  }, [])
  const [panel, setPanel] = useState<Panel>()
  const [messages, setMessages] = useState<Message[]>([])
  const [busy, setBusy] = useState(false)
  const [ready, setReady] = useState(false)
  const [playing, setPlaying] = useState(false)
  const [voice, setVoice] = useState(false)
  const [story, setStory] = useState<{ text: string }>()
  const [draft, setDraft] = useState('')
  const [notice, setNotice] = useState('')
  const audio = useRef<HTMLAudioElement>(null)
  const dialog = useRef<HTMLDialogElement>(null)
  const dialect = dialects.find(d => d.id === profile.dialect)?.name ?? ''
  const disabled = busy || !ready

  const reload = useCallback(async () => {
    setReady(false)
    try {
      const { memories } = await api.getMemories(session, profile.id)
      setMessages(memories.reverse().map(m => ({
        id: m.id, role: m.metadata.role, content: m.text, timestamp: new Date(m.timestamp),
      })))
    } catch (e) { setNotice(failure(e)) } finally { setReady(true) }
  }, [session, profile.id])

  useEffect(() => {
    void reload()
  }, [reload])

  useEffect(() => {
    if (disabled || panel) return
    function resume() {
      refresh()
      void reload()
    }
    window.addEventListener('focus', resume)
    return () => window.removeEventListener('focus', resume)
  }, [disabled, panel, refresh, reload])

  useEffect(() => {
    if (panel) {
      dialog.current?.showModal()
      dialog.current?.scrollTo(0, 0)
    }
    else dialog.current?.close()
  }, [panel])

  function stop() {
    audio.current?.pause()
    setPlaying(false)
  }

  function play(url: string) {
    if (!audio.current) return
    void audioSrc(url).then(src => {
      if (!audio.current) { URL.revokeObjectURL(src); return }
      const previous = audio.current.src
      audio.current.src = src
      if (previous.startsWith('blob:')) URL.revokeObjectURL(previous)
      void audio.current.play().catch(() => setNotice('播放失败，请检查浏览器音频权限或重新合成。'))
    }).catch(() => setNotice('无法读取音频，请检查访问密钥。'))
  }

  function open(p: Panel, text = '') {
    stop()
    setShowMenu(false)
    setDraft(text)
    setPanel(p)
  }

  function saved(p: PersonaSkill, warning?: string) {
    if (p.id !== profile.id) {
      void api.activatePersona(p.id).then(result => update(result.persona)).catch(e => setNotice(failure(e)))
    } else update(p)
    setPanel(undefined)
    setNotice(warning || '已保存，下次回复将使用新设定。')
  }

  function append(role: Message['role'], content: string, audioUrl?: string) {
    const message = { id: crypto.randomUUID(), role, content, timestamp: new Date(), audioUrl }
    setMessages(old => [...old, message])
  }

  async function send(text: string) {
    stop()
    setBusy(true)
    setNotice('')
    append('user', text)
    try {
      const result = await api.sendMessage({ message: text, persona_id: profile.id, conversation_id: session, voice_input: voice })
      append('assistant', result.message, result.audio_url)
      setNotice([result.remembered && '已加入记忆册', result.audio_error].filter(Boolean).join(' · '))
      if (result.audio_url) play(result.audio_url)
    } catch (e) { setNotice(failure(e)) } finally { setBusy(false) }
  }

  return <div className="companion">
    <Sidebar list={profiles} profile={profile} select={p => {
      void api.activatePersona(p.id).then(result => update(result.persona)).catch(() => setNotice('切换伴侣未能同步到其他设备'))
    }} open={open} newSession={reset}
      mobile={showMenu} close={() => setShowMenu(false)} disabled={disabled}/>
    <main className={'chat-pane landscape' + (messages.length ? ' in-chat' : '')}>
      <Header profile={profile} dialect={dialect} openMenu={() => setShowMenu(true)} disabled={disabled}
        onCall={() => open('call')} onNotes={() => open('notes')} onSettings={() => open('profile')}/>
      {reminders.length > 0 && <aside role="status" className="notice">
        {reminders.map(item => <div key={item.id} className="row">
          <span>{item.title}{item.message !== item.title && '：' + item.message}</span>
          <button className="secondary" onClick={() => void api.dismissReminder(item.id)
            .then(() => { setReminders(list => list.filter(x => x.id !== item.id)); void cancelDeviceReminder(item.id) })}>知道了</button>
        </div>)}
      </aside>}
      <ChatInterface profile={profile} story={story} messages={messages} busy={busy || !ready} notice={notice} dismiss={() => setNotice('')}
        onCall={() => open('call')} voice={voice} onVoice={() => { stop(); setVoice(!voice) }}
        onSettings={() => open('profile')} onSend={send} onPlay={play} playing={playing} stop={stop}
        onSound={() => open('voice')} onNote={text => open('notes', text)} onImage={() => open('image')}/>
    </main>
    <audio ref={audio} onPlay={() => setPlaying(true)} onEnded={stop} onPause={() => setPlaying(false)}/>
    <dialog className={panel === 'call' ? 'call-dialog landscape' : ''} ref={dialog} onCancel={() => setPanel(undefined)} aria-label={panel && titles[panel]}
      onClick={e => { if (e.target === e.currentTarget) setPanel(undefined) }}>
      {panel && <div className="drawer">
        <div className="panel-title">
          <div className="min-w-0"><h2>{titles[panel]}</h2>{panel !== 'create' && panel !== 'call' && <p className="sub truncate">{profile.name} · AI 模拟 · {dialect}</p>}</div>
          <button className="icon" aria-label="关闭面板" onClick={() => setPanel(undefined)}><X/></button>
        </div>
        {(panel === 'create' || panel === 'profile') && <ReplyStyle session={session} profile={profile} dialects={dialects}
          creating={panel === 'create'} onSave={saved} onDelete={refresh}/>}
        {panel === 'notes' && <MemorySettings profile={profile} session={session} draft={draft} update={update} cleared={reset}
          discuss={text => { setPanel(undefined); setStory({ text }) }}/>}
        {panel === 'voice' && <VoiceSettings profile={profile} dialects={dialects} onSave={saved} onRefresh={refresh}/>}
        {panel === 'private' && <PrivateTools profile={profile} session={session} onRestore={() => location.reload()}/>}
        {panel === 'image' && <ImageChat conversationId={session} personaId={profile.id} onSent={reload} onBack={() => setPanel(undefined)}/>}
        {panel === 'call' && <>
          <ContinuousVoiceChat dialect={dialect} conversationId={session} profile={profile} onSettings={() => open('voice')} onExchangeComplete={(user, reply) => {
            append('user', user); append('assistant', reply)
          }}/>
          {import.meta.env.VITE_LIVEKIT_TOKEN && <details className="settings">
            <summary>LiveKit 实验室</summary>
            <Suspense fallback="正在连接…"><LiveKitVoiceChat livekitUrl={import.meta.env.VITE_LIVEKIT_URL || 'ws://localhost:7880'} token={import.meta.env.VITE_LIVEKIT_TOKEN}/></Suspense>
          </details>}
        </>}
      </div>}
    </dialog>
  </div>
}
