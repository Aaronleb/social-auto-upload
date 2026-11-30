import { http } from '@/utils/request'

const apiBase = import.meta.env.VITE_API_BASE_URL || '/api'

export const materialApi = {
  getAllMaterials() {
    return http.get('/media')
  },

  uploadMaterial(formData, onUploadProgress) {
    return http.upload('/media', formData, onUploadProgress)
  },

  deleteMaterial(id) {
    return http.delete(`/media/${encodeURIComponent(id)}`)
  },

  getMaterialPreviewUrl(id) {
    return `${apiBase}/media/${encodeURIComponent(id)}/file`
  }
}
