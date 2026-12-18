import { useEffect, useRef, useState } from 'react'
import { AudioLines, Upload } from 'lucide-react'
import { api, failure } from '../lib/api'
import type { CloneResult } from '../types'

interface Props {
  id: string
  valid: boolean
  onId: (value: string) => void
  onBusy: (busy: boolean) => void
  blockSave: (block: boolean) => void
}

export default function CloneSetup({ id, valid, onId, onBusy, blockSave }: Props) {
  const [training, setTraining] = useState(false)
  const [sample, setSample] = useState<File>()
  const [sampleUrl, setSampleUrl] = useState('')
  const [authorized, setAuthorized] = useState(false)
  const [confirmed, setConfirmed] = useState(false)
  const [state, setState] = useState<'checking' | 'sending'>()
  const [result, setResult] = useState<CloneResult>()
  const [error, setError] = useState('')
  const file = useRef<HTMLInputElement>(null)
  const output = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (result || error) output.current?.scrollIntoView({ block: 'nearest' })
  }, [result, error])

  useEffect(() => {
    if (!sample) return
    const url = URL.createObjectURL(sample)
    setSampleUrl(url)
    return () => URL.revokeObjectURL(url)
  }, [sample])

  function reset() {
    setSample(undefined)
    setAuthorized(false)
    setConfirmed(false)
    setResult(undefined)
    setError('')
    if (file.current) file.current.value = ''
  }

  async function submit(train: boolean) {
    if (!valid || state || (train && (!sample || !authorized || !confirmed))) return
    setError('')
    setResult(undefined)
    setState(train ? 'sending' : 'checking')
    onBusy(true)
    blockSave(true)
    try {
      const info = train && sample
        ? await api.registerDoubao(id, sample, authorized, confirmed)
        : await api.checkDoubao(id)
      setResult(info)
      if (train || info.ready) {
        setTraining(false)
        setSample(undefined)
      }
      blockSave(!info.ready)
    } catch (e) { setError(failure(e)) }
    finally {
      setAuthorized(false)
      setConfirmed(false)
      setState(undefined)
      onBusy(false)
    }
  }

  return <div className="clone-setup well">
    <div>
      <label>豆包 3.0 复刻音色 ID
        <input value={id} maxLength={128} autoComplete="off" placeholder="请填写音色 ID，切勿填写密钥"
          onChange={e => { reset(); onId(e.target.value.trim()); blockSave(training) }}/>
      </label>
      <p className="hint">需要火山引擎已开通的音色槽位。已有训练好的音色可以直接绑定。</p>
    </div>
    <div className="clone-actions">
      <button className="secondary" disabled={!valid} onClick={() => void submit(false)}>查询状态</button>
      <button className="quiet" aria-expanded={training} onClick={() => {
        reset()
        setTraining(!training)
        blockSave(!training)
      }}>{training ? '取消上传' : '用录音复刻'}</button>
    </div>
    {training && <>
      <div>
        <label>用于云端复刻的录音
          <input type="file" ref={file} accept="audio/*" onChange={e => {
            const f = e.target.files?.[0]
            setResult(undefined)
            setError('')
            setAuthorized(false)
            setConfirmed(false)
            setSample(undefined)
            if (!f) return
            if (f.size > 10000000) { setError('录音超过 10 MB。'); return }
            setSample(f)
          }}/>
        </label>
        <p className="hint">10–60 秒，中文单人清晰录音，最大 10 MB。选好后可以先在本机听一遍。</p>
        {sample && <audio controls className="mt-3 w-full" aria-label="原始录音" src={sampleUrl || undefined}/>}
      </div>
      <label className="check"><input type="checkbox" checked={authorized} onChange={e => setAuthorized(e.target.checked)}/>
        这是我本人的声音，或我已获得用于云端复刻及 AI 通话的授权。
      </label>
      <label className="check"><input type="checkbox" checked={confirmed} onChange={e => setConfirmed(e.target.checked)}/>
        同意将录音上传至豆包。我了解训练会消耗次数，可能产生费用并覆盖此 ID 的旧音色，影响所有使用它的伴侣。
      </label>
      <button className="primary full" disabled={!sample || !authorized || !confirmed || !valid || result?.remaining === 0}
        onClick={() => void submit(true)}><Upload/>上传并训练此音色</button>
    </>}
    {state && <p role="status" className="hint">{state === 'sending' ? '录音正在提交，请勿重复训练。' : '正在查询音色…'}</p>}
    {error && <div ref={output} className="notice" role="alert">{error}</div>}
    {result && <div ref={output} role="status">
      <h3 className="row"><AudioLines size={17}/>{result.ready ? '豆包 3.0 音色已就绪' : '尚未确认 3.0 音色可用'}</h3>
      {result.remaining !== null && <p className="hint">剩余训练次数 {result.remaining}</p>}
      {result.demo_url && <audio controls preload="none" className="mt-3 w-full" aria-label="复刻音色试听" src={result.demo_url}/>}
      <p className="hint">{!result.ready ? '请核对音色 ID 和权限，稍后再查询。' :
        (result.demo_url ? '试听链接有效期约一小时。' : '服务未提供可播放的试听链接。') +
        '确认后点下方“保存并使用”。首次使用后付费音色可能产生槽位费。'}</p>
    </div>}
  </div>
}
