/**
 * 小程序入口
 */
import { isLoggedIn } from './utils/request'

App({
  globalData: {
    userInfo: null,
    isLoggedIn: false,
  },

  onLaunch() {
    // 检查登录态
    this.globalData.isLoggedIn = isLoggedIn()

    // 获取系统信息
    const sysInfo = wx.getSystemInfoSync()
    this.globalData.systemInfo = sysInfo
  },
})
