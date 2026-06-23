/**
 * 网络请求封装
 * - 自动携带 JWT token
 * - 统一错误处理
 */

import config from '../config'

// Token 存储 key
const TOKEN_KEY = 'access_token'
const USER_KEY = 'user_info'

/**
 * 保存登录态
 */
export function saveAuth(token, userInfo) {
  wx.setStorageSync(TOKEN_KEY, token)
  wx.setStorageSync(USER_KEY, userInfo)
}

/**
 * 清除登录态
 */
export function clearAuth() {
  wx.removeStorageSync(TOKEN_KEY)
  wx.removeStorageSync(USER_KEY)
}

/**
 * 获取 token
 */
export function getToken() {
  return wx.getStorageSync(TOKEN_KEY) || null
}

/**
 * 获取用户信息
 */
export function getUserInfo() {
  return wx.getStorageSync(USER_KEY) || null
}

/**
 * 检查是否已登录
 */
export function isLoggedIn() {
  return !!getToken()
}

/**
 * 基础请求
 */
function request({ url, method = 'GET', data = {}, needAuth = true }) {
  return new Promise((resolve, reject) => {
    const header = { 'Content-Type': 'application/json' }

    // 自动携带 token
    if (needAuth) {
      const token = getToken()
      if (token) {
        header['Authorization'] = `Bearer ${token}`
      }
    }

    wx.request({
      url: `${config.apiBase}${url}`,
      method,
      data,
      header,
      timeout: config.requestTimeout,
      success(res) {
        // 401 → 登录过期，跳转登录页
        if (res.statusCode === 401) {
          clearAuth()
          wx.redirectTo({ url: '/pages/login/login' })
          reject(new Error('登录已过期'))
          return
        }
        // 2xx → 成功
        if (res.statusCode >= 200 && res.statusCode < 300) {
          resolve(res.data)
        } else {
          reject({ code: res.statusCode, msg: res.data?.detail || '请求失败' })
        }
      },
      fail(err) {
        reject({ code: -1, msg: '网络异常，请检查网络连接' })
      },
    })
  })
}

// === 快捷方法 ===

export const get = (url, data, needAuth = true) =>
  request({ url, data, needAuth })

export const post = (url, data, needAuth = true) =>
  request({ url, method: 'POST', data, needAuth })

export const put = (url, data, needAuth = true) =>
  request({ url, method: 'PUT', data, needAuth })

export const del = (url, data, needAuth = true) =>
  request({ url, method: 'DELETE', data, needAuth })
