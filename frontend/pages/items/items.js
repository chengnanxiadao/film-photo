/**
 * 条目列表页
 */
import { get, post, isLoggedIn } from '../../utils/request'

Page({
  data: {
    items: [],
    loading: false,
    newTitle: '',
    page: 1,
    hasMore: true,
  },

  onShow() {
    if (!isLoggedIn()) {
      wx.navigateTo({ url: '/pages/login/login' })
      return
    }
    this.loadItems(true)
  },

  async loadItems(refresh = false) {
    if (this.data.loading) return

    this.setData({ loading: true })
    if (refresh) {
      this.data.page = 1
      this.data.hasMore = true
    }

    try {
      const result = await get('/api/v1/items', {
        page: this.data.page,
        page_size: 20,
      })

      const items = result.items || []
      this.setData({
        items: refresh ? items : [...this.data.items, ...items],
        hasMore: items.length >= 20,
      })
    } catch (err) {
      console.error('加载失败:', err)
    } finally {
      this.setData({ loading: false })
    }
  },

  async handleCreate() {
    const title = this.data.newTitle.trim()
    if (!title) {
      wx.showToast({ title: '请输入标题', icon: 'none' })
      return
    }

    try {
      await post('/api/v1/items', { title })
      this.setData({ newTitle: '' })
      wx.showToast({ title: '添加成功', icon: 'success' })
      this.loadItems(true)
    } catch (err) {
      wx.showToast({ title: err.msg || '添加失败', icon: 'none' })
    }
  },

  goDetail(e) {
    const id = e.currentTarget.dataset.id
    wx.navigateTo({ url: `/pages/items/detail/detail?id=${id}` })
  },

  onReachBottom() {
    if (this.data.hasMore) {
      this.data.page++
      this.loadItems()
    }
  },
})
