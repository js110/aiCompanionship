App({
  globalData: { apiUrl: '', token: '' },
  onLaunch() {
    this.globalData.apiUrl = wx.getStorageSync('server') || ''
    this.globalData.token = wx.getStorageSync('token') || ''
  },
})
