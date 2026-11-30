import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { BedDouble, Building2, MapPin } from "lucide-react"
import { useState } from "react"
import { appApi, formatDate, postJson } from "./api"

interface Bed {
  id: string
  number: string
  active: boolean
  occupied: boolean
}

interface Room {
  id: string
  number: string
  beds: Bed[]
}

interface Building {
  id: string
  name: string
  rooms: Room[]
}

interface Student {
  id: string
  name: string
  email: string
  has_stay: boolean
}

export interface Stay {
  id: string
  student_id: string
  student_name: string
  building_name: string
  room_number: string
  bed_number: string
  location: string
  started_at: string
  ended_at: string | null
}

export function useResidence(enabled: boolean) {
  return useQuery({
    queryKey: ["dormResidence"],
    queryFn: () => appApi<{ stay: Stay | null }>("/dorms/me"),
    enabled,
  })
}

function useCatalog() {
  return useQuery({
    queryKey: ["dormCatalog"],
    queryFn: () => appApi<Building[]>("/dorms/catalog"),
  })
}

export function ResidencePanel({
  residence,
  onReport,
  onTransfer,
}: {
  residence: ReturnType<typeof useResidence>
  onReport: () => void
  onTransfer: () => void
}) {
  const stay = residence.data?.stay
  return (
    <>
      <section className="dorm-hero">
        <div className="dorm-hero-copy">
          <div className="dorm-hero-label">贵州师范大学 · 场景演示</div>
          <h1>我的住宿</h1>
          <p>查看当前宿舍和床位，办理调宿或发起报修。</p>
        </div>
        <div className="dorm-hero-art" aria-hidden="true">
          <span>
            <Building2 size={65} strokeWidth={1.25} />
          </span>
        </div>
      </section>
      <section className="dorm-card dorm-module-card">
        <div className="dorm-card-heading">
          <span className="dorm-section-icon dorm-section-teal">
            <BedDouble size={21} aria-hidden="true" />
          </span>
          <div>
            <h2>当前入住</h2>
            {stay && <p>办理于 {formatDate(stay.started_at)}</p>}
          </div>
        </div>
        {residence.isPending && <p role="status">正在加载入住信息…</p>}
        {residence.error && (
          <p role="alert" className="dorm-error">
            {residence.error.message}
          </p>
        )}
        {residence.isSuccess &&
          (stay ? (
            <dl className="dorm-detail-meta dorm-residence-details">
              <div>
                <dt>楼栋</dt>
                <dd>{stay.building_name}</dd>
              </div>
              <div>
                <dt>房间</dt>
                <dd>{stay.room_number}</dd>
              </div>
              <div>
                <dt>床位</dt>
                <dd>{stay.bed_number} 号床</dd>
              </div>
            </dl>
          ) : (
            <p className="dorm-empty">当前暂无床位分配。</p>
          ))}
        <div className="dorm-inline-actions">
          <button type="button" className="dorm-primary" onClick={onReport}>
            发起报修
          </button>
          <button
            type="button"
            className="dorm-text-button"
            onClick={onTransfer}
          >
            我的调宿
          </button>
        </div>
      </section>
    </>
  )
}

function CatalogField({
  label,
  action,
  value = "",
  disabled,
  submit,
}: {
  label: string
  action: string
  value?: string
  disabled: boolean
  submit: (value: string, reset: () => void) => void
}) {
  return (
    <form
      className="dorm-catalog-form"
      onSubmit={(event) => {
        event.preventDefault()
        const form = event.currentTarget
        const input = String(new FormData(form).get("value") ?? "").trim()
        if (input) submit(input, () => form.reset())
      }}
    >
      <label>
        {label}
        <input name="value" defaultValue={value} required maxLength={50} />
      </label>
      <button type="submit" className="dorm-primary" disabled={disabled}>
        {action}
      </button>
    </form>
  )
}

