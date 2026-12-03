import { http } from '@/utils/request'

export const captureApi = {
  platforms() {
    return http.get('/capture/platforms')
  },
  sources(params = {}) {
    return http.get('/capture/sources', params)
  },
  items(params = {}) {
    return http.get('/capture/items', params)
  },
  sync(payload) {
    return http.post('/capture/sync', payload)
  },
  remove(platform, account, targetId) {
    return http.delete('/capture/sources', {
      platform,
      account,
      target_id: targetId
    })
  }
}
