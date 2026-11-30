import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import { appApi, formatDate, postJson } from "./api"
import type { Stay } from "./dorms"

const root = "/dorm-transfers"

const statuses = {
  pending: "待审核",
  approved: "已批准",
  rejected: "已驳回",
  withdrawn: "已撤回",
  invalidated: "已失效",
}

interface Transfer {
  id: string
  student_name: string
  source_location: string
  target_location: string
  reason: string
  status: keyof typeof statuses
  submitted_at: string
  resolved_at: string | null
  note: string | null
}

interface AvailableBed {
  bed_id: string
  building_name: string
  room_number: string
  bed_number: string
}

function useRefreshTransfers() {
  const cache = useQueryClient()
  return () =>
    Promise.all(
      [
        "myTransfers",
        "transferReview",
        "transferAvailable",
        "dormStays",
        "dormCatalog",
        "dormStudents",
        "dormResidence",
      ].map((key) => cache.invalidateQueries({ queryKey: [key] })),
    )
}

function TransferSummary({ transfer }: { transfer: Transfer }) {
  return (
    <>
      <div className="dorm-transfer-heading">
        <strong>{transfer.student_name}</strong>
        <span className="dorm-transfer-status" data-status={transfer.status}>
          {statuses[transfer.status]}
        </span>
      </div>
      <dl className="dorm-detail-meta">
        <div>
          <dt>原床位</dt>
          <dd>{transfer.source_location}</dd>
        </div>
        <div>
          <dt>目标床位</dt>
          <dd>{transfer.target_location}</dd>
        </div>
        <div>
          <dt>申请时间</dt>
          <dd>
            <time dateTime={transfer.submitted_at}>
              {formatDate(transfer.submitted_at)}
            </time>
          </dd>
        </div>
        {transfer.resolved_at && (
          <div>
            <dt>处理时间</dt>
            <dd>
              <time dateTime={transfer.resolved_at}>
                {formatDate(transfer.resolved_at)}
              </time>
            </dd>
          </div>
        )}
      </dl>
      <dl className="dorm-transfer-notes">
        <div>
          <dt>申请理由</dt>
          <dd>{transfer.reason}</dd>
        </div>
        {transfer.note && (
          <div>
            <dt>处理说明</dt>
            <dd>{transfer.note}</dd>
          </div>
        )}
      </dl>
    </>
  )
}

function QueryFeedback({
  pending,
  error,
}: {
  pending: boolean
  error: Error | null
}) {
  if (error)
    return (
      <p role="alert" className="dorm-error">
        {error.message}
      </p>
    )
  if (pending) return <p role="status">正在加载…</p>
  return null
}

function TransferForm({ stay }: { stay: Stay }) {
  const [bedId, setBedId] = useState("")
  const [reason, setReason] = useState("")
  const refresh = useRefreshTransfers()
  const available = useQuery({
    queryKey: ["transferAvailable"],
    queryFn: () => appApi<AvailableBed[]>(`${root}/available`),
  })
  const selectedBed = available.data?.find((bed) => bed.bed_id === bedId)
  const submit = useMutation({
    mutationFn: () =>
      appApi<Transfer>(`${root}/`, postJson({ target_bed_id: bedId, reason })),
    onSettled: refresh,
  })
  return (
    <>
      <p className="dorm-transfer-help">
        当前入住 {stay.location} · {stay.bed_number} 号床
      </p>
      <p className="dorm-transfer-help">
        审核期间保留原床位，目标床位仍可分配。
      </p>
      <QueryFeedback pending={available.isPending} error={available.error} />
      {available.data?.length === 0 && (
        <p className="dorm-empty">目前没有可选床位。</p>
      )}
      <form
        className="dorm-module-form"
        onSubmit={(event) => {
          event.preventDefault()
          if (selectedBed && reason.trim()) submit.mutate()
        }}
      >
        <label>
          目标床位
          <select
            required
            value={selectedBed?.bed_id ?? ""}
            onChange={(event) => setBedId(event.target.value)}
          >
            <option value="">请选择空床位</option>
            {available.data?.map((bed) => (
              <option key={bed.bed_id} value={bed.bed_id}>
                {bed.building_name} {bed.room_number} · {bed.bed_number} 号床
              </option>
            ))}
          </select>
        </label>
        <label>
          调宿理由
          <textarea
            required
            maxLength={500}
            rows={4}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
        </label>
        <button
          type="submit"
          className="dorm-primary"
          disabled={!selectedBed || !reason.trim() || submit.isPending}
        >
          提交调宿申请
        </button>
        <QueryFeedback pending={false} error={submit.error} />
      </form>
    </>
  )
}

