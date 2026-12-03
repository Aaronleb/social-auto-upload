import { http } from '@/utils/request'

export const settingsApi = {
  get() {
    return http.get('/settings')
  }
}

export const mailApi = {
  get() {
    return http.get('/mail')
  },
  save(data) {
    return http.put('/mail', data)
  },
  test() {
    return http.post('/mail/test')
  },
  sendDigest() {
    return http.post('/mail/digest')
  }
}
