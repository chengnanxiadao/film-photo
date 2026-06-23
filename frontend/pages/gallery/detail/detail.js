/**
 * 照片详情页
 */
import { get, put, del } from '../../../utils/request'

Page({
  data: {
    photo: null,
    showOriginal: false,
  },

  onLoad(options) {
    if (options.id) {
      this.loadPhoto(options.id)
    }
  },

  async loadPhoto(id) {
    try {
      const photo = await get(`/api/v1/process/photos/${id}`)
      this.setData({ photo })
    } catch (err) {
      wx.showToast({ title: '加载失败', icon: 'none' })
      setTimeout(() => wx.navigateBack(), 1500)
    }
  },

  async toggleFav() {
    const photo = this.data.photo
    try {
      const result = await put(`/api/v1/process/photos/${photo.id}/favorite`)
      this.setData({ 'photo.is_favorite': result.is_favorite })
      wx.showToast({ title: result.is_favorite ? '已收藏' : '已取消收藏', icon: 'success' })
    } catch (err) {
      wx.showToast({ title: '操作失败', icon: 'none' })
    }
  },

  toggleOriginal() {
    this.setData({ showOriginal: !this.data.showOriginal })
  },

  handleDelete() {
    wx.showModal({
      title: '确认删除',
      content: '删除后无法恢复',
      success: async (res) => {
        if (res.confirm) {
          try {
            await del(`/api/v1/process/photos/${this.data.photo.id}`)
            wx.showToast({ title: '已删除', icon: 'success' })
            setTimeout(() => wx.navigateBack(), 1000)
          } catch (err) {
            wx.showToast({ title: '删除失败', icon: 'none' })
          }
        }
      },
    })
  },
})