export function MyTransfers({
  stay,
  residencePending,
  residenceError,
  onBack,
}: {
  stay: Stay | null | undefined
  residencePending: boolean
  residenceError: Error | null
  onBack: () => void
}) {
  const refresh = useRefreshTransfers()
  const requests = useQuery({
    queryKey: ["myTransfers"],
    queryFn: () => appApi<Transfer[]>(`${root}/mine`),
  })
  const withdraw = useMutation({
    mutationFn: (id: string) =>
      appApi<Transfer>(`${root}/${id}/withdraw`, { method: "POST" }),
    onSettled: refresh,
  })
  const pending = requests.data?.some(
    (transfer) => transfer.status === "pending",
  )

  return (
    <>
      <div className="dorm-page-head">
        <h1>我的调宿</h1>
        <button type="button" className="dorm-text-button" onClick={onBack}>
          返回我的住宿
        </button>
      </div>
      <div className="dorm-module-grid">
        <section className="dorm-card">
          <h2>申请调宿</h2>
          <QueryFeedback pending={residencePending} error={residenceError} />
          {!residencePending &&
            !residenceError &&
            (stay ? (
              requests.isSuccess &&
              (pending ? (
                <p className="dorm-transfer-help">
                  已有待审核申请，撤回后可重新选床。
                </p>
              ) : (
                <TransferForm key={stay.id} stay={stay} />
              ))
            ) : (
              <p className="dorm-transfer-help">办理入住后可申请调宿。</p>
            ))}
        </section>
        <section className="dorm-card">
          <h2>申请记录</h2>
          <QueryFeedback pending={requests.isPending} error={requests.error} />
          {requests.data?.length === 0 && (
            <p className="dorm-empty">暂无调宿申请。</p>
          )}
          <ul className="dorm-module-list">
            {requests.data?.map((transfer) => (
              <li key={transfer.id}>
                <TransferSummary transfer={transfer} />
                {transfer.status === "pending" && (
                  <button
                    type="button"
                    className="dorm-text-button"
                    onClick={() => withdraw.mutate(transfer.id)}
                    disabled={withdraw.isPending}
                  >
                    撤回申请
                  </button>
                )}
              </li>
            ))}
          </ul>
          <QueryFeedback pending={false} error={withdraw.error} />
        </section>
      </div>
    </>
  )
}

function ReviewItem({ transfer }: { transfer: Transfer }) {
  const [rejecting, setRejecting] = useState(false)
  const [note, setNote] = useState("")
  const refresh = useRefreshTransfers()
  const review = useMutation({
    mutationFn: (action: "approve" | "reject") =>
      appApi<Transfer>(
        `${root}/${transfer.id}/${action}`,
        action === "approve" ? { method: "POST" } : postJson({ note }),
      ),
    onSettled: refresh,
  })

  return (
    <li>
      <TransferSummary transfer={transfer} />
      {transfer.status === "pending" &&
        (rejecting ? (
          <form
            className="dorm-module-form"
            onSubmit={(event) => {
              event.preventDefault()
              if (note.trim()) review.mutate("reject")
            }}
          >
            <label>
              驳回说明
              <textarea
                required
                rows={3}
                maxLength={500}
                value={note}
                onChange={(event) => setNote(event.target.value)}
              />
            </label>
            <div className="dorm-inline-actions">
              <button
                type="submit"
                className="dorm-primary"
                disabled={!note.trim() || review.isPending}
              >
                确认驳回
              </button>
              <button
                type="button"
                className="dorm-text-button"
                disabled={review.isPending}
                onClick={() => {
                  review.reset()
                  setRejecting(false)
                }}
              >
                取消
              </button>
            </div>
          </form>
        ) : (
          <div className="dorm-inline-actions">
            <button
              type="button"
              className="dorm-primary"
              disabled={review.isPending}
              onClick={() => review.mutate("approve")}
            >
              批准换床
            </button>
            <button
              type="button"
              className="dorm-text-button"
              disabled={review.isPending}
              onClick={() => {
                review.reset()
                setRejecting(true)
              }}
            >
              驳回
            </button>
          </div>
        ))}
      <QueryFeedback pending={false} error={review.error} />
    </li>
  )
}

export function TransferReview({ onBack }: { onBack: () => void }) {
  const [showHistory, setShowHistory] = useState(false)
  const requests = useQuery({
    queryKey: ["transferReview"],
    queryFn: () => appApi<Transfer[]>(`${root}/`),
  })
  const shown = requests.data?.filter(
    (transfer) => (transfer.status !== "pending") === showHistory,
  )

  return (
    <>
      <div className="dorm-page-head">
        <div>
          <h1>调宿审核</h1>
          <p>批准后立即生效，原床位随即释放。</p>
        </div>
        <button type="button" className="dorm-text-button" onClick={onBack}>
          返回入住管理
        </button>
      </div>
      <section className="dorm-card dorm-module-card">
        <fieldset className="dorm-inline-actions" aria-label="调宿审核筛选">
          <button
            type="button"
            className="dorm-sample"
            aria-pressed={!showHistory}
            onClick={() => setShowHistory(false)}
          >
            待审核
          </button>
          <button
            type="button"
            className="dorm-sample"
            aria-pressed={showHistory}
            onClick={() => setShowHistory(true)}
          >
            处理记录
          </button>
        </fieldset>
        <QueryFeedback pending={requests.isPending} error={requests.error} />
        {shown?.length === 0 && (
          <p className="dorm-empty">
            {showHistory ? "暂无处理记录。" : "暂无待审核申请。"}
          </p>
        )}
        <ul className="dorm-module-list">
          {shown?.map((transfer) => (
            <ReviewItem key={transfer.id} transfer={transfer} />
          ))}
        </ul>
      </section>
    </>
  )
}
