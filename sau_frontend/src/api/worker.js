import { http } from '@/utils/request'

export const workerApi = {
  status() {
    return http.get('/worker/status')
  }
}
