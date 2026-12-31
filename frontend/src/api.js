import axios from 'axios'

const api = axios.create({ baseURL: '/api' })

// Attach the login token to every request.
api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem('token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

export async function login(password) {
  const form = new URLSearchParams({ username: 'owner', password })
  const { data } = await api.post('/auth/login', form)
  sessionStorage.setItem('token', data.access_token)
}

export default api
