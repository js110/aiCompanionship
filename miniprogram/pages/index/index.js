const { request, uploadAudio } = require('../../utils/api')
const recorder = wx.getRecorderManager()

Page({
  data: {
    profiles: [], personaId: '', activeName: '', session: '', messages: [], input: '',
    busy: false, error: '', recording: false,
  },
  onShow() {
    const server = getApp().globalData.apiUrl
    if (this.server !== server) {
      this.server = server
      this.setData({ profiles: [], personaId: '', session: '', messages: [], input: '', activeName: '' })
    }
    if (!this.data.busy) this.load()
  },
  onHide() { this.recordStop() },
  load() {
    if (!getApp().globalData.apiUrl) {
      this.setData({ error: '请先设置私有服务器地址与密钥' })
      return
    }
    request('/api/persona').then(({ personas }) => {
      const profile = personas.find(p => p.is_active) || personas[0]
      if (!profile) throw new Error('尚无伴侣，请先在网页版创建')
      const session = profile.active_session_id
      if (!session) throw new Error('请升级私有服务器')
      if (session !== this.data.session || profile.id !== this.data.personaId) {
        this.setData({ messages: [], input: '' })
      }
      this.setData({ profiles: personas, personaId: profile.id, activeName: profile.name, session, error: '' })
      this.refresh()
    }).catch(err => this.setData({ error: err.message }))
  },
  refresh() {
    if (!this.data.session) return
    const session = this.data.session
    const persona = this.data.personaId
    const revision = this.revision
    request('/api/memories/' + encodeURIComponent(this.data.session) +
      '?persona_id=' + encodeURIComponent(this.data.personaId)).then(({ memories }) => {
      if (session !== this.data.session || persona !== this.data.personaId || revision !== this.revision) return
      this.setData({ messages: memories.reverse().map(m => ({ id: m.id, role: m.role, text: m.content })) })
    }).catch(err => this.setData({ error: err.message }))
  },
  choose(e) {
    const profile = this.data.profiles[Number(e.detail.value)]
    if (!profile) return
    if (this.data.busy || this.data.recording) return
    request('/api/persona/' + encodeURIComponent(profile.id) + '/activate', 'POST')
      .then(() => this.load()).catch(err => this.setData({ error: err.message }))
  },
  onInput(e) { this.setData({ input: e.detail.value }) },
  newChat() {
    const session = 'wx-' + Date.now() + '-' + Math.random().toString(36).slice(2)
    request('/api/persona/' + encodeURIComponent(this.data.personaId),
      'PUT', { active_session_id: session }).then(() => {
      this.setData({ session, messages: [], error: '' })
    }).catch(err => this.setData({ error: err.message }))
  },
  send() {
    const message = this.data.input.trim()
    if (!message || this.data.busy || !this.data.session) return
    this.revision = (this.revision || 0) + 1
    const messages = this.data.messages.concat([{ id: 'local-' + Date.now(), role: 'user', text: message }])
    this.setData({ messages, input: '', busy: true, error: '' })
    request('/api/conversation', 'POST', {
      persona_id: this.data.personaId, conversation_id: this.data.session,
      message, voice_input: false,
    }).then(({ message: text }) => {
      this.setData({ messages: this.data.messages.concat([{ id: 'reply-' + Date.now(), role: 'assistant', text }]) })
    }).catch(err => {
      this.setData({ error: err.message })
      this.refresh()
    }).finally(() => this.setData({ busy: false }))
  },
  onLoad() {
    recorder.onStop(res => {
      this.setData({ recording: false, busy: true })
      uploadAudio(res.tempFilePath).then(({ text }) => this.setData({ input: text || '' }))
        .catch(err => this.setData({ error: err.message }))
        .finally(() => this.setData({ busy: false }))
    })
    recorder.onError(err => this.setData({ recording: false, error: err.errMsg || '录音失败' }))
  },
  recordStart() {
    if (!this.data.session || this.data.busy) return
    recorder.start({ format: 'mp3', duration: 30000, sampleRate: 16000 })
    this.setData({ recording: true })
  },
  recordStop() { if (this.data.recording) recorder.stop() },
  settings() { wx.navigateTo({ url: '/pages/settings/settings' }) },
  notes() { wx.navigateTo({ url: '/pages/notes/notes?persona_id=' + encodeURIComponent(this.data.personaId) }) },
  reminders() { wx.navigateTo({ url: '/pages/reminders/reminders' }) },
})
