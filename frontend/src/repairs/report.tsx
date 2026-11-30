import { useMutation } from "@tanstack/react-query"
import { Send } from "lucide-react"
import { useState } from "react"
import {
  categories,
  postJson,
  repairApi,
  type Category,
  type Draft,
  type Ticket,
} from "./api"

const emptyDraft: Draft = {
  location: null,
  category: "other",
  description: "",
  discovered_at: null,
}

export function ReportPanel({
  initialDraft,
  defaultLocation,
  onCreated,
}: {
  initialDraft?: Draft
  defaultLocation?: string
  onCreated: (ticket: Ticket) => void
}) {
  const [draft, setDraft] = useState<Draft>(initialDraft ?? emptyDraft)
  const location = draft.location ?? defaultLocation ?? ""
  const create = useMutation({
    mutationFn: () =>
      repairApi<Ticket>(
        "/",
        postJson({
          ...draft,
          location: location.trim(),
          discovered_at: draft.discovered_at?.trim() || null,
        }),
      ),
    onSuccess: onCreated,
  })

  return (
    <section className="dorm-card dorm-module-card">
      <form
        className="dorm-ticket-form"
        onSubmit={(event) => {
          event.preventDefault()
          create.mutate()
        }}
      >
        <div className="dorm-fields">
          <label>
            宿舍位置 <span aria-hidden="true">*</span>
            <input
              value={location}
              required
              maxLength={120}
              placeholder="例：3号楼502或2号楼公共洗衣房"
              onChange={(event) =>
                setDraft({ ...draft, location: event.target.value })
              }
            />
          </label>
          <label>
            故障分类
            <select
              value={draft.category}
              onChange={(event) =>
                setDraft({ ...draft, category: event.target.value as Category })
              }
            >
              {Object.entries(categories).map(([id, label]) => (
                <option key={id} value={id}>
                  {label}
                </option>
              ))}
            </select>
          </label>
        </div>
        <label>
          故障描述 <span aria-hidden="true">*</span>
          <textarea
            value={draft.description}
            required
            maxLength={1000}
            rows={4}
            placeholder="填写故障现象及影响范围"
            onChange={(event) =>
              setDraft({ ...draft, description: event.target.value })
            }
          />
        </label>
        <label>
          发现时间 <small>选填</small>
          <input
            value={draft.discovered_at ?? ""}
            maxLength={100}
            placeholder="例：昨晚 9 点左右"
            onChange={(event) =>
              setDraft({ ...draft, discovered_at: event.target.value })
            }
          />
        </label>
        {create.error && (
          <p className="dorm-error" role="alert">
            {create.error.message}
          </p>
        )}
        <div className="dorm-form-footer">
          <button
            type="submit"
            className="dorm-primary"
            disabled={
              create.isPending || !location.trim() || !draft.description.trim()
            }
          >
            <Send size={16} aria-hidden="true" />
            {create.isPending ? "正在提交…" : "提交报修"}
          </button>
        </div>
      </form>
    </section>
  )
}
