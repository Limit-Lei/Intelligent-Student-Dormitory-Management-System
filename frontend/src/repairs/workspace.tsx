import { useQuery, useQueryClient } from "@tanstack/react-query"
import {
  BedDouble,
  BookOpen,
  Building2,
  ClipboardList,
  Inbox,
  LogOut,
  MapPin,
  Plus,
  Sparkles,
  Wrench,
} from "lucide-react"
import { useEffect, useState } from "react"
import useAuth from "@/hooks/useAuth"
import {
  ApiError,
  categories,
  type Draft,
  formatDate,
  type Profile,
  type Role,
  repairApi,
  roles,
  type Status,
  statuses,
  type Ticket,
} from "./api"
import { AssistantPanel } from "./assistant"
import {
  CatalogPanel,
  ResidencePanel,
  StayManagement,
  useResidence,
} from "./dorms"
import { KnowledgePanel } from "./knowledge"
import { ReportPanel } from "./report"
import { TicketDialog } from "./ticket"
import { MyTransfers, TransferReview } from "./transfers"
import "./workspace.css"

type View =
  | "housing"
  | "assistant"
  | "catalog"
  | "stays"
  | "tickets"
  | "report"
  | "transfers"
  | "transfer-review"
  | "knowledge"

const menu = {
  housing: { title: "我的住宿", icon: BedDouble },
  assistant: { title: "宿舍助手", icon: Sparkles },
  catalog: { title: "宿舍台账", icon: Building2 },
  stays: { title: "入住管理", icon: BedDouble },
  tickets: { title: "我的报修", icon: ClipboardList },
  report: { title: "报修表单", icon: Wrench },
  transfers: { title: "我的调宿", icon: BedDouble },
  "transfer-review": { title: "调宿审核", icon: BedDouble },
  knowledge: { title: "知识库管理", icon: BookOpen },
} satisfies Record<View, { title: string; icon: typeof Wrench }>

const navigation: Record<Role, View[]> = {
  student: ["housing", "assistant", "tickets"],
  admin: ["catalog", "stays", "tickets", "knowledge"],
  worker: ["tickets"],
}

const home: Record<Role, View> = {
  student: "housing",
  admin: "stays",
  worker: "tickets",
}

function ticketTitle(role: Role) {
  if (role === "admin") return "报修工单"
  if (role === "worker") return "我的维修任务"
  return menu.tickets.title
}

export function Brand() {
  return (
    <div className="dorm-brand">
      <span className="dorm-brand-icon">
        <Building2 size={21} aria-hidden="true" />
      </span>
      <span>
        <strong>学生宿舍管理</strong>
        <small>贵州师范大学场景</small>
      </span>
    </div>
  )
}

export function ModeBadge({ mode }: { mode: Profile["assistant_mode"] }) {
  return (
    <span className="dorm-mode">
      <i />
      {mode === "ollama" ? "本地 Ollama" : "固定数据演示"}
    </span>
  )
}

