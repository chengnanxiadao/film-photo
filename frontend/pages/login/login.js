/**
 * 登录页
 */
import { post, saveAuth } from '../../utils/request'

Page({
  data: {
    loading: false,
  },

  async handleLogin() {
    this.setData({ loading: true })

    try {
      // 1. 获取微信 code
      const { code } = await wx.login()

      // 2. 用 code 换 token
      const result = await post('/api/v1/auth/wx-login', { code }, false)

      // 3. 保存登录态
      saveAuth(result.access_token, result.user)

      // 4. 更新全局状态
      getApp().globalData.isLoggedIn = true
      getApp().globalData.userInfo = result.user

      // 5. 跳转到首页
      wx.showToast({ title: '登录成功', icon: 'success' })
      setTimeout(() => {
        wx.switchTab({ url: '/pages/index/index' })
      }, 1000)

    } catch (err) {
      console.error('登录失败:', err)
      wx.showToast({ title: err.msg || '登录失败', icon: 'none' })
    } finally {
      this.setData({ loading: false })
    }
  },
})
