import { Capacitor } from '@capacitor/core'
import { useEffect, useState } from 'react'
import { api, failure, serverUrl, setServerUrl, setToken } from '../lib/api'
import { syncDeviceReminders } from '../lib/reminder'
import type { PersonaSkill } from '../types'

interface Props {
  profile: PersonaSkill
  session: string
  onRestore: () => void
}

export default function PrivateTools({ profile, session, onRestore }: Props) {
  const [server, setServer] = useState(serverUrl())
  const [password, setPassword] = useState('')
  const [target, setTarget] = useState('')
  const [corpus, setCorpus] = useState('')
  const [due, setDue] = useState('')
  const [title, setTitle] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [sessions, setSessions] = useState<Array<{ session_id: string; message_count: number; updated_at: string }>>([])

  useEffect(() => { void api.sessions(profile.id).then(setSessions).catch(() => {}) }, [profile.id])

  async function run(operation: () => Promise<void>) {
    setBusy(true)
    setNotice('')
    try { await operation() } catch (err) { setNotice(failure(err)) } finally { setBusy(false) }
  }

  return <fieldset className="settings" disabled={busy}>
    <h3>私有服务</h3>
    <label>后端地址<input value={server} onChange={e => setServer(e.target.value)} placeholder="https://your-private-domain.example"/></label>
    <button className="secondary" onClick={() => void run(async () => {
      setServerUrl(server)
      setToken('')
      location.reload()
    })}>切换服务并重新登录</button>
    <p className="hint">同一后端保管伴侣档案和聊天记录。只连接你信任的 HTTPS 服务。</p>

    <h3>对话</h3>
    {sessions.map(item => <button key={item.session_id} className="secondary"
      disabled={item.session_id === session} onClick={() => void run(async () => {
        await api.updatePersona(profile.id, { active_session_id: item.session_id })
        location.reload()
      })}>
      {item.session_id === session ? '当前对话' : new Date(item.updated_at).toLocaleString()} · {item.message_count} 条消息
    </button>)}

    <h3>记忆整理</h3>
    <p className="hint">经你确认后，才会把当前对话的用户消息发给已配置的对话模型，以生成可编辑的记忆。</p>
    <button className="secondary" onClick={() => void run(async () => {
      const result = await api.consolidate(profile.id, session)
      setNotice('新增 ' + result.saved_notes.length + ' 条记忆，可在记忆册修改或删除。')
    })}>整理这段对话</button>

    <h3>说话范例</h3>
    <label>读取文本文件或录音<input type="file" accept=".txt,audio/*" onChange={event => {
      const file = event.target.files?.[0]
      if (!file) return
      void run(async () => {
        if (file.type.startsWith('audio/')) {
          if (!confirm('将获授权的录音发给语音服务转写？')) return
          const { text } = await api.stt(file)
          setCorpus(old => old + '\n' + target + '：' + text)
        } else setCorpus(await file.text())
      })
    }}/></label>
    <p className="hint">仅导入本人或获授权的记录。每行填写「说话人: 内容」，指定要学习的说话人；匹配的原文范例会随文字聊天发送给模型。</p>
    <label>目标说话人<input value={target} onChange={e => setTarget(e.target.value)} placeholder="例如：阿禾"/></label>
    <label>对话文本<textarea rows={5} value={corpus} onChange={e => setCorpus(e.target.value)} placeholder={'我: 今天有点累\n阿禾: 先歇一会，我听你说。'}/></label>
    <button className="secondary" onClick={() => void run(async () => {
      const result = await api.importCorpus(profile.id, corpus, target)
      setNotice('已导入 ' + result.imported + ' 条范例。')
    })}>导入表达范例</button>

    <h3>主动问候</h3>
    <p className="hint">设定提醒时间；在打开网页或 App 时显示。App 可授权本地通知。</p>
    <label>标题<input value={title} onChange={e => setTitle(e.target.value)}/></label>
    <label>时间<input type="datetime-local" value={due} onChange={e => setDue(e.target.value)}/></label>
    <button className="secondary" onClick={() => void run(async () => {
      if (!title || !due) throw new Error('请填写标题和时间')
      await api.addReminder(profile.id, title, title, new Date(due).toISOString())
      await syncDeviceReminders(true).catch(() => {})
      setNotice('提醒已保存')
    })}>保存提醒</button>

    {!Capacitor.isNativePlatform() && <>
    <h3>加密备份</h3>
    <p className="hint">备份包含伴侣档案、聊天、记忆与已存本地参考音色；云服务商的音色需另行保管。忘记密码无法解密。</p>
    <label>备份密码（至少 12 字符）<input type="password" minLength={12} value={password} onChange={e => setPassword(e.target.value)}/></label>
    <button className="secondary" disabled={password.length < 12} onClick={() => void run(async () => {
      const { archive } = await api.exportBackup(password)
      const blob = new Blob([archive], { type: 'application/octet-stream' })
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = 'xiaoban-' + new Date().toISOString().slice(0, 10) + '.backup'
      link.click()
      setTimeout(() => URL.revokeObjectURL(url), 5000)
      setNotice('加密备份已下载。请另存到你信任的离线位置。')
    })}>下载加密备份</button>
    <label>从备份恢复<input type="file" accept=".backup" disabled={password.length < 12} onChange={e => {
      const file = e.target.files?.[0]
      e.target.value = ''
      if (!file || password.length < 12 || !confirm('确定以备份内容覆盖当前服务上的档案、记忆、聊天、提醒及本地音色？请先导出当前备份。')) return
      void run(async () => {
        await api.importBackup(password, await file.text())
        onRestore()
      })
    }}/></label>
    </>}
    {notice && <p role="status" className="notice">{notice}</p>}
  </fieldset>
}
