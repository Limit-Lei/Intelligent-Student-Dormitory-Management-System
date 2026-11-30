# 贵州师范大学学生宿舍管理系统

面向大模型应用开发岗位的全栈简历项目。场景、维修规则和数据均为个人演示资料。

管理员维护楼栋、房间和床位并办理入住。学生查看当前住宿、申请调宿，用宿舍助手查询模拟制度或生成报修草稿，提交后跟进工单。管理员派单，维修人员处理，所有状态变更都有时间线。

## 技术栈

React / TypeScript、FastAPI、SQLModel、Alembic、PostgreSQL + pgvector、LangChain、LangGraph。大模型和向量化分别使用本地 Ollama 的 `qwen3:4b` 和 `qwen3-embedding:0.6b`。应用沿用 FastAPI 官方全栈模板的登录、前后端工程和迁移记录。[模板仓库](https://github.com/fastapi/full-stack-fastapi-template)

原始模板版本为 `f8c6c147b12bb1c4d3253cc1b06f8b5ef81b10dd`，许可见 [LICENSE](LICENSE)。

## 本地启动

安装 uv、Node.js、Ollama，以及可以启动 Linux 容器的 Docker Desktop。Windows 上也可使用 Miniforge 启动原生 PostgreSQL。

在项目根目录运行：

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
uv sync --all-packages
npx --yes bun install --frozen-lockfile
npx --yes bun run --filter frontend build
```

使用 Docker 启动数据库：

```powershell
docker compose -f compose.local.yml up -d --wait db
```

Windows 无法运行 Docker 时，在已配置 Conda 的 PowerShell 中运行下方命令。脚本会安装 PostgreSQL 16.15 与 pgvector 0.8.6，在本机端口 55432 启动，并创建演示库和测试库。原生数据库默认目录为 `%LOCALAPPDATA%\DormRepairNative`。可在 `.env` 中用 `REPAIR_NATIVE_DB_ROOT` 指定纯英文目录，例如 `E:/development/postgresql`。临时覆盖该目录时可传入 `-DataRoot`，Conda 路径可通过 `-CondaExecutable` 指定。[Conda Forge pgvector](https://anaconda.org/conda-forge/pgvector)

```powershell
./scripts/windows-database.ps1
```

打开 Ollama 应用，然后拉取模型。已有模型时会复用本地文件。

```powershell
ollama pull qwen3:4b
ollama pull qwen3-embedding:0.6b
```

在 `backend` 目录运行迁移、初始化演示账号、导入知识库并启动服务：

```powershell
Set-Location backend
uv run --package app alembic upgrade head
uv run --package app python -m app.repair_data seed
uv run --package app python -m app.repair_data index
uv run --package app uvicorn app.main:app --host 127.0.0.1 --port 8000
```

打开 [本地工作台](http://127.0.0.1:8000/)。开发前端时，也可从项目根目录运行 `npx --yes bun run --filter frontend dev` 并打开 [Vite 开发界面](http://localhost:5173/)。接口文档位于 [Swagger UI](http://127.0.0.1:8000/docs)。停止原生数据库时，在根目录运行 `./scripts/windows-database.ps1 -Action Stop`。

### 固定数据演示模式

把 `.env` 中的 `REPAIR_ASSISTANT_MODE` 改为 `demo` 并重启后端。这个模式可跳过 Ollama 拉取和知识库向量化，数据库迁移和演示数据初始化照常执行。学生在「宿舍助手」选择「组合示例」，可体验固定的报修草稿、制度答案与来源。页面显示「固定数据演示」。

| 角色 | 邮箱 |
| --- | --- |
| 学生 | `student@demo.example.com` |
| 管理员 | `admin@demo.example.com` |
| 维修人员 | `worker@demo.example.com` |

演示账号密码均为 `DormDemo2026!`。登录页的角色按钮可直接使用相应账号。完整操作顺序见 [面试演示脚本](docs/demo.md)。

## 住宿、调宿、报修与 RAG

- **宿舍台账** · 管理员维护楼栋、房间及床位。床位停用会保留历史，在住床位先结束入住才可停用。
- **入住管理** · 选择学生和空床位后分配。PostgreSQL 通过两条部分唯一索引保证一名学生最多一条有效入住、一张床位最多一人。管理员可结束入住并查询历史。
- **报修工单** · 新建表单默认带出当前宿舍，地点仍可编辑。提交时保存地点。管理员派单，维修人员更新进度，学生查看处理时间线。
- **调宿** · 学生在「我的住宿 → 我的调宿」选空床、填理由、提交或撤回，在申请记录查看结果。管理员在「入住管理 → 调宿审核」批准或填写说明驳回。批准时立即换床并保留原入住历史。待审核期间保留原床，目标床位仍可分配。原入住结束时，该入住关联的待审核申请失效。
- **宿舍助手** · LangGraph 分流制度问答、报修草稿、双意图、个人页面引导与澄清。LangChain 接入 Ollama 结构化输出、向量化和 pgvector 检索。维修与模拟制度资料按主题检索，返回原文出处。
- **知识库管理** · 管理员在工作台编辑、预览、发布或下架 Markdown 资料。迁移导入 16 份模拟文档。`app.repair_data index` 用于初始化或重建当前发布版索引，日常发布自动更新向量。[完整架构](docs/project-architecture.md)

## 测试与评测

后端和浏览器测试使用独立的 `dorm_repair_test` 数据库。原生 Windows 脚本会创建该库，使用 Docker 时可先从根目录运行 `docker compose -f compose.local.yml exec db createdb -U postgres dorm_repair_test`。

在 `backend` 目录运行：

```powershell
$env:DATABASE_URL = 'postgresql://postgres:replace_with_your_local_db_password@127.0.0.1:55432/dorm_repair_test'
uv run --package app alembic upgrade head
uv run --package app pytest
Remove-Item Env:DATABASE_URL
```

浏览器测试需要先构建前端。在 `backend` 目录用测试数据库启动应用：

```powershell
$env:DATABASE_URL = 'postgresql://postgres:replace_with_your_local_db_password@127.0.0.1:55432/dorm_repair_test'
$env:REPAIR_ASSISTANT_MODE = 'demo'
uv run --package app python -m app.repair_data seed
uv run --package app uvicorn app.main:app --host 127.0.0.1 --port 8001
```

在另一个终端进入 `frontend` 目录运行：

```powershell
npx --yes bun x playwright install chromium
$env:PLAYWRIGHT_BASE_URL = 'http://127.0.0.1:8001'
npx --yes bun x playwright test
```

要验证真实模型，先在测试库运行 `app.repair_data index`，再将测试应用的 `REPAIR_ASSISTANT_MODE` 改为 `ollama` 并重启。

在已导入知识库的环境，从 `backend` 目录运行以下命令复现本地模型评测：

```powershell
uv run --package app python -m app.repair_evaluation
```

评测集包含 24 道有答案题和 6 道资料不足题。两组使用同一个生成模型。事实覆盖以预设关键词组统计，引用正确以预标注章节统计。完整的回答、检索得分和引用见 [30 题评测结果](backend/evaluation/results.json)。

### 扩展前的报修基线（2026-11-28）

| 指标 | 直接回答 | pgvector RAG |
| --- | ---: | ---: |
| Top-3 检索命中 | — | 24/24 |
| 返回引用匹配预标注章节 | — | 23/23 |
| 有答案题引用覆盖 | — | 23/24 |
| 命中全部预设事实关键词组 | 3/24 | 18/24 |
| 对资料不足题给出明确提示 | 1/6 | 6/6 |

Q24 检索到了「多处故障分别填单」的对应章节，但模型仍返回资料不足。Q13 回答了要填写床位号，遗漏了停止使用受影响床位的提示。Q06 把用户未说明的插座状态写成了「无异常现象」。Q11 使用了「不要用很大力」，表达与原意一致，关键词规则仍判定该题未命中。

本次阈值在同一套模拟题上调整，数据用于本地演示与回归验证。业务测试覆盖空床冲突、床位停用、并发调宿审批、退宿时调宿失效、双意图及个人页面引导。浏览器测试覆盖报修和调宿的完整流程。
