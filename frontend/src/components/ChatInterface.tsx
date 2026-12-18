import { useEffect, useRef, useState } from 'react'
import { ArrowUp, BookmarkPlus, ImageIcon, Loader2, Mic, Square, Volume2, VolumeX, AudioLines, Coffee, MessageCircle, Sun } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { Message, PersonaSkill } from '../types'
import Portrait from './Portrait'

interface Props {
  profile: PersonaSkill
  messages: Message[]
  story?: { text: string }
  busy: boolean
  voice: boolean
  onVoice: () => void
  onCall: () => void
  onImage: () => void
  onSettings: () => void
  onSound: () => void
  onSend: (text: string) => void
  onNote: (text: string) => void
  onPlay: (url: string) => void
  playing: boolean
  stop: () => void
  notice: string
  dismiss: () => void
}

export default function ChatInterface(props: Props) {
  const { profile, messages, busy, voice, playing, notice, story } = props
  const [input, setInput] = useState('')
  const end = useRef<HTMLDivElement>(null)
  const field = useRef<HTMLTextAreaElement>(null)
  const memorial = profile.mode === 'memorial'
  const suggestions = memorial ? ['我今天很想念家人', '一起回忆一顿家常饭', '我想写一封信']
      : profile.mode === 'idol' ? ['陪我聊聊喜欢的歌', '给我一点上台的勇气', '一起想象一场演唱会']
        : ['今天有点累', '和你分享一件开心事', '陪我随便聊聊']
  const symbols = [Coffee, Sun, MessageCircle]
  useEffect(() => {
    if (!story) return
    setInput(old => (old ? old + '\n' : '') + '我想聊聊这段往事。' + story.text)
    const frame = requestAnimationFrame(() => field.current?.focus())
    return () => cancelAnimationFrame(frame)
  }, [story])
  useEffect(() => { end.current?.scrollIntoView({ block: 'nearest' }) }, [messages, busy])
  useEffect(() => {
    if (!field.current) return
    field.current.style.height = 'auto'
    field.current.style.height = Math.min(field.current.scrollHeight, 130) + 'px'
  }, [input])

  function submit() {
    if (busy || !input.trim() || input.length > 20000) return
    props.onSend(input.trim())
    setInput('')
  }
  return <>
    <div className="thread">
      {!messages.length && !busy && <section className="welcome">
        <button className="hero-portrait" aria-label="更换头像与设定" onClick={props.onSettings}>
          <Portrait profile={profile}/>
        </button>
        <h1>{memorial ? '今天，想起了什么？' : '今天过得怎么样？'}</h1>
        <p>{memorial ? '慢慢讲，我陪你一起回忆。' : '我在听，从你想说的那一句开始。'}</p>
        <div className="suggestions">{suggestions.map((text, index) => {
          const Icon = symbols[index]
          return <button key={text} onClick={() => { setInput(text); field.current?.focus() }}>
            <Icon size={15}/>{text}
          </button>
        })}</div>
      </section>}
      <div className="turns">
        {messages.map(m => <article key={m.id} className={'turn message-animation ' + m.role}>
          {m.role === 'assistant' && <Portrait profile={profile}/>}
          <div className="min-w-0">
            <div className="bubble">
              <ReactMarkdown remarkPlugins={[remarkGfm]} disallowedElements={['img']}>{m.content}</ReactMarkdown>
            </div>
            <div className="meta">
              {m.timestamp.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })}
              {m.audioUrl && <button onClick={() => props.onPlay(m.audioUrl!)}><Volume2/>播放</button>}
              {m.role === 'user' && <button disabled={busy} onClick={() => props.onNote(m.content)}><BookmarkPlus/>记下来</button>}
            </div>
          </div>
        </article>)}
        {busy && <div className="waiting"><Loader2 className="animate-spin" size={16}/>正在回应…</div>}
        <div ref={end}/>
      </div>
    </div>
    <div className="dock">
      {notice && <div role="status" className="notice">{notice}<button onClick={props.dismiss} aria-label="关闭提示">×</button></div>}
      {input.length > 20000 && <p className="notice" role="alert">草稿超过 20000 字，请精简后发送。</p>}
      <div className="composer">
        <textarea ref={field} rows={1} value={input} maxLength={20000} onChange={e => setInput(e.target.value)}
          aria-label="消息" placeholder="想说点什么…"
          onKeyDown={e => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault()
              submit()
            }
          }}/>
        <div className="tools">
          <button className="icon" title="看图聊天" onClick={props.onImage} disabled={busy}><ImageIcon/></button>
          <button className="icon" title="实时语音通话" onClick={props.onCall} disabled={busy}>
            <Mic/>
          </button>
          <button className="icon" title="声音与方言" disabled={busy} onClick={props.onSound}><AudioLines/></button>
          <div className="flex-1"/>
          {playing && <button className="quiet" aria-label="停止播放" onClick={props.stop}><Square/><span className="desktop">停止播放</span></button>}
          <button title="自动朗读文字回复" aria-pressed={voice} onClick={props.onVoice} className="quiet">
            {voice ? <Volume2/> : <VolumeX/>}朗读回复
          </button>
          <button className="send" aria-label="发送" disabled={busy || !input.trim() || input.length > 20000} onClick={submit}><ArrowUp size={21}/></button>
        </div>
      </div>
      <div className="disclosure">内容由 AI 生成{memorial ? ' · 以你的回忆为依据，无法与逝者本人通话' : profile.mode === 'idol' ? ' · 虚构互动，非艺人本人' : ' · 请勿输入敏感信息'}</div>
    </div>
  </>
}
