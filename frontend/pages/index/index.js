/**
 * 首页
 */
import { get, getUserInfo, isLoggedIn } from '../../utils/request'

Page({
  data: {
    userInfo: null,
    items: [],
  },

  onShow() {
    this.setData({
      userInfo: getUserInfo(),
    })

    if (isLoggedIn()) {
      this.loadItems()
    }
  },

  async loadItems() {
    try {
      const result = await get('/api/v1/items', { page: 1, page_size: 5 })
      this.setData({ items: result.items || [] })
    } catch (err) {
      console.error('加载失败:', err)
    }
  },

  goLogin() {
    wx.navigateTo({ url: '/pages/login/login' })
  },

  goCamera() {
    wx.navigateTo({ url: '/pages/camera/camera' })
  },

  goGallery() {
    wx.navigateTo({ url: '/pages/gallery/gallery' })
  },

  goItems() {
    wx.switchTab({ url: '/pages/items/items' })
  },

  goProfile() {
    wx.navigateTo({ url: '/pages/profile/profile' })
  },
})
