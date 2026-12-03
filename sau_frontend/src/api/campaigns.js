import { http } from '@/utils/request'

export const campaignsApi = {
  list({ platform, status, limit = 50, offset = 0 } = {}) {
    const params = { limit, offset }
    if (platform) params.platform = platform
    if (status) params.status = status
    return http.get('/campaigns', params)
  },

  get(campaignId) {
    return http.get(`/campaigns/${encodeURIComponent(campaignId)}`)
  },

  create(payload) {
    return http.post('/campaigns', payload)
  },

  cancel(campaignId) {
    return http.post(`/campaigns/${encodeURIComponent(campaignId)}/cancel`)
  },

  retry(campaignId) {
    return http.post(`/campaigns/${encodeURIComponent(campaignId)}/retry`)
  }
}