export function CatalogPanel() {
  const catalog = useCatalog()
  const cache = useQueryClient()
  const [buildingId, setBuildingId] = useState("")
  const [roomId, setRoomId] = useState("")
  const buildings = catalog.data ?? []
  const building =
    buildings.find((item) => item.id === buildingId) ?? buildings[0]
  const room =
    building?.rooms.find((item) => item.id === roomId) ?? building?.rooms[0]
  const save = useMutation({
    mutationFn: ({
      path,
      method,
      body,
    }: {
      path: string
      method: "POST" | "PATCH"
      body: object
    }) => appApi(`/dorms${path}`, { method, body: JSON.stringify(body) }),
    onSuccess: () => cache.invalidateQueries({ queryKey: ["dormCatalog"] }),
  })

  return (
    <>
      <div className="dorm-page-head">
        <div>
          <h1>宿舍台账</h1>
          <p>维护楼栋、房间和床位，查看各床位的使用状态。</p>
        </div>
      </div>
      {catalog.error && (
        <p role="alert" className="dorm-error">
          {catalog.error.message}
        </p>
      )}
      {save.error && (
        <p role="alert" className="dorm-error">
          {save.error.message}
        </p>
      )}
      {catalog.isPending && (
        <p role="status" className="dorm-empty">
          正在加载宿舍台账…
        </p>
      )}
      {catalog.isSuccess && (
        <div className="dorm-module-grid">
          <section className="dorm-card">
            <h2>楼栋与房间</h2>
            <CatalogField
              label="新楼栋名称"
              action="新增楼栋"
              disabled={save.isPending}
              submit={(name, reset) =>
                save.mutate(
                  { path: "/buildings", method: "POST", body: { name } },
                  { onSuccess: reset },
                )
              }
            />
            {building && (
              <>
                <label className="dorm-module-control">
                  选择楼栋
                  <select
                    value={building.id}
                    onChange={(event) => {
                      setBuildingId(event.target.value)
                      setRoomId("")
                    }}
                  >
                    {buildings.map((item) => (
                      <option value={item.id} key={item.id}>
                        {item.name}
                      </option>
                    ))}
                  </select>
                </label>
                <CatalogField
                  key={`${building.id}-${building.name}`}
                  label="楼栋名称"
                  action="保存楼栋"
                  value={building.name}
                  disabled={save.isPending}
                  submit={(name) =>
                    save.mutate({
                      path: `/buildings/${building.id}`,
                      method: "PATCH",
                      body: { name },
                    })
                  }
                />
                <CatalogField
                  label="新房间号"
                  action="新增房间"
                  disabled={save.isPending}
                  submit={(number, reset) =>
                    save.mutate(
                      {
                        path: "/rooms",
                        method: "POST",
                        body: { building_id: building.id, number },
                      },
                      { onSuccess: reset },
                    )
                  }
                />
                {room && (
                  <label className="dorm-module-control">
                    选择房间
                    <select
                      value={room.id}
                      onChange={(event) => setRoomId(event.target.value)}
                    >
                      {building.rooms.map((item) => (
                        <option value={item.id} key={item.id}>
                          {item.number}
                        </option>
                      ))}
                    </select>
                  </label>
                )}
              </>
            )}
          </section>
          <section className="dorm-card">
            <h2>房间与床位</h2>
            {room ? (
              <>
                <CatalogField
                  key={`${room.id}-${room.number}`}
                  label="房间号"
                  action="保存房间"
                  value={room.number}
                  disabled={save.isPending}
                  submit={(number) =>
                    save.mutate({
                      path: `/rooms/${room.id}`,
                      method: "PATCH",
                      body: { number },
                    })
                  }
                />
                <CatalogField
                  key={room.id}
                  label="新床号"
                  action="新增床位"
                  disabled={save.isPending}
                  submit={(number, reset) =>
                    save.mutate(
                      {
                        path: "/beds",
                        method: "POST",
                        body: { room_id: room.id, number },
                      },
                      { onSuccess: reset },
                    )
                  }
                />
                <ul className="dorm-module-list">
                  {room.beds.map((bed) => (
                    <li className="dorm-bed-record" key={bed.id}>
                      <span
                        className={`dorm-status ${bed.occupied ? "dorm-status-working" : bed.active ? "dorm-status-completed" : "dorm-status-pending"}`}
                      >
                        {bed.occupied
                          ? "已入住"
                          : bed.active
                            ? "可分配"
                            : "已停用"}
                      </span>
                      <CatalogField
                        key={bed.number}
                        label={`${bed.number} 号床的床号`}
                        action="保存床号"
                        value={bed.number}
                        disabled={save.isPending}
                        submit={(number) =>
                          save.mutate({
                            path: `/beds/${bed.id}`,
                            method: "PATCH",
                            body: { number },
                          })
                        }
                      />
                      <button
                        type="button"
                        className="dorm-sample"
                        aria-label={`${bed.active ? "停用" : "启用"}${bed.number}号床`}
                        disabled={
                          save.isPending || (bed.active && bed.occupied)
                        }
                        title={bed.occupied ? "请先结束当前入住" : undefined}
                        onClick={() =>
                          save.mutate({
                            path: `/beds/${bed.id}`,
                            method: "PATCH",
                            body: { active: !bed.active },
                          })
                        }
                      >
                        {bed.active ? "停用" : "启用"}
                      </button>
                    </li>
                  ))}
                </ul>
              </>
            ) : (
              <p className="dorm-empty">新增楼栋和房间后，可以维护床位。</p>
            )}
          </section>
        </div>
      )}
    </>
  )
}

