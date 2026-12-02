import { http } from '@/utils/request'

export const inboxApi = {
  capabilities() {
    return http.get('/inbox/capabilities')
  },

  stats() {
    return http.get('/inbox/stats')
  },

  comments(params = {}) {
    return http.get('/inbox/comments', params)
  },

  conversations(params = {}) {
    return http.get('/inbox/conversations', params)
  },

  messages(params) {
    return http.get('/inbox/messages', params)
  },

  syncRuns(limit = 30) {
    return http.get('/inbox/sync-runs', { limit })
  },

  syncRun(runId) {
    return http.get(`/inbox/sync-runs/${encodeURIComponent(runId)}`)
  },

  syncComments(payload) {
    return http.post('/inbox/sync/comments', payload)
  },

  syncDms(payload) {
    return http.post('/inbox/sync/dms', payload)
  }
}
