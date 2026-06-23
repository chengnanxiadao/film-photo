/**
 * 条目详情页
 */
import { put, del, get } from '../../../utils/request'

Page({
  data: {
    item: null,
  },

  onLoad(options) {
    if (options.id) {
      this.loadItem(options.id)
    }
  },

  async loadItem(id) {
    try {
      const item = await get(`/api/v1/items/${id}`)
      this.setData({ item })
    } catch (err) {
      wx.showToast({ title: '加载失败', icon: 'none' })
      setTimeout(() => wx.navigateBack(), 1500)
    }
  },

  async togglePublish() {
    const item = this.data.item
    try {
      const updated = await put(`/api/v1/items/${item.id}`, {
        is_published: !item.is_published,
      })
      this.setData({ item: updated })
      wx.showToast({ title: updated.is_published ? '已发布' : '已下架', icon: 'success' })
    } catch (err) {
      wx.showToast({ title: '操作失败', icon: 'none' })
    }
  },

  handleDelete() {
    wx.showModal({
      title: '确认删除',
      content: '确定要删除此条目吗？',
      success: async (res) => {
        if (res.confirm) {
          try {
            await del(`/api/v1/items/${this.data.item.id}`)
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
