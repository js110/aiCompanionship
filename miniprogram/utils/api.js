function config() {
  const app = getApp()
  if (!app.globalData.apiUrl) throw new Error('请先在设置中填写 HTTPS 服务地址')
  return app.globalData
}

function request(path, method = 'GET', data = {}) {
  let cfg
  try { cfg = config() } catch (err) { return Promise.reject(err) }
  return new Promise((resolve, reject) => {
    wx.request({
      url: cfg.apiUrl + path,
      method,
      data,
      header: { Authorization: 'Bearer ' + cfg.token },
      success(res) {
        if (res.statusCode >= 200 && res.statusCode < 300) resolve(res.data)
        else reject(new Error(typeof res.data.detail === 'string' ? res.data.detail : '请求失败：' + res.statusCode))
      },
      fail(err) { reject(new Error(err.errMsg || '无法连接私有服务')) },
    })
  })
}

function uploadAudio(filePath) {
  let cfg
  try { cfg = config() } catch (err) { return Promise.reject(err) }
  return new Promise((resolve, reject) => {
    wx.uploadFile({
      url: cfg.apiUrl + '/api/stt',
      filePath,
      name: 'file',
      header: { Authorization: 'Bearer ' + cfg.token },
      success(res) {
        let data = {}
        try { data = JSON.parse(res.data) } catch (_) { /* incomplete server reply */ }
        if (res.statusCode === 200) resolve(data)
        else reject(new Error(data.detail || '语音转写失败，请检查 MiMo 配置'))
      },
      fail(err) { reject(new Error(err.errMsg || '语音上传失败')) },
    })
  })
}

module.exports = { request, uploadAudio }
