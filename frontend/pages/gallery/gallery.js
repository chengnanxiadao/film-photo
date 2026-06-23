/**
 * 画廊页面 — 浏览已处理的胶片照片
 */
import { get, isLoggedIn } from '../../utils/request'

const STYLES = [
  { name: 'portra',    label: 'Portra' },
  { name: 'pro400h',   label: 'Pro400H' },
  { name: 'trix',      label: 'Tri-X' },
  { name: 'velvia',    label: 'Velvia' },
  { name: 'cinestill', label: 'Cinestill' },
  { name: 'ektar',     label: 'Ektar' },
  { name: 'hp5',       label: 'HP5' },
]

Page({
  data: {
    photos: [],
    styles: STYLES,
    filterStyle: 'all',
    onlyFav: false,
    page: 1,
    hasMore: true,
    loading: false,
  },

  onLoad() {
    if (!isLoggedIn()) {
      wx.navigateTo({ url: '/pages/login/login' })
      return
    }
    this.loadPhotos(true)
  },

  onPullDownRefresh() {
    this.loadPhotos(true, () => wx.stopPullDownRefresh())
  },

  onReachBottom() {
    if (this.data.hasMore && !this.data.loading) {
      this.data.page++
      this.loadPhotos()
    }
  },

  async loadPhotos(refresh = false, callback) {
    if (this.data.loading) return
    this.setData({ loading: true })
    if (refresh) {
      this.data.page = 1
      this.data.hasMore = true
    }

    try {
      const params = { page: this.data.page, page_size: 20 }
      if (this.data.filterStyle !== 'all') params.style = this.data.filterStyle
      if (this.data.onlyFav) params.favorite = 'true'

      const result = await get('/api/v1/process/photos', params)
      const photos = result.photos || []

      this.setData({
        photos: refresh ? photos : [...this.data.photos, ...photos],
        hasMore: photos.length >= 20,
      })
    } catch (err) {
      console.error('加载相册失败:', err)
    } finally {
      this.setData({ loading: false })
      if (callback) callback()
    }
  },

  setFilter(e) {
    const style = e.currentTarget.dataset.style
    this.setData({ filterStyle: style }, () => this.loadPhotos(true))
  },

  toggleFav() {
    this.setData({ onlyFav: !this.data.onlyFav }, () => this.loadPhotos(true))
  },

  goDetail(e) {
    const id = e.currentTarget.dataset.id
    wx.navigateTo({ url: `/pages/gallery/detail/detail?id=${id}` })
  },

  goCamera() {
    wx.navigateTo({ url: '/pages/camera/camera' })
  },
})
