import { http } from '@/utils/request'

export const scheduleApi = {
  capabilities() {
    return http.get('/schedules/capabilities')
  },
  list() {
    return http.get('/schedules')
  },
  runs(limit = 30) {
    return http.get('/schedules/runs', { limit })
  },
  create(payload) {
    return http.post('/schedules', payload)
  },
  update(id, payload) {
    return http.put(`/schedules/${id}`, payload)
  },
  remove(id) {
    return http.delete(`/schedules/${id}`)
  },
  run(id) {
    return http.post(`/schedules/${id}/run`)
  }
}
