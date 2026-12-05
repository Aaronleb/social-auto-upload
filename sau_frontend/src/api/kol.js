import { http } from '@/utils/request'

export const kolApi = {
  platforms() {
    return http.get('/kol/platforms')
  },
  list(params = {}) {
    return http.get('/kol', params)
  },
  create(payload) {
    return http.post('/kol', payload)
  },
  update(id, payload) {
    return http.put(`/kol/${id}`, payload)
  },
  remove(id) {
    return http.delete(`/kol/${id}`)
  },
  sync(id, payload) {
    return http.post(`/kol/${id}/sync`, payload)
  }
}
