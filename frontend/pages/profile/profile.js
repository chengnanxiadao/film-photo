/**
 * 个人中心页
 */
import { clearAuth, getUserInfo, isLoggedIn } from '../../utils/request'

Page({
  data: {
    userInfo: null,
  },

  onShow() {
    this.setData({
      userInfo: getUserInfo(),
    })
  },

  goLogin() {
    wx.navigateTo({ url: '/pages/login/login' })
  },

  goGallery() {
    wx.navigateTo({ url: '/pages/gallery/gallery' })
  },

  editProfile() {
    wx.showToast({ title: '功能开发中', icon: 'none' })
  },

  clearCache() {
    wx.showModal({
      title: '提示',
      content: '确定清除缓存？',
      success: (res) => {
        if (res.confirm) {
          wx.clearStorage()
          this.setData({ userInfo: null })
          wx.showToast({ title: '已清除', icon: 'success' })
        }
      },
    })
  },

  handleLogout() {
    wx.showModal({
      title: '确认退出',
      content: '确定要退出登录吗？',
      success: (res) => {
        if (res.confirm) {
          clearAuth()
          getApp().globalData.isLoggedIn = false
          getApp().globalData.userInfo = null
          this.setData({ userInfo: null })
          wx.showToast({ title: '已退出', icon: 'success' })
        }
      },
    })
  },
})
