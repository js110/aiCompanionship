const { request } = require('../../utils/api')

Page({
  data: { items: [], error: '' },
  onShow() { this.reload() },
  reload() { request('/api/reminders').then(items => this.setData({ items, error: '' }))
    .catch(err => this.setData({ error: err.message })) },
  dismiss(e) { request('/api/reminders/' + encodeURIComponent(e.currentTarget.dataset.id) + '/dismiss', 'POST')
    .then(() => this.reload()).catch(err => this.setData({ error: err.message })) },
})
