// Same-origin JSON client for the Flask API. Cookies carry the session; unsafe methods send the CSRF token
// (X-CSRF-Token), obtained from /api/v1/auth/csrf and refreshed from any response that returns a new one.
export class ApiError extends Error {
  status: number
  code?: string
  fields?: string[]
  constructor(message: string, status: number, code?: string, fields?: string[]) {
    super(message)
    this.status = status
    this.code = code
    this.fields = fields
  }
}

let csrf: string | null = null

export async function api<T = unknown>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" }
  const init: RequestInit = { method, headers, credentials: "same-origin", signal }
  if (method !== "GET") {
    if (!csrf) csrf = (await api<{ csrf_token: string }>("GET", "/auth/csrf")).csrf_token
    headers["X-CSRF-Token"] = csrf
    headers["Content-Type"] = "application/json"
    init.body = JSON.stringify(body ?? {})
  }
  const res = await fetch("/api/v1" + path, init)
  let data: Record<string, unknown> = {}
  try {
    data = await res.json()
  } catch {
    data = {}
  }
  if (typeof data.csrf_token === "string") csrf = data.csrf_token
  if (!res.ok) {
    if (res.status === 403 && data.code === "csrf_failed") csrf = null
    throw new ApiError(String(data.message || data.error || "Request failed"), res.status, data.code as string,
      data.fields as string[])
  }
  return data as T
}

export const resetCsrf = () => {
  csrf = null
}
