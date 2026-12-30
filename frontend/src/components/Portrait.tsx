import { useMemo, useRef, useState } from 'react'
import { Camera } from 'lucide-react'
import { illustrations, portraitFor, readPortrait } from '../lib/portrait'
import type { PersonaSkill } from '../types'

function Picture({ value }: { value: string }) {
  if (value.startsWith('data:')) return <img className="portrait" alt="" src={value}/>
  const index = Number(value)
  return <span aria-hidden="true" className="portrait illustration"
    style={{ backgroundPosition: (index % 3) * 50 + '% ' + Math.floor(index / 3) * 100 + '%' }}/>
}

export default function Portrait({ profile }: { profile: PersonaSkill }) {
  const value = useMemo(() => portraitFor(profile.id, profile.avatar), [profile])
  return <Picture value={value}/>
}

interface PickerProps {
  value: string
  onChange: (value: string) => void
  onReading: (reading: boolean) => void
}

export function PortraitPicker({ value, onChange, onReading }: PickerProps) {
  const input = useRef<HTMLInputElement>(null)
  const [error, setError] = useState('')
  async function choose(file?: File) {
    if (!file) return
    onReading(true)
    setError('')
    try { onChange(await readPortrait(file)) }
    catch (e) { setError((e as Error).message) }
    finally { onReading(false) }
  }

  return <div className="portrait-picker">
    <div className="row">
      <Picture value={value}/>
      <div>
        <button className="secondary" onClick={() => input.current?.click()}><Camera size={16}/>选择照片</button>
        <input ref={input} aria-label="选择头像文件" hidden type="file" accept="image/jpeg,image/png,image/webp"
          onChange={e => { void choose(e.target.files?.[0]); e.target.value = '' }}/>
        <p className="hint">照片居中裁剪，保存在你的私有服务，供设备间同步。</p>
      </div>
    </div>
    <div className="portrait-list" role="group" aria-label="插画头像">
      {illustrations.map((name, i) => <button key={name} aria-label={name} title={name}
        aria-pressed={value === String(i)} onClick={() => { setError(''); onChange(String(i)) }}>
        <Picture value={String(i)}/>
      </button>)}
    </div>
    {error && <p className="notice" role="alert">{error}</p>}
  </div>
}