export function StayManagement({
  onTransferReview,
}: {
  onTransferReview: () => void
}) {
  const catalog = useCatalog()
  const cache = useQueryClient()
  const students = useQuery({
    queryKey: ["dormStudents"],
    queryFn: () => appApi<Student[]>("/dorms/students"),
  })
  const stays = useQuery({
    queryKey: ["dormStays"],
    queryFn: () => appApi<Stay[]>("/dorms/stays"),
  })
  const [search, setSearch] = useState("")
  const [studentId, setStudentId] = useState("")
  const [buildingId, setBuildingId] = useState("")
  const [roomId, setRoomId] = useState("")
  const [bedId, setBedId] = useState("")
  const [showHistory, setShowHistory] = useState(false)
  const [endingId, setEndingId] = useState<string | null>(null)
  const building = catalog.data?.find((item) => item.id === buildingId)
  const room = building?.rooms.find((item) => item.id === roomId)
  const availableBeds =
    room?.beds.filter((bed) => bed.active && !bed.occupied) ?? []
  const query = search.trim().toLocaleLowerCase()
  const eligible =
    students.data?.filter(
      (student) =>
        !student.has_stay &&
        `${student.name} ${student.email}`.toLocaleLowerCase().includes(query),
    ) ?? []
  const selectedStudent = eligible.some((student) => student.id === studentId)
    ? studentId
    : ""
  const selectedBed = availableBeds.some((bed) => bed.id === bedId) ? bedId : ""
  const shown =
    stays.data?.filter((stay) => showHistory || stay.ended_at === null) ?? []

  const refresh = () =>
    Promise.all(
      [
        "dormCatalog",
        "dormStudents",
        "dormStays",
        "dormResidence",
        "transferReview",
      ].map((key) => cache.invalidateQueries({ queryKey: [key] })),
    )
  const assign = useMutation({
    mutationFn: () =>
      appApi<Stay>(
        "/dorms/stays",
        postJson({ student_id: selectedStudent, bed_id: selectedBed }),
      ),
    onSuccess: () => {
      setStudentId("")
      setBedId("")
      setSearch("")
    },
    onSettled: refresh,
  })
  const end = useMutation({
    mutationFn: (id: string) =>
      appApi<Stay>(`/dorms/stays/${id}/end`, { method: "POST" }),
    onSuccess: () => setEndingId(null),
    onSettled: refresh,
  })

  return (
    <>
      <div className="dorm-page-head">
        <div>
          <h1>入住管理</h1>
          <p>为学生分配空床位，查看当前及历史入住。</p>
        </div>
        <button
          type="button"
          className="dorm-text-button"
          onClick={onTransferReview}
        >
          调宿审核
        </button>
      </div>
      <div className="dorm-module-grid">
        <section className="dorm-card">
          <h2>办理入住</h2>
          <form
            className="dorm-module-form"
            onSubmit={(event) => {
              event.preventDefault()
              assign.mutate()
            }}
          >
            <label>
              查找学生
              <input
                value={search}
                placeholder="姓名或邮箱"
                onChange={(event) => setSearch(event.target.value)}
              />
            </label>
            <label>
              选择学生
              <select
                required
                value={selectedStudent}
                onChange={(event) => setStudentId(event.target.value)}
              >
                <option value="">选择未入住学生</option>
                {eligible.map((student) => (
                  <option key={student.id} value={student.id}>
                    {student.name} · {student.email}
                  </option>
                ))}
              </select>
            </label>
            <div className="dorm-fields">
              <label>
                分配楼栋
                <select
                  required
                  value={buildingId}
                  onChange={(event) => {
                    setBuildingId(event.target.value)
                    setRoomId("")
                    setBedId("")
                  }}
                >
                  <option value="">请选择楼栋</option>
                  {catalog.data?.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                分配房间
                <select
                  required
                  disabled={!building}
                  value={roomId}
                  onChange={(event) => {
                    setRoomId(event.target.value)
                    setBedId("")
                  }}
                >
                  <option value="">请选择房间</option>
                  {building?.rooms.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.number}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <label>
              分配床位
              <select
                required
                disabled={!room}
                value={selectedBed}
                onChange={(event) => setBedId(event.target.value)}
              >
                <option value="">
                  {room && availableBeds.length === 0
                    ? "该房间暂无空床"
                    : "请选择空床"}
                </option>
                {availableBeds.map((bed) => (
                  <option key={bed.id} value={bed.id}>
                    {bed.number} 号床
                  </option>
                ))}
              </select>
            </label>
            {(catalog.error || students.error || assign.error) && (
              <p role="alert" className="dorm-error">
                {(catalog.error || students.error || assign.error)?.message}
              </p>
            )}
            <button
              type="submit"
              className="dorm-primary"
              disabled={assign.isPending || !selectedStudent || !selectedBed}
            >
              确认分配
            </button>
          </form>
        </section>
        <section className="dorm-card">
          <div className="dorm-list-heading">
            <h2>入住记录</h2>
            <button
              type="button"
              className="dorm-text-button"
              onClick={() => setShowHistory(!showHistory)}
            >
              {showHistory ? "仅看当前入住" : "查看历史入住"}
            </button>
          </div>
          {stays.isPending && (
            <p role="status" className="dorm-empty">
              正在加载入住记录…
            </p>
          )}
          {(stays.error || end.error) && (
            <p role="alert" className="dorm-error">
              {(stays.error || end.error)?.message}
            </p>
          )}
          {stays.isSuccess && shown.length === 0 && (
            <p className="dorm-empty">暂无入住记录。</p>
          )}
          <ul className="dorm-module-list">
            {shown.map((stay) => (
              <li className="dorm-stay-record" key={stay.id}>
                <div>
                  <strong>{stay.student_name}</strong>
                  <p>
                    <MapPin size={14} aria-hidden="true" /> {stay.location} ·{" "}
                    {stay.bed_number} 号床
                  </p>
                  <small>
                    {formatDate(stay.started_at)} 入住
                    {stay.ended_at && ` · ${formatDate(stay.ended_at)} 结束`}
                  </small>
                </div>
                {stay.ended_at ? (
                  <span className="dorm-status dorm-status-pending">
                    已结束
                  </span>
                ) : endingId === stay.id ? (
                  <div className="dorm-inline-actions">
                    <button
                      type="button"
                      className="dorm-primary"
                      disabled={end.isPending}
                      onClick={() => end.mutate(stay.id)}
                    >
                      确认结束
                    </button>
                    <button
                      type="button"
                      className="dorm-text-button"
                      onClick={() => setEndingId(null)}
                    >
                      取消
                    </button>
                  </div>
                ) : (
                  <button
                    type="button"
                    className="dorm-text-button"
                    onClick={() => setEndingId(stay.id)}
                  >
                    结束入住
                  </button>
                )}
              </li>
            ))}
          </ul>
        </section>
      </div>
    </>
  )
}
