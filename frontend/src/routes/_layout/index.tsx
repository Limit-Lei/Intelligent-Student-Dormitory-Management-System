import { createFileRoute } from "@tanstack/react-router"
import { DormWorkspace } from "@/repairs/workspace"

export const Route = createFileRoute("/_layout/")({
  component: DormWorkspace,
  head: () => ({ meta: [{ title: "学生宿舍管理 · 贵州师范大学场景演示" }] }),
})
