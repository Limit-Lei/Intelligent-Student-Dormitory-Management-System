import { useMutation } from "@tanstack/react-query"
import { BookOpen, ClipboardPenLine, Sparkles } from "lucide-react"
import { useState } from "react"
import {
  type Assistance,
  appApi,
  categories,
  type Draft,
  postJson,
} from "./api"

type Destination = "housing" | "tickets" | "transfers"
const destinationLabels: Record<Destination, string> = {
  housing: "打开我的住宿",
  tickets: "打开我的报修",
  transfers: "打开我的调宿",
}
type KnowledgeAnswer = Pick<Assistance, "answer" | "citations">

interface Reply {
  repair: Assistance | null
  policy: KnowledgeAnswer | null
  navigate_to: Destination | null
  clarification: string | null
}

function CitationList({ citations }: Pick<KnowledgeAnswer, "citations">) {
  return citations.map((citation) => (
    <details key={citation.id} className="dorm-citation">
      <summary>
        {citation.title} · {citation.section}
      </summary>
      <p>{citation.excerpt}</p>
    </details>
  ))
}

const examples = {
  报修示例: "洗手池下面漏水，从昨晚开始。",
  制度示例: "退宿要带什么材料？",
  组合示例: "帮我报修洗手池漏水，顺便问一下退宿要带什么材料",
}

export function AssistantPanel({
  onReport,
  onNavigate,
}: {
  onReport: (draft?: Draft) => void
  onNavigate: (view: Destination) => void
}) {
  const [text, setText] = useState("")
  const ask = useMutation({
    mutationFn: (message: string) =>
      appApi<Reply>("/dorm-assistant", postJson({ text: message })),
  })
  const result = ask.data
  const repair = result?.repair
  const destination = result?.navigate_to
  return (
    <>
      <div className="dorm-page-head">
        <div>
          <h1>宿舍助手</h1>
          <p>咨询宿舍制度，或描述故障生成报修草稿。</p>
        </div>
      </div>
      <section className="dorm-card dorm-module-card">
        <form
          className="dorm-module-form"
          onSubmit={(event) => {
            event.preventDefault()
            ask.mutate(text.trim())
          }}
        >
          <label>
            宿舍问题或故障描述
            <textarea
              required
              rows={4}
              maxLength={1000}
              value={text}
              placeholder="例如，退宿要带什么材料？"
              onChange={(event) => setText(event.target.value)}
            />
          </label>
          <div className="dorm-inline-actions">
            {Object.entries(examples).map(([label, sample]) => (
              <button
                key={label}
                type="button"
                className="dorm-sample"
                disabled={ask.isPending}
                onClick={() => setText(sample)}
              >
                {label}
              </button>
            ))}
          </div>
          <button
            type="submit"
            className="dorm-primary"
            disabled={!text.trim() || ask.isPending}
          >
            <Sparkles size={17} aria-hidden="true" />{" "}
            {ask.isPending ? "正在处理…" : "发送给助手"}
          </button>
        </form>
        {ask.error && (
          <>
            <p className="dorm-error" role="alert">
              {ask.error.message}
            </p>
            <button
              type="button"
              className="dorm-text-button"
              onClick={() => onReport()}
            >
              手动填写报修
            </button>
          </>
        )}
        {result?.clarification && (
          <p className="dorm-answer" role="status">
            {result.clarification}
          </p>
        )}
        {destination && (
          <div className="dorm-answer">
            <p>可以在你的账号页面查看这项信息。</p>
            <button
              type="button"
              className="dorm-text-button"
              onClick={() => onNavigate(destination)}
            >
              {destinationLabels[destination]}
            </button>
          </div>
        )}
      </section>
      {(repair || result?.policy) && (
        <div className="dorm-module-grid" aria-live="polite">
          {repair && (
            <section className="dorm-card">
              <div className="dorm-card-heading">
                <span className="dorm-section-icon dorm-section-teal">
                  <ClipboardPenLine size={21} aria-hidden="true" />
                </span>
                <div>
                  <h2>报修草稿</h2>
                  <p>{repair.draft.description}</p>
                </div>
              </div>
              <dl className="dorm-detail-meta">
                <div>
                  <dt>故障地点</dt>
                  <dd>{repair.draft.location || "待补充"}</dd>
                </div>
                <div>
                  <dt>故障分类</dt>
                  <dd>{categories[repair.draft.category]}</dd>
                </div>
                <div>
                  <dt>发现时间</dt>
                  <dd>{repair.draft.discovered_at || "待补充"}</dd>
                </div>
              </dl>
              <h3>维修指引</h3>
              <p className="dorm-answer-copy">{repair.answer}</p>
              <CitationList citations={repair.citations} />
              <button
                type="button"
                className="dorm-primary dorm-use-draft"
                onClick={() => onReport(repair.draft)}
              >
                编辑报修草稿
              </button>
            </section>
          )}
          {result?.policy && (
            <section className="dorm-card">
              <div className="dorm-card-heading">
                <span className="dorm-section-icon dorm-section-blue">
                  <BookOpen size={21} aria-hidden="true" />
                </span>
                <div>
                  <h2>制度答案</h2>
                </div>
              </div>
              <p className="dorm-answer-copy">{result.policy.answer}</p>
              <CitationList citations={result.policy.citations} />
            </section>
          )}
        </div>
      )}
    </>
  )
}
