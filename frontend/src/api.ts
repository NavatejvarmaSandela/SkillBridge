const BASE = import.meta.env.VITE_API_URL || '/api'
export const token = () => localStorage.getItem('sb_token')
export async function api(path: string, options: RequestInit = {}) {
  const isForm = options.body instanceof FormData
  const headers: Record<string, string> = {
    ...(isForm ? {} : { 'Content-Type': 'application/json' }),
    ...(options.headers as Record<string,string> || {})
  }
  if (token()) headers.Authorization = `Bearer ${token()}`
  const response = await fetch(`${BASE}${path}`, { ...options, headers })
  const data = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(data.detail || 'Something went wrong. Please try again.')
  return data
}
export const money = (n: number) => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(n)
