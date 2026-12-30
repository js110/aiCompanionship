const { request } = require('../../utils/api')

Page({
  data: { personaId: '', notes: [], text: '', error: '' },
  onLoad({ persona_id }) { this.setData({ personaId: persona_id || '' }); this.reload() },
  reload() {
    request('/api/persona/' + encodeURIComponent(this.data.personaId) + '/notes')
      .then(notes => this.setData({ notes, error: '' }))
      .catch(err => this.setData({ error: err.message }))
  },
  onText(e) { this.setData({ text: e.detail.value }) },
  add() {
    if (!this.data.text.trim()) return
    request('/api/persona/' + encodeURIComponent(this.data.personaId) + '/notes',
      'POST', { text: this.data.text.trim(), kind: 'fact' }).then(() => {
      this.setData({ text: '' }); this.reload()
    }).catch(err => this.setData({ error: err.message }))
  },
  remove(e) {
    wx.showModal({ title: '删除记忆？', success: res => {
      if (!res.confirm) return
      request('/api/persona/' + encodeURIComponent(this.data.personaId) + '/notes/' +
        encodeURIComponent(e.currentTarget.dataset.id), 'DELETE')
        .then(() => this.reload()).catch(err => this.setData({ error: err.message }))
    } })
  },
})
