import { http } from '@/utils/request'

export const postsApi = {
  list({ status, limit = 50, offset = 0 } = {}) {
    const params = { limit, offset }
    if (status) params.status = status
    return http.get('/posts', params)
  },

  get(postId) {
    return http.get(`/posts/${encodeURIComponent(postId)}`)
  },

  create(payload) {
    return http.post('/posts', payload)
  },

  update(postId, payload) {
    return http.put(`/posts/${encodeURIComponent(postId)}`, payload)
  },

  remove(postId) {
    return http.delete(`/posts/${encodeURIComponent(postId)}`)
  },

  publish(postId, payload = { check_cookie: true }) {
    return http.post(`/posts/${encodeURIComponent(postId)}/publish`, payload)
  }
}
