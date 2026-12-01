import { http } from '@/utils/request'

export const jobsApi = {
  list(limit = 50, status) {
    const params = { limit }
    if (status) params.status = status
    return http.get('/jobs', params)
  },

  get(jobId) {
    return http.get(`/jobs/${encodeURIComponent(jobId)}`)
  },

  publish(payload) {
    return http.post('/jobs/publish', payload)
  },

  cancel(jobId) {
    return http.post(`/jobs/${encodeURIComponent(jobId)}/cancel`)
  },

  retry(jobId) {
    return http.post(`/jobs/${encodeURIComponent(jobId)}/retry`)
  }
}
