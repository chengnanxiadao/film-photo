/**
 * 胶片相机页面
 * 实时取景 → 选择胶片风格 → 拍照 → 后端处理 → 预览/保存
 */
import { post, get, isLoggedIn } from '../../utils/request'
import config from '../../config'

const STYLE_LIST = [
  { name: 'portra',    label: 'Portra 400' },
  { name: 'pro400h',   label: 'Pro 400H' },
  { name: 'trix',      label: 'Tri-X 400' },
  { name: 'velvia',    label: 'Velvia 50' },
  { name: 'cinestill', label: 'Cinestill 800T' },
  { name: 'ektar',     label: 'Ektar 100' },
  { name: 'hp5',       label: 'HP5 Plus' },
]

Page({
  data: {
    // 相机
    device: 'back',
    flash: 'auto',
    flashIcon: '⚡',
    resultImage: null,
    processing: false,
    showAdjust: false,

    // 胶片风格
    styles: STYLE_LIST,
    currentStyle: STYLE_LIST[0],
    currentTempFile: null,

    // 手动调整
    adjust: {
      exposure: 0,
      temperature: 0,
      vignette: 50,
    },
  },

  onLoad() {
    if (!isLoggedIn()) {
      wx.navigateTo({ url: '/pages/login/login' })
    }
  },

  // ── 选择胶片风格 ──
  selectStyle(e) {
    const { name, label } = e.currentTarget.dataset
    const style = this.data.styles.find(s => s.name === name)
    this.setData({ currentStyle: style || this.data.styles[0] })
  },

  // ── 切换摄像头 ──
  switchCamera() {
    this.setData({
      device: this.data.device === 'back' ? 'front' : 'back',
    })
  },

  // ── 切换闪光灯 ──
  toggleFlash() {
    const map = {
      'auto': { next: 'on', icon: '⚡' },
      'on':   { next: 'torch', icon: '💡' },
      'torch': { next: 'off', icon: '⚫' },
      'off':  { next: 'auto', icon: '⚡' },
    }
    const { next, icon } = map[this.data.flash] || map['auto']
    this.setData({ flash: next, flashIcon: icon })
  },

  // ── 拍照 ──
  capture() {
    const ctx = wx.createCameraContext()
    this.setData({ processing: true })

    ctx.takePhoto({
      quality: 'high',
      success: (res) => {
        this.processPhoto(res.tempImagePath)
      },
      fail: (err) => {
        this.setData({ processing: false })
        wx.showToast({ title: '拍照失败', icon: 'none' })
        console.error('拍照失败:', err)
      },
    })
  },

  // ── 将照片发送到后端处理 ──
  async processPhoto(tempPath) {
    this.setData({ currentTempFile: tempPath, processing: true })

    try {
      const result = await this._uploadAndProcess(tempPath)
      this.setData({ resultImage: result })
    } catch (err) {
      wx.showToast({ title: '胶片冲印失败', icon: 'none' })
      console.error('处理失败:', err)
    } finally {
      this.setData({ processing: false })
    }
  },

  // ── 上传并处理 ──
  async _uploadAndProcess(filePath) {
    const { currentStyle, adjust } = this.data
    const token = wx.getStorageSync('***')

    return new Promise((resolve, reject) => {
      const data = {
        style: currentStyle.name,
        grain: 'true',
        vignette: 'true',
        letterbox: 'false',
        json_response: 'true',  // 微信端返回 base64 JSON
      }

      if (adjust.exposure !== 0) data.exposure = (adjust.exposure / 10).toString()
      if (adjust.temperature !== 0) data.temperature = adjust.temperature.toString()
      if (adjust.vignette !== 50) data.vignette_adj = adjust.vignette.toString()

      wx.uploadFile({
        url: `${config.apiBase}/api/v1/process/film`,
        filePath: filePath,
        name: 'file',
        formData: data,
        header: {
          'Authorization': `Bearer ${token}`,
        },
        success(res) {
          if (res.statusCode === 200) {
            try {
              const json = JSON.parse(res.data)
              // 保存 base64 图片到本地临时文件
              const fs = wx.getFileSystemManager()
              const tmp = `${wx.env.USER_DATA_PATH}/film_${Date.now()}.jpg`
              const base64 = json.image.split(',')[1]
              fs.writeFileSync(tmp, base64, 'base64')
              resolve(tmp)
            } catch (e) {
              reject(new Error('解析响应失败'))
            }
          } else {
            reject(new Error(`处理失败: ${res.statusCode}`))
          }
        },
        fail(err) {
          reject(err)
        },
      })
    })
  },

  // ── 微调参数后重新处理 ──
  async reprocess() {
    if (!this.data.currentTempFile) {
      wx.showToast({ title: '没有原始照片', icon: 'none' })
      return
    }
    await this.processPhoto(this.data.currentTempFile)
  },

  // ── 微调滑条 ──
  onAdjust(e) {
    const key = e.currentTarget.dataset.key
    const value = e.detail.value
    const adjust = { ...this.data.adjust, [key]: value }
    this.setData({ adjust })
  },

  toggleAdjust() {
    this.setData({ showAdjust: !this.data.showAdjust })
  },

  // ── 重拍 ──
  retake() {
    this.setData({
      resultImage: null,
      currentTempFile: null,
      adjust: { exposure: 0, temperature: 0, vignette: 50 },
      showAdjust: false,
    })
  },

  // ── 保存到相册 ──
  savePhoto() {
    if (!this.data.resultImage) return

    wx.saveImageToPhotosAlbum({
      filePath: this.data.resultImage,
      success: () => {
        wx.showToast({ title: '已保存到相册', icon: 'success' })
      },
      fail: (err) => {
        if (err.errMsg.includes('auth')) {
          wx.showModal({
            title: '需要权限',
            content: '请在设置中开启相册写入权限',
          })
        } else {
          wx.showToast({ title: '保存失败', icon: 'none' })
        }
      },
    })
  },

  // ── 返回 ──
  goBack() {
    if (this.data.resultImage) {
      this.retake()
    } else {
      wx.navigateBack()
    }
  },

  goToAlbums() {
    wx.showToast({ title: '相册功能开发中', icon: 'none' })
  },

  onError(e) {
    console.error('相机错误:', e.detail)
    wx.showToast({ title: '相机启动失败，请检查权限', icon: 'none' })
  },
})
