import { http } from '@/utils/request'

export const logsApi = {
  list({ limit = 100, offset = 0, action, ok } = {}) {
    const params = { limit, offset }
    if (action) params.action = action
    if (ok !== undefined && ok !== null && ok !== '') params.ok = ok
    return http.get('/logs', params)
  }
}
