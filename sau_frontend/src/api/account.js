import { http } from '@/utils/request'

const apiBase = import.meta.env.VITE_API_BASE_URL || '/api'

export const accountApi = {
  getPlatforms() {
    return http.get('/accounts/platforms')
  },

  getAccounts(validate = false) {
    return http.get('/accounts', { validate })
  },

  getValidAccounts() {
    return http.get('/accounts', { validate: true })
  },

  checkAccount(platform, account) {
    return http.post('/accounts/check', { platform, account })
  },

  deleteAccount(platform, account) {
    return http.delete(`/accounts/${encodeURIComponent(platform)}/${encodeURIComponent(account)}`)
  },

  loginStreamUrl(platform, account, headless = true) {
    const params = new URLSearchParams({
      platform,
      account,
      headless: String(headless)
    })
    const token = localStorage.getItem('token')
    if (token) params.set('token', token)
    return `${apiBase}/accounts/login/stream?${params.toString()}`
  }
}
