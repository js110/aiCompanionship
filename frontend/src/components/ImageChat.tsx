import { useEffect, useRef, useState } from 'react'
import { ImageIcon, Send, X, Loader2 } from 'lucide-react'
import { api, failure } from '../lib/api'

interface ImageChatProps {
  conversationId: string
  personaId: string
  onSent: () => void
  onBack: () => void
}

export default function ImageChat({ conversationId, personaId, onSent, onBack }: ImageChatProps) {
  const [file, setFile] = useState<File>()
  const [preview, setPreview] = useState('')
  const [prompt, setPrompt] = useState('请描述这张图片，并和我聊聊它')
  const [reply, setReply] = useState('')
  const [isSending, setSending] = useState(false)
  const [error, setError] = useState('')
  const input = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (!file) return
    const url = URL.createObjectURL(file)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [file])

  function pick(next?: File) {
    setError('')
    setReply('')
    setPreview('')
    if (next && !['image/jpeg', 'image/png', 'image/webp', 'image/gif'].includes(next.type)) {
      return setError('请选择 JPG、PNG、WebP 或 GIF 格式的图片。')
    }
    if (next && next.size > 8 * 1024 * 1024) return setError('图片不能超过 8 MB。')
    setFile(next)
  }

  async function send() {
    if (!file || isSending) return
    setSending(true)
    setError('')
    setReply('')
    try {
      const result = await api.visionChat(file, prompt, conversationId, personaId)
      onSent()
      setReply(result.reply)
    } catch (e) { setError(failure(e)) }
    finally { setSending(false) }
  }

  return <fieldset className="settings" disabled={isSending}>
    <p className="hint">发送后，图片和问题会交给看图模型。对话文字会保存在当前聊天中。</p>
    {file && preview ? <div className="well">
      <img src={preview} alt="待发送的图片" className="w-full max-h-60 object-contain rounded-lg"/>
      <div className="row"><small className="truncate">{file.name}</small>
        <button className="icon ml-auto" aria-label="移除图片" onClick={() => pick()}><X/></button>
      </div>
    </div> : <button className="well flex flex-col items-center gap-2 py-8" onClick={() => input.current?.click()}>
      <ImageIcon/>选择图片<small>JPG / PNG / WebP / GIF，最大 8 MB</small>
    </button>}
    <input ref={input} type="file" hidden aria-label="选择聊天图片" accept="image/jpeg,image/png,image/webp,image/gif"
      onChange={e => { pick(e.target.files?.[0]); e.target.value = '' }}/>
    <label>想一起聊什么？<textarea rows={3} value={prompt} onChange={e => setPrompt(e.target.value)}/></label>
    {reply && <p className="well whitespace-pre-wrap break-words" role="status">{reply}</p>}
    {error && <p role="alert" className="notice">{error}</p>}
    <button className="primary full" disabled={!file} onClick={() => void send()}>
      {isSending ? <><Loader2 className="animate-spin"/>看图中…</> : <><Send/>发送图片</>}
    </button>
    {reply && <button className="secondary full" onClick={onBack}>回到聊天</button>}
  </fieldset>
}
