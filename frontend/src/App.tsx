import { lazy, Suspense, useCallback, useEffect, useRef, useState } from 'react'
import { X } from 'lucide-react'
import ChatInterface from './components/ChatInterface'
import Sidebar, { type Panel } from './components/Sidebar'
import Header from './components/Header'
import ContinuousVoiceChat from './components/ContinuousVoiceChat'
import MemorySettings from './components/MemorySettings'
import ReplyStyle from './components/ReplyStyle'
import VoiceSettings from './components/VoiceSettings'
import ImageChat from './components/ImageChat'
import type { Dialect, Message, PersonaSkill } from './types'
import { api, audioSrc, failure } from './lib/api'

const LiveKitVoiceChat = lazy(() => import('./components/LiveKitVoiceChat'))
const titles = { create: '创建伴侣', profile: '性格与设定', notes: '记忆册', voice: '声音与方言', call: '语音通话', image: '看图聊天' }

function sessionFor(id: string, renew = false) {
  const key = 'companion.session.' + id
  const old = localStorage.getItem(key)
  if (old && !renew) return old
  const session = crypto.randomUUID()
  localStorage.setItem(key, session)
  return session
}

export default function App() {
  const [profiles, setProfiles] = useState<PersonaSkill[]>([])
  const [active, setActive] = useState('')
  const [dialects, setDialects] = useState<Dialect[]>([])
  const [error, setError] = useState('')
  const [showMenu, setShowMenu] = useState(false)
  const [generation, setGeneration] = useState(0)

  const load = useCallback(async () => {
    try {
      const [{ personas }, options] = await Promise.all([api.listPersonas(), api.dialects()])
      const saved = localStorage.getItem('companion.active')
      const selected = personas.find(p => p.id === saved) || personas.find(p => p.is_active) || personas[0]
      setProfiles(personas)
      setActive(selected.id)
      setDialects(options)
      setError('')
    } catch (e) { setError(failure(e)) }
  }, [])

  useEffect(() => { void load() }, [load])

  function update(p: PersonaSkill) {
    setProfiles(list => list.some(x => x.id === p.id) ? list.map(x => x.id === p.id ? p : x) : [p, ...list])
    setActive(p.id)
    localStorage.setItem('companion.active', p.id)
    setShowMenu(false)
  }

  const profile = profiles.find(p => p.id === active)
  if (!profile || error) return <div className="boot">
    {error || '正在打开小伴…'}
    {error && <button className="primary" onClick={load}>重新连接</button>}
  </div>

  return <Workspace key={active + generation} profile={profile} profiles={profiles} dialects={dialects}
    update={update} refresh={load} showMenu={showMenu} setShowMenu={setShowMenu}
    reset={() => { sessionFor(active, true); setShowMenu(false); setGeneration(n => n + 1) }}/>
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
  const [session] = useState(() => sessionFor(profile.id))
  const [panel, setPanel] = useState<Panel>()
  const [messages, setMessages] = useState<Message[]>([])
  const [busy, setBusy] = useState(false)
  const [ready, setReady] = useState(false)
  const [recording, setRecording] = useState(false)
  const [playing, setPlaying] = useState(false)
  const [voice, setVoice] = useState(false)
  const [draft, setDraft] = useState('')
  const [notice, setNotice] = useState('')
  const audio = useRef<HTMLAudioElement>(null)
  const recorder = useRef<MediaRecorder>()
  const dialog = useRef<HTMLDialogElement>(null)
  const dialect = dialects.find(d => d.id === profile.dialect)?.name ?? ''
  const disabled = busy || recording || !ready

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
    return () => {
      if (recorder.current) {
        recorder.current.onstop = null
        recorder.current.stream.getTracks().forEach(t => t.stop())
      }
    }
  }, [reload])

  useEffect(() => {
    if (panel) dialog.current?.showModal()
    else dialog.current?.close()
  }, [panel])

  function stop() {
    audio.current?.pause()
    setPlaying(false)
  }

  function play(url: string) {
    if (!audio.current) return
    audio.current.src = audioSrc(url)
    void audio.current.play().catch(() => setNotice('播放失败，请检查浏览器音频权限或重新合成。'))
  }

  function open(p: Panel, text = '') {
    stop()
    setShowMenu(false)
    setDraft(text)
    setPanel(p)
  }

  function saved(p: PersonaSkill) {
    update(p)
    setPanel(undefined)
    setNotice('已保存，下次回复将使用新设定。')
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

  async function record() {
    if (recorder.current?.state === 'recording') {
      recorder.current.stop()
      return
    }
    stop()
    setRecording(true)
    let stream: MediaStream | undefined
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true } })
      const mic = new MediaRecorder(stream)
      recorder.current = mic
      const chunks: Blob[] = []
      mic.ondataavailable = e => chunks.push(e.data)
      const timer = window.setTimeout(() => { if (mic.state === 'recording') mic.stop() }, 60000)
      mic.onstop = async () => {
        window.clearTimeout(timer)
        mic.stream.getTracks().forEach(t => t.stop())
        setRecording(false)
        setBusy(true)
        try {
          const { text } = await api.speechToText(new Blob(chunks, { type: mic.mimeType }))
          if (text.trim()) await send(text)
          else setNotice('没听清，请再试一次。')
        } catch (e) { setNotice(failure(e)) } finally { setBusy(false) }
      }
      mic.start()
    } catch {
      stream?.getTracks().forEach(t => t.stop())
      setRecording(false)
      setNotice('无法使用麦克风，请检查录音权限。')
    }
  }

  return <div className="companion">
    <Sidebar list={profiles} profile={profile} select={update} open={open} newSession={reset}
      mobile={showMenu} close={() => setShowMenu(false)} disabled={disabled}/>
    <main className="chat-pane">
      <Header profile={profile} dialect={dialect} openMenu={() => setShowMenu(true)} disabled={disabled}
        onCall={() => open('call')} onNotes={() => open('notes')} onSettings={() => open('profile')}/>
      <ChatInterface profile={profile} messages={messages} busy={busy || !ready} notice={notice} dismiss={() => setNotice('')}
        recording={recording} onRecord={record} voice={voice} onVoice={() => { stop(); setVoice(!voice) }}
        onSend={send} onPlay={play} playing={playing} stop={stop}
        onSound={() => open('voice')} onNote={text => open('notes', text)} onImage={() => open('image')}/>
    </main>
    <audio ref={audio} onPlay={() => setPlaying(true)} onEnded={stop} onPause={() => setPlaying(false)}/>
    <dialog ref={dialog} onCancel={() => setPanel(undefined)} aria-label={panel && titles[panel]}
      onClick={e => { if (e.target === e.currentTarget) setPanel(undefined) }}>
      {panel && <div className="drawer">
        <div className="panel-title">
          <div className="min-w-0"><h2>{titles[panel]}</h2>{panel !== 'create' && <p className="sub truncate">{profile.name} · AI 模拟 · {dialect}</p>}</div>
          <button className="icon" aria-label="关闭面板" onClick={() => setPanel(undefined)}><X/></button>
        </div>
        {(panel === 'create' || panel === 'profile') && <ReplyStyle profile={profile} dialects={dialects}
          creating={panel === 'create'} onSave={saved} onDelete={refresh}/>}
        {panel === 'notes' && <MemorySettings profile={profile} session={session} draft={draft} update={update} cleared={reset}/>}
        {panel === 'voice' && <VoiceSettings profile={profile} dialects={dialects} onSave={saved} onRefresh={refresh}/>}
        {panel === 'image' && <ImageChat conversationId={session} personaId={profile.id} onSent={reload} onBack={() => setPanel(undefined)}/>}
        {panel === 'call' && <div className="settings">
          <ContinuousVoiceChat conversationId={session} personaId={profile.id} onExchangeComplete={(user, reply) => {
            append('user', user); append('assistant', reply)
          }}/>
          {import.meta.env.VITE_LIVEKIT_TOKEN && <details>
            <summary>LiveKit 实验室</summary>
            <Suspense fallback="正在连接…"><LiveKitVoiceChat livekitUrl={import.meta.env.VITE_LIVEKIT_URL || 'ws://localhost:7880'} token={import.meta.env.VITE_LIVEKIT_TOKEN}/></Suspense>
          </details>}
        </div>}
      </div>}
    </dialog>
  </div>
}
