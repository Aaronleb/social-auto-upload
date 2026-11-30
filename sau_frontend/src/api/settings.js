import { http } from '@/utils/request'

export const settingsApi = {
  get() {
    return http.get('/settings')
  }
}
