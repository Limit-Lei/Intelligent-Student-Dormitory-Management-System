import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { CheckCircle2, X } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import {
  categories, formatDate, postJson, repairApi, statuses,
  type Role, type Ticket, type TicketDetail, type Worker,
} from "./api"

export function TicketDialog({ ticketId, role, onClose }: { ticketId: string; role: Role; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const cache = useQueryClient()
  const [workerId, setWorkerId] = useState("")
  const ticketQuery = useQuery({
    queryKey: ["repairTicket", ticketId],
    queryFn: () => repairApi<TicketDetail>(`/${ticketId}`),
  })
  const ticket = ticketQuery.data
  const canAssign = role === "admin" && ticket?.status === "pending"
  const workers = useQuery({
    queryKey: ["repairWorkers"],
    queryFn: () => repairApi<Worker[]>("/workers"),
    enabled: canAssign,
  })
  const update = useMutation({
    mutationFn: ({ action, payload }: { action: "assign" | "status"; payload: object }) =>
      repairApi<Ticket>(`/${ticketId}/${action}`, postJson(payload)),
    onSuccess: () => Promise.all([
      cache.invalidateQueries({ queryKey: ["repairTicket", ticketId] }),
      cache.invalidateQueries({ queryKey: ["repairTickets"] }),
    ]),
  })

  useEffect(() => {
    dialog.current?.showModal()
  }, [])

  return (
    <dialog ref={dialog} className="dorm-dialog" onClose={onClose} aria-labelledby="ticket-detail-title">
      <div className="dorm-dialog-header">
        <div><span>工单详情</span><h2 id="ticket-detail-title">{ticket?.description ?? "查看报修记录"}</h2></div>
        <button type="button" className="dorm-icon-button" aria-label="关闭详情" onClick={() => dialog.current?.close()}><X size={21} /></button>
      </div>
      {ticketQuery.isPending && <p className="dorm-empty" role="status">正在加载工单详情…</p>}
      {ticketQuery.error && <p className="dorm-error" role="alert">{ticketQuery.error.message}</p>}
      {ticket && (
        <>
          <dl className="dorm-detail-meta">
            <div><dt>当前状态</dt><dd>{statuses[ticket.status]}</dd></div>
            <div><dt>宿舍位置</dt><dd>{ticket.location}</dd></div>
            <div><dt>故障分类</dt><dd>{categories[ticket.category]}</dd></div>
            <div><dt>发现时间</dt><dd>{ticket.discovered_at || "未填写"}</dd></div>
            <div><dt>维修人员</dt><dd>{ticket.worker_name || "待分配"}</dd></div>
          </dl>
          <h3>处理记录</h3>
          <ol className="dorm-timeline">
            {ticket.events.map((event, index) => (
              <li key={event.status}>
                <span className={index === ticket.events.length - 1 ? "dorm-event-latest" : ""}><CheckCircle2 size={17} aria-hidden="true" /></span>
                <div><strong>{statuses[event.status]}</strong><small>{event.actor} · <time dateTime={event.created_at}>{formatDate(event.created_at)}</time></small></div>
              </li>
            ))}
          </ol>
          {canAssign && (
            <form className="dorm-assign" onSubmit={(event) => {
              event.preventDefault()
              update.mutate({ action: "assign", payload: { worker_id: workerId } })
            }}>
              <label>选择维修人员
                <select required value={workerId} onChange={(event) => setWorkerId(event.target.value)}>
                  <option value="">{workers.isPending ? "加载中…" : "请选择"}</option>
                  {workers.data?.map((worker) => <option key={worker.id} value={worker.id}>{worker.name}</option>)}
                </select>
              </label>
              <button type="submit" className="dorm-primary" disabled={!workerId || update.isPending}>确认派单</button>
              {workers.error && <p className="dorm-error" role="alert">{workers.error.message}</p>}
            </form>
          )}
          {role === "worker" && (ticket.status === "assigned" || ticket.status === "working") && (
            <button type="button" className="dorm-primary" disabled={update.isPending} onClick={() => {
              update.mutate({ action: "status", payload: { status: ticket.status === "assigned" ? "working" : "completed" } })
            }}>{ticket.status === "assigned" ? "开始处理" : "标记完成"}</button>
          )}
          {update.error && <p className="dorm-error" role="alert">{update.error.message}</p>}
        </>
      )}
    </dialog>
  )
}
