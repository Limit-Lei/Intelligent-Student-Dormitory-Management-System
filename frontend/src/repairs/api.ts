export type Role = "student" | "admin" | "worker"
export type Status = "pending" | "assigned" | "working" | "completed"
export type Category =
  | "plumbing"
  | "electrical"
  | "furniture"
  | "access"
  | "network"
  | "other"

export const statuses: Record<Status, string> = {
  pending: "待派单",
  assigned: "已派单",
  working: "处理中",
  completed: "已完成",
}

export const categories: Record<Category, string> = {
  plumbing: "水务排水",
  electrical: "用电照明",
  furniture: "家具墙面",
  access: "门窗门锁",
  network: "网络故障",
  other: "其他",
}

export const roles: Record<Role, string> = {
  student: "学生",
  admin: "管理员",
  worker: "维修人员",
}

export const demoAccounts = {
  student: "student@demo.example.com",
  admin: "admin@demo.example.com",
  worker: "worker@demo.example.com",
} satisfies Record<Role, string>

export const demoPassword = "DormDemo2026!"
export const sampleReport = "3号楼502，洗手池下面漏水，从昨晚开始。"

export interface Profile {
  name: string
  role: Role
  assistant_mode: "ollama" | "demo"
}

export interface Draft {
  location: string | null
  category: Category
  description: string
  discovered_at: string | null
}

export interface Ticket extends Draft {
  id: string
  location: string
  status: Status
  worker_id: string | null
  created_at: string
}

export interface TicketDetail extends Ticket {
  worker_name: string | null
  events: { status: Status; actor: string; created_at: string }[]
}

export interface Assistance {
  draft: Draft
  answer: string
  citations: { id: string; title: string; section: string; excerpt: string }[]
  mode: Profile["assistant_mode"]
}

export interface Worker {
  id: string
  name: string
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message)
  }
}

export async function appApi<T>(path: string, init?: RequestInit): Promise<T> {
  const base = import.meta.env.VITE_API_URL ?? ""
  const token = localStorage.getItem("access_token")
  const response = await fetch(`${base}/api/v1${path}`, {
    ...init,
    headers: {
      Authorization: `Bearer ${token ?? ""}`,
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
    },
  }).catch(() => {
    throw new Error("暂时无法连接服务，请稍后重试。")
  })
  if (response.status === 204) return undefined as T
  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new ApiError(
      response.status,
      typeof body.detail === "string"
        ? body.detail
        : "请求未成功，请检查表单后重试。",
    )
  }
  return body
}

export function repairApi<T>(path: string, init?: RequestInit): Promise<T> {
  return appApi<T>(`/repairs${path}`, init)
}

export function postJson(body: object): RequestInit {
  return { method: "POST", body: JSON.stringify(body) }
}

const dateFormat = new Intl.DateTimeFormat("zh-CN", {
  timeZone: "Asia/Shanghai",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
})

export function formatDate(value: string) {
  return dateFormat.format(new Date(value))
}
