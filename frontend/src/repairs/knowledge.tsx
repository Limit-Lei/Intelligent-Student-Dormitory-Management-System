import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useState } from "react"
import Markdown from "react-markdown"
import { appApi, formatDate, postJson } from "./api"

const root = "/knowledge"
const topics = { policy: "宿舍制度", maintenance: "维修指引" }
type Topic = keyof typeof topics
type Draft = { title: string; topic: Topic; markdown: string }
type Document = Draft & {
  id: string
  revision: number
  updated_at: string
  published_at: string | null
  published_title: string | null
  published_topic: Topic | null
  published_markdown: string | null
  job_id: string | null
  error: string | null
  active: boolean
}
type Hit = {
  id: string
  title: string
  section: string
  text: string
  similarity: number
  included: boolean
  filtered_reason: string | null
}

const emptyDraft: Draft = { title: "", topic: "policy", markdown: "" }
function status(doc: Document) {
  if (doc.job_id) return "发布中"
  if (doc.error) return "发布失败"
  if (doc.active) return "已发布"
  return doc.published_at ? "已下架" : "草稿"
}

function TopicSelect({
  id,
  value,
  onChange,
}: {
  id: string
  value: Topic
  onChange: (topic: Topic) => void
}) {
  return (
    <select
      id={id}
      value={value}
      onChange={(event) => onChange(event.target.value as Topic)}
    >
      <option value="policy">宿舍制度</option>
      <option value="maintenance">维修指引</option>
    </select>
  )
}

function Preview({ markdown }: { markdown: string }) {
  return (
    <div className="dorm-knowledge-preview">
      <Markdown skipHtml>{markdown}</Markdown>
    </div>
  )
}

function Editor({
  doc,
  onCreated,
}: {
  doc?: Document
  onCreated: (id: string) => void
}) {
  const cache = useQueryClient()
  const [local, setLocal] = useState<Draft & { revision: number }>()
  const draft = local ?? doc ?? emptyDraft
  const dirty = Boolean(local)
  const stale = Boolean(local && local.revision !== doc?.revision && doc)
  const change = (value: Partial<Draft>) =>
    setLocal({
      ...draft,
      ...value,
      revision: local?.revision ?? doc?.revision ?? 1,
    })

  const mutation = useMutation({
    mutationFn: (action: "save" | "publish" | "take-down") => {
      const id = doc ? encodeURIComponent(doc.id) : ""
      if (action !== "save" && doc) {
        return appApi<Document>(
          `${root}/${action}/${id}`,
          postJson({ revision: doc.revision }),
        )
      }
      const body = {
        title: draft.title,
        topic: draft.topic,
        markdown: draft.markdown,
      }
      return doc
        ? appApi<Document>(`${root}/${id}`, {
            ...postJson({ ...body, revision: local?.revision ?? doc.revision }),
            method: "PUT",
          })
        : appApi<Document>(`${root}/`, postJson(body))
    },
    onSuccess: (updated, action) => {
      cache.setQueryData<Document[]>(["knowledgeDocs"], (previous) =>
        previous?.some((item) => item.id === updated.id)
          ? previous.map((item) => (item.id === updated.id ? updated : item))
          : [...(previous ?? []), updated],
      )
      if (action === "save") setLocal(undefined)
      if (!doc) onCreated(updated.id)
    },
    onSettled: () => cache.invalidateQueries({ queryKey: ["knowledgeDocs"] }),
  })

  const locked = mutation.isPending || Boolean(doc?.job_id)
  return (
    <section className="dorm-card">
      <h2>{doc ? "编辑草稿" : "新建资料"}</h2>
      {doc && (
        <p>
          {status(doc)} · 草稿更新于 {formatDate(doc.updated_at)}
        </p>
      )}
      <form
        className="dorm-module-form"
        onSubmit={(event) => {
          event.preventDefault()
          if (!locked && !stale && draft.title.trim()) mutation.mutate("save")
        }}
      >
        <fieldset className="dorm-module-form" disabled={locked}>
          <label>
            标题
            <input
              required
              maxLength={160}
              value={draft.title}
              onChange={(event) => change({ title: event.target.value })}
            />
          </label>
          <label htmlFor="knowledge-draft-topic">
            分类
            <TopicSelect
              id="knowledge-draft-topic"
              value={draft.topic}
              onChange={(topic) => change({ topic })}
            />
          </label>
          <label>
            Markdown 正文
            <textarea
              rows={10}
              maxLength={40000}
              value={draft.markdown}
              onChange={(event) => change({ markdown: event.target.value })}
            />
          </label>
        </fieldset>
        <details className="dorm-citation">
          <summary>草稿预览</summary>
          <Preview markdown={draft.markdown} />
        </details>
        {stale && doc && local && (
          <div className="dorm-answer" role="status">
            <p>
              其他管理员已更新草稿，你的输入仍保留。查看最新草稿后可合并并保存。
            </p>
            <details className="dorm-citation">
              <summary>查看最新草稿</summary>
              <strong>
                {doc.title} · {topics[doc.topic]}
              </strong>
              <Preview markdown={doc.markdown} />
            </details>
            <button
              type="button"
              className="dorm-text-button"
              onClick={() => {
                mutation.reset()
                setLocal({ ...local, revision: doc.revision })
              }}
            >
              保留当前内容并继续编辑
            </button>
          </div>
        )}
        <div className="dorm-inline-actions">
          <button
            type="submit"
            className="dorm-primary"
            disabled={locked || stale || !dirty || !draft.title.trim()}
          >
            保存草稿
          </button>
          {doc && (
            <button
              type="button"
              className="dorm-sample"
              disabled={locked || dirty}
              onClick={() => mutation.mutate("publish")}
            >
              {doc.error ? "重试发布" : "发布草稿"}
            </button>
          )}
          {doc?.active && (
            <button
              type="button"
              className="dorm-text-button"
              disabled={locked || dirty}
              onClick={() => mutation.mutate("take-down")}
            >
              下架
            </button>
          )}
        </div>
      </form>
      {mutation.error && (
        <p role="alert" className="dorm-error">
          {mutation.error.message}
        </p>
      )}
      {doc?.error && (
        <p role="alert" className="dorm-error">
          {doc.error}
        </p>
      )}
      {doc?.published_at && (
        <details className="dorm-citation">
          <summary>
            {doc.active ? "当前发布版" : "上次发布版"} ·{" "}
            {formatDate(doc.published_at)}
          </summary>
          <strong>
            {doc.published_title} ·{" "}
            {doc.published_topic && topics[doc.published_topic]}
          </strong>
          <Preview markdown={doc.published_markdown ?? ""} />
        </details>
      )}
    </section>
  )
}

