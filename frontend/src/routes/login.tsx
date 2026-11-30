import { createFileRoute, redirect } from "@tanstack/react-router"
import { KeyRound, Wrench } from "lucide-react"
import { useState } from "react"
import useAuth, { isLoggedIn } from "@/hooks/useAuth"
import { demoAccounts, demoPassword, roles, type Role } from "@/repairs/api"
import { Brand } from "@/repairs/workspace"

export const Route = createFileRoute("/login")({
  component: Login,
  beforeLoad: () => {
    if (isLoggedIn()) throw redirect({ to: "/" })
  },
  head: () => ({ meta: [{ title: "登录 · 学生宿舍管理" }] }),
})

function Login() {
  const { loginMutation } = useAuth()
  const [username, setUsername] = useState("")
  const [password, setPassword] = useState("")

  return (
    <main className="dorm-login">
      <div className="dorm-login-shell">
        <section className="dorm-login-intro">
          <Brand />
          <div>
            <span className="dorm-login-mark"><Wrench strokeWidth={1.45} size={44} aria-hidden="true" /></span>
            <h1>学生宿舍管理<br />服务工作台</h1>
            <p>查看住宿、咨询制度、跟进报修。</p>
          </div>
          <span>个人项目 · 模拟数据</span>
        </section>
        <section className="dorm-login-form" aria-labelledby="login-title">
          <span className="dorm-section-icon dorm-section-teal"><KeyRound size={21} aria-hidden="true" /></span>
          <h2 id="login-title">登录工作台</h2>
          <p>输入邮箱和密码，或选择演示角色。</p>
          <form onSubmit={(event) => { event.preventDefault(); loginMutation.mutate({ username, password }) }}>
            <label>邮箱
              <input type="email" autoComplete="username" required data-testid="email-input" value={username}
                onChange={(event) => setUsername(event.target.value)} placeholder="name@example.com" />
            </label>
            <label>密码
              <input type="password" autoComplete="current-password" required data-testid="password-input" value={password}
                onChange={(event) => setPassword(event.target.value)} placeholder="输入密码" />
            </label>
            {loginMutation.isError && <p className="dorm-error" role="alert">登录失败，请检查账号和密码。</p>}
            <button type="submit" className="dorm-primary" disabled={loginMutation.isPending}>
              {loginMutation.isPending ? "正在登录…" : "登录"}
            </button>
          </form>
          <div className="dorm-login-demos">
            <h3>演示账号</h3>
            <div>
              {(Object.keys(demoAccounts) as Role[]).map((role) => (
                <button key={role} type="button" disabled={loginMutation.isPending} onClick={() => {
                  setUsername(demoAccounts[role])
                  setPassword(demoPassword)
                  loginMutation.mutate({ username: demoAccounts[role], password: demoPassword })
                }}>{roles[role]}</button>
              ))}
            </div>
          </div>
        </section>
      </div>
    </main>
  )
}
