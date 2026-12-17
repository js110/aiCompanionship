import { useEffect, useRef, useState } from 'react'
import { Play, Trash2 } from 'lucide-react'
import { api, audioSrc, failure } from '../lib/api'
import type { Clone, Dialect, PersonaSkill } from '../types'

interface Props {
  profile: PersonaSkill
  dialects: Dialect[]
  onSave: (profile: PersonaSkill) => void
  onRefresh: () => void
}

export default function VoiceSettings({ profile, dialects, onSave, onRefresh }: Props) {
  const [voice, setVoice] = useState(profile.voice_id ?? '')
  const [dialect, setDialect] = useState(profile.dialect)
  const [voices, setVoices] = useState<Clone[]>([])
  const [status, setStatus] = useState<Awaited<ReturnType<typeof api.localVoiceStatus>>>()
  const [name, setName] = useState('')
  const [sample, setSample] = useState<File>()
  const [transcript, setTranscript] = useState('')
  const [authorized, setAuthorized] = useState(false)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const audio = useRef<HTMLAudioElement>(null)
  const file = useRef<HTMLInputElement>(null)
  const example = dialects.find(d => d.id === dialect)?.example ?? ''

  useEffect(() => {
    api.localVoiceStatus().then(setStatus).catch(e => setNotice(failure(e)))
    api.clones().then(setVoices).catch(e => setNotice(failure(e)))
  }, [])

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setNotice('')
    audio.current?.pause()
    try { await action() } catch (e) { setNotice(failure(e)) } finally { setBusy(false) }
  }

  return <fieldset className="settings" disabled={busy}>
    <label>聊天和朗读方言<select value={dialect} onChange={e => { setDialect(e.target.value); audio.current?.pause() }}>
      {dialects.map(d => <option value={d.id} key={d.id}>{d.name}</option>)}
    </select></label>
    <label>回复音色<select value={voice} onChange={e => { setVoice(e.target.value); audio.current?.pause() }}>
      <option value="">MiMo · 云端默认声</option>
      <option value="voxcpm_design">VoxCPM2 · 本地生成声</option>
      {voices.map(v => <option key={v.clone_id} value={'voxcpm_' + v.clone_id} disabled={!v.authorized || !v.audio_exists}>
        {v.name} · 本地参考{!v.authorized || !v.audio_exists ? '（请重新导入）' : ''}
      </option>)}
      {profile.voice_id?.startsWith('noiz_') && <option value={profile.voice_id}>Noiz · 云端音色</option>}
    </select></label>
    <div className="well">
      <p>{example}</p>
      <p className="hint">{voice.startsWith('voxcpm_') ? '本地合成。首次使用需加载模型。' : '合成时会向云端服务发送回复文字，方言效果取决于服务。'}</p>
      <div className="row">
        <button className="secondary" onClick={() => void run(async () => {
          const result = await api.textToSpeech({ text: example, voice_id: voice || null, dialect })
          if (audio.current) {
            audio.current.src = audioSrc(result.audio_url)
            await audio.current.play()
          }
        })}><Play size={14}/>试听</button>
        <button className="primary ml-auto" onClick={() => void run(async () =>
          onSave(await api.updatePersona(profile.id, { dialect, voice_id: voice || null }))
        )}>保存并使用</button>
      </div>
      <audio ref={audio} controls className="w-full mt-3" />
    </div>
    {(notice || busy) && <p role="status" className="notice">{busy ? '正在处理，请稍候…' : notice}</p>}
    <div>
      <h3>导入本地音色</h3>
      <p className="hint">{status ? (status.ready ? status.model_id + ' · ' + status.device + ' · 以试听为准' : '本机尚未安装 VoxCPM2 或 PyTorch，可先保存样本。') : '正在检查语音引擎…'}</p>
      <p className="hint">选择一段 3–30 秒的单人清晰录音，建议使用目标方言，最大 8 MB。样本仅保存到后端主机。</p>
    </div>
    <label>参考录音<input type="file" ref={file} accept="audio/*" onChange={e => {
      const f = e.target.files?.[0]
      setAuthorized(false)
      setNotice('')
      setSample(undefined)
      if (!f) return
      if (f.size > 8000000) { setNotice('录音超过 8 MB'); return }
      setSample(f)
      setName(f.name.replace(/\.[^.]+$/, '').slice(0, 100))
    }}/></label>
    {sample && <>
      <label>音色名称<input value={name} maxLength={100} onChange={e => setName(e.target.value)}/></label>
      <label>逐字转写（可选，仅用于普通话续读）<textarea rows={2} value={transcript} maxLength={2000} onChange={e => setTranscript(e.target.value)}/></label>
      <label className="check"><input type="checkbox" checked={authorized} onChange={e => setAuthorized(e.target.checked)}/>录音为我本人，或我已获得用于 AI 语音合成的授权。</label>
      <button className="secondary full" disabled={!name.trim() || !authorized} onClick={() => void run(async () => {
        const result = await api.addVoice(sample, name.trim(), transcript, authorized)
        setVoices(await api.clones())
        setVoice(result.voice_id)
        setSample(undefined); setTranscript(''); setAuthorized(false)
        if (file.current) file.current.value = ''
        setNotice('已导入。请试听并保存到当前伴侣。')
      })}>导入并选中</button>
    </>}
    {voices.length > 0 && <div><h3>本机音色库</h3>
      {voices.map(v => <div key={v.clone_id} className="row note">
        <span className="truncate">{v.name}</span>
        <button className="icon ml-auto" aria-label={'删除音色 ' + v.name} onClick={() => {
          if (confirm('删除本机参考录音和对应的合成缓存？所有使用此音色的伴侣将改用本地生成声。')) void run(async () => {
            await api.removeVoice(v.clone_id)
            if (voice === 'voxcpm_' + v.clone_id) setVoice('voxcpm_design')
            setVoices(await api.clones())
            onRefresh()
          })
        }}><Trash2/></button>
      </div>)}
    </div>}
  </fieldset>
}
