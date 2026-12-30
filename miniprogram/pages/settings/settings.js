const { request } = require('../../utils/api')

Page({
  data: { server: '', token: '', error: '' },
  onLoad() {
    this.setData({ server: wx.getStorageSync('server') || '' })
  },
  save() {
    const server = this.data.server.trim().replace(/\/+$/, '')
    if (!/^https:\/\/[^/]+$/.test(server)) {
      this.setData({ error: '微信小程序需要已备案、已配置业务域名的 HTTPS 服务' })
      return
    }
    const oldServer = wx.getStorageSync('server')
    wx.setStorageSync('server', server)
    if (this.data.token) wx.setStorageSync('token', this.data.token.trim())
    else if (oldServer !== server) wx.removeStorageSync('token')
    const app = getApp()
    app.globalData.apiUrl = server
    app.globalData.token = wx.getStorageSync('token') || ''
    request('/api/persona').then(() => {
      this.setData({ error: '', token: '' })
      wx.showToast({ title: '已连接', icon: 'success' })
      wx.navigateBack()
    }).catch(err => this.setData({ error: err.message }))
  },
  onServer(e) { this.setData({ server: e.detail.value }) },
  onToken(e) { this.setData({ token: e.detail.value }) },
})