function TicketsPanel({
  role,
  onOpen,
  onNew,
}: {
  role: Role
  onOpen: (id: string) => void
  onNew: () => void
}) {
  const [filter, setFilter] = useState<Status | "all">("all")
  const tickets = useQuery({
    queryKey: ["repairTickets"],
    queryFn: () => repairApi<{ tickets: Ticket[] }>("/"),
  })
  const visible =
    tickets.data?.tickets.filter(
      (ticket) => filter === "all" || ticket.status === filter,
    ) ?? []
  const subtitle =
    role === "student"
      ? "查看每笔报修的处理进度。"
      : role === "admin"
        ? "查看报修记录并安排维修人员。"
        : "查看分配给你的工单并更新进度。"
  return (
    <>
      <div className="dorm-page-head">
        <div>
          <h1>{ticketTitle(role)}</h1>
          <p>{subtitle}</p>
        </div>
        {role === "student" && (
          <button type="button" className="dorm-primary" onClick={onNew}>
            <Plus size={18} aria-hidden="true" /> 发起报修
          </button>
        )}
      </div>
      <section className="dorm-card dorm-recent" aria-labelledby="ticket-title">
        <div className="dorm-list-heading">
          <h2 id="ticket-title">工单列表（{visible.length}）</h2>
        </div>
        <fieldset className="dorm-filters" aria-label="按工单状态筛选">
          <button
            type="button"
            aria-pressed={filter === "all"}
            onClick={() => setFilter("all")}
          >
            全部
          </button>
          {(Object.keys(statuses) as Status[]).map((status) => (
            <button
              key={status}
              type="button"
              aria-pressed={filter === status}
              onClick={() => setFilter(status)}
            >
              {statuses[status]}
            </button>
          ))}
        </fieldset>
        {tickets.isPending && (
          <p className="dorm-empty" role="status">
            正在加载工单…
          </p>
        )}
        {tickets.error && (
          <div className="dorm-empty" role="alert">
            {tickets.error.message}
            <button
              type="button"
              className="dorm-text-button"
              onClick={() => tickets.refetch()}
            >
              重试
            </button>
          </div>
        )}
        {tickets.isSuccess &&
          (visible.length ? (
            <ul className="dorm-list">
              {visible.map((ticket) => (
                <li key={ticket.id}>
                  <button type="button" onClick={() => onOpen(ticket.id)}>
                    <span className="dorm-list-icon">
                      <Wrench size={17} aria-hidden="true" />
                    </span>
                    <span className="dorm-list-detail">
                      <strong>{ticket.description}</strong>
                      <small>
                        <MapPin size={13} aria-hidden="true" />
                        {ticket.location}
                        <span>·</span>
                        {categories[ticket.category]}
                      </small>
                    </span>
                    <time dateTime={ticket.created_at}>
                      {formatDate(ticket.created_at)}
                    </time>
                    <span
                      className={`dorm-status dorm-status-${ticket.status}`}
                    >
                      <i />
                      {statuses[ticket.status]}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <div className="dorm-empty">
              <Inbox size={26} aria-hidden="true" />
              <p>暂无符合条件的工单。</p>
            </div>
          ))}
      </section>
    </>
  )
}

export function DormWorkspace() {
  const { logout } = useAuth()
  const cache = useQueryClient()
  const [view, setView] = useState<View | null>(null)
  const [draft, setDraft] = useState<Draft>()
  const [selected, setSelected] = useState<string | null>(null)
  const profile = useQuery({
    queryKey: ["repairProfile"],
    queryFn: () => repairApi<Profile>("/profile"),
    retry: false,
  })
  const residence = useResidence(profile.data?.role === "student")
  const unauthorized =
    profile.error instanceof ApiError &&
    [401, 403, 404].includes(profile.error.status)
  useEffect(() => {
    if (unauthorized) logout()
  }, [unauthorized, logout])

  if (profile.isPending || unauthorized)
    return (
      <main className="dorm-loading" role="status">
        正在加载工作台…
      </main>
    )
  if (!profile.data)
    return (
      <main className="dorm-loading" role="alert">
        <p>{profile.error?.message ?? "工作台加载失败。"}</p>
        <button
          type="button"
          className="dorm-primary"
          onClick={() => profile.refetch()}
        >
          重试
        </button>
      </main>
    )

  const user = profile.data
  const activeView = view ?? home[user.role]
  const showReport = (initial?: Draft) => {
    setDraft(initial)
    setView("report")
  }
  const showTitle = (item: View) =>
    item === "tickets" ? ticketTitle(user.role) : menu[item].title

  return (
    <div className="dorm-app">
      <aside className="dorm-sidebar">
        <Brand />
        <nav aria-label="宿舍服务" className="dorm-nav">
          <span className="dorm-nav-label">宿舍服务</span>
          {navigation[user.role].map((item) => {
            const Icon = menu[item].icon
            const current =
              item === activeView ||
              (item === "tickets" && activeView === "report") ||
              (item === "housing" && activeView === "transfers") ||
              (item === "stays" && activeView === "transfer-review")
            return (
              <button
                key={item}
                type="button"
                aria-current={current ? "page" : undefined}
                onClick={() => setView(item)}
              >
                <Icon size={18} aria-hidden="true" /> {showTitle(item)}
              </button>
            )
          })}
        </nav>
        <div className="dorm-sidebar-foot">
          <BookOpen size={16} aria-hidden="true" /> 个人项目 · 模拟数据
        </div>
      </aside>
      <div className="dorm-body">
        <header className="dorm-top">
          <span>{showTitle(activeView)}</span>
          <div className="dorm-user">
            {user.role === "student" && (
              <ModeBadge mode={user.assistant_mode} />
            )}
            <div className="dorm-avatar" aria-hidden="true">
              {user.name.slice(0, 1)}
            </div>
            <div className="dorm-user-name">
              <strong>{user.name}</strong>
              <small>{roles[user.role]}</small>
            </div>
            <button
              type="button"
              className="dorm-icon-button"
              onClick={logout}
              aria-label="退出登录"
              title="退出登录"
            >
              <LogOut size={18} aria-hidden="true" />
            </button>
          </div>
        </header>
        <main className="dorm-content">
          {activeView === "housing" && (
            <ResidencePanel
              residence={residence}
              onReport={() => showReport()}
              onTransfer={() => setView("transfers")}
            />
          )}
          {activeView === "assistant" && (
            <AssistantPanel onReport={showReport} onNavigate={setView} />
          )}
          {activeView === "catalog" && <CatalogPanel />}
          {activeView === "knowledge" && <KnowledgePanel />}
          {activeView === "stays" && (
            <StayManagement
              onTransferReview={() => setView("transfer-review")}
            />
          )}
          {activeView === "transfers" && (
            <MyTransfers
              stay={residence.data?.stay}
              residencePending={residence.isPending}
              residenceError={residence.error}
              onBack={() => setView("housing")}
            />
          )}
          {activeView === "transfer-review" && (
            <TransferReview onBack={() => setView("stays")} />
          )}
          {activeView === "tickets" && (
            <TicketsPanel
              role={user.role}
              onOpen={setSelected}
              onNew={() => showReport()}
            />
          )}
          {activeView === "report" && (
            <>
              <div className="dorm-page-head">
                <div>
                  <h1>报修表单</h1>
                  <p>确认故障实际地点后提交。</p>
                </div>
                <button
                  type="button"
                  className="dorm-text-button"
                  onClick={() => setView("tickets")}
                >
                  返回我的报修
                </button>
              </div>
              <ReportPanel
                initialDraft={draft}
                defaultLocation={residence.data?.stay?.location}
                onCreated={(ticket) => {
                  void cache.invalidateQueries({ queryKey: ["repairTickets"] })
                  setView("tickets")
                  setSelected(ticket.id)
                }}
              />
            </>
          )}
        </main>
      </div>
      {selected && (
        <TicketDialog
          key={selected}
          ticketId={selected}
          role={user.role}
          onClose={() => setSelected(null)}
        />
      )}
    </div>
  )
}