function RetrievalTest() {
  const [question, setQuestion] = useState("")
  const [topic, setTopic] = useState<Topic>("policy")
  const test = useMutation({
    mutationFn: () =>
      appApi<Hit[]>(`${root}/retrieve`, postJson({ question, topic })),
  })
  return (
    <section className="dorm-card dorm-module-card">
      <h2>检索测试</h2>
      <form
        className="dorm-module-form"
        onSubmit={(event) => {
          event.preventDefault()
          if (question.trim() && !test.isPending) test.mutate()
        }}
      >
        <label htmlFor="knowledge-test-topic">
          检索分类
          <TopicSelect
            id="knowledge-test-topic"
            value={topic}
            onChange={setTopic}
          />
        </label>
        <label>
          测试问题
          <input
            required
            maxLength={1000}
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
          />
        </label>
        <button
          type="submit"
          className="dorm-primary"
          disabled={test.isPending || !question.trim()}
        >
          {test.isPending ? "检索中…" : "运行检索"}
        </button>
      </form>
      {test.error && (
        <p role="alert" className="dorm-error">
          {test.error.message}
        </p>
      )}
      {test.data?.length === 0 && (
        <p className="dorm-empty">该分类暂无检索结果。</p>
      )}
      {test.data && (
        <ul className="dorm-module-list">
          {test.data.map((hit) => (
            <li key={hit.id}>
              <strong>
                {hit.title} · {hit.section}
              </strong>
              <p>
                相似度 {hit.similarity.toFixed(3)} ·{" "}
                {hit.included ? "进入模型上下文" : hit.filtered_reason}
              </p>
              <Preview markdown={hit.text} />
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}

export function KnowledgePanel() {
  const [selected, setSelected] = useState<string | null>(null)
  const [view, setView] = useState<"docs" | "test">("docs")
  const docs = useQuery({
    queryKey: ["knowledgeDocs"],
    queryFn: () => appApi<Document[]>(`${root}/`),
    refetchInterval: (query) =>
      query.state.data?.some((doc) => doc.job_id) ? 1200 : false,
  })
  const doc = docs.data?.find((item) => item.id === selected)

  return (
    <>
      <div className="dorm-page-head">
        <h1>知识库管理</h1>
        <div className="dorm-inline-actions">
          <button
            type="button"
            className="dorm-sample"
            aria-pressed={view === "docs"}
            onClick={() => setView("docs")}
          >
            文档管理
          </button>
          <button
            type="button"
            className="dorm-sample"
            aria-pressed={view === "test"}
            onClick={() => setView("test")}
          >
            检索测试
          </button>
        </div>
      </div>
      <div hidden={view !== "docs"}>
        <div className="dorm-module-grid">
          <section className="dorm-card">
            <div className="dorm-inline-actions">
              <h2>知识文档</h2>
              <button
                type="button"
                className="dorm-text-button"
                onClick={() => setSelected(null)}
              >
                新建资料
              </button>
            </div>
            {docs.isPending && <p role="status">正在加载文档…</p>}
            {docs.error && (
              <p role="alert" className="dorm-error">
                {docs.error.message}
              </p>
            )}
            <ul className="dorm-module-list">
              {docs.data?.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    className="dorm-text-button"
                    aria-pressed={selected === item.id}
                    onClick={() => setSelected(item.id)}
                  >
                    {item.title}
                  </button>
                  <p>
                    {topics[item.topic]} · {status(item)}
                  </p>
                </li>
              ))}
            </ul>
          </section>
          <Editor key={selected ?? "new"} doc={doc} onCreated={setSelected} />
        </div>
      </div>
      {view === "test" && <RetrievalTest />}
    </>
  )
}
