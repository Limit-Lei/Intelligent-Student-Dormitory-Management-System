# 贵州师范大学学生宿舍管理系统

## 1. 项目说明

本项目以高校学生宿舍服务为场景，包含宿舍台账、入住管理、学生住宿查询、调宿、宿舍助手和报修工单。账号、宿舍和制度资料均为模拟数据，用于个人简历和功能演示。

| 角色 | 首页与模块 |
| --- | --- |
| 学生 | 我的住宿、我的调宿、宿舍助手、我的报修 |
| 管理员 | 入住管理、调宿审核、宿舍台账、报修工单 |
| 维修人员 | 我的维修任务 |

管理员为已有学生账号选择空床位。学生可以查看当前住宿，发起报修时会默认填入楼栋和房号。管理员也可以结束入住，释放床位。正式工单独立跟踪派单和完工，保留提交时填写的故障地点。

## 2. 总体架构

```mermaid
flowchart LR
    UI["React 工作台"] -->|"HTTP /api/v1 · JWT"| API["FastAPI"]
    API --> H["住宿台账、入住与调宿"]
    API --> T["报修工单"]
    API --> G["LangGraph 宿舍助手"]
    H --> PG[("PostgreSQL + pgvector")]
    T --> PG
    G --> L["LangChain 模型与检索"]
    L --> O["Ollama 生成与向量化"]
    L --> PG
    M["模拟制度与维修 Markdown"] --> I["导入命令"]
    I --> L
    I --> PG
```

前端使用 React、TypeScript、Vite 和 TanStack Router/Query。FastAPI 负责 JWT 认证和角色授权，SQLModel 操作业务库，Alembic 管理迁移。开发时 Vite 的 `5173` 端口代理 API 到 `8000`。构建后的工作台也由 FastAPI 在 `8000` 提供。本机 PostgreSQL 监听 `55432`，Ollama 监听 `11434`。[Vite 配置](../frontend/vite.config.ts) · [FastAPI 入口](../backend/app/main.py)

## 3. 台账与入住规则

- 楼栋、房间和床位分别维护。楼栋名称全库唯一，同一楼栋下房号唯一，同一房间下床号唯一。
- 管理员按姓名或邮箱查找学生，按楼栋和房间筛选空闲且已启用的床位。指派时锁定床位行。数据库使用两条部分唯一索引保证同一个学生或床位各自只有一条有效入住记录。发生冲突时返回 `409`。
- 管理员结束入住时记录操作人和时间。床位再次可分配，历史保留分配时的楼栋、房间和床号。在住床位需要先办理结束入住才能停用，停用后可重新启用。
- 学生端只查询当前登录学生的入住。报修表单默认填入当前宿舍，并允许学生填写公共区域等实际故障点。结束入住后仍可查询之前提交的工单。

| 数据表 | 用途 |
| --- | --- |
| `dorm_building` / `dorm_room` / `dorm_bed` | 楼栋到床位的三级台账，床位额外记录启用状态 |
| `dorm_stay` | 学生、床位、入住和结束时间、经办人及分配地点快照 |
| `dorm_transfer` | 申请人、原入住、目标床位、新入住、地点快照、理由和处理记录 |
| `user` / `user_repair_role` | 账号和角色 |
| `repair_ticket` / `repair_event` | 工单地点、状态和操作时间线 |
| `repair_knowledge_chunk` | 文档片段、主题、引用文本和 1024 维向量 |

[住宿 API 与并发校验](../backend/app/api/routes/dorms.py) · [入住模型](../backend/app/dorm_models.py) · [数据库迁移](../backend/app/alembic/versions/62bf5aa18734_add_dorm_management.py)

### 调宿规则与并发

- 学生必须有有效入住，选择其他空床位并填写理由。同一房间的其他空床可选。部分唯一索引保证每名学生最多一条待审核申请。待审核期间可撤回并重新申请。
- 待审核记录保留原入住，多个学生可以申请同一目标。审批按原入住、申请、目标床位的顺序加锁，再检查床位状态。审批成功在同一事务中结束原入住、创建新入住并标记已批准，三处使用同一生效时间。
- 目标床位停用或已占用时返回 `409`，原入住和待审核状态保留。管理员可重试或填写原因驳回，学生可撤回后改选。
- 结束入住时锁定原入住，在同一事务内将关联的待审核申请标记为已失效。调宿记录保留申请时间、处理时间和处理说明，学生通过申请记录查看。

[调宿接口](../backend/app/api/routes/dorm_transfers.py) · [调宿表迁移](../backend/app/alembic/versions/ef732bb278d0_add_dorm_transfers.py)

## 4. 报修模块

学生填写或编辑草稿后提交。后端在同一事务里写入工单及首条事件。管理员为待派单工单派单，维修人员处理分配到自己的工单。每次流转写入一条事件，详情页显示完整时间线。

```mermaid
flowchart LR
    P["待派单"] -->|"管理员派单"| A["已派单"]
    A -->|"维修人员开始处理"| W["处理中"]
    W -->|"维修人员标记完成"| D["已完成"]
```

学生可查看自己的工单，维修人员可查看分配给自己的工单，管理员负责全局查看和派单。[报修路由](../backend/app/api/routes/repairs.py)

## 5. LangChain、LangGraph 与知识库

### 知识库管理

Alembic 一次性导入随项目提供的 Markdown，保留 `policy/transfer#1` 等引用 ID。`knowledge_document` 保存草稿、编辑版本号、当前发布快照和发布任务状态。草稿按二级标题切分，发布期间旧索引可继续查询。Ollama 生成向量成功后，同一 PostgreSQL 事务替换片段和发布快照。失败或重启中断会保留草稿与旧版，可重试。下架删除活跃索引并保留文档记录。

管理员可运行检索测试，查看候选相似度以及哪些片段通过了与学生助手相同的检索门槛。后台发布在 FastAPI 服务进程中运行，页面关闭后继续执行。新环境运行 `app.repair_data index` 为初始发布快照生成索引。

### LangChain

- `ChatOllama` 调用本地 `qwen3:4b`，使用 Pydantic Schema 约束意图分类、工单草稿和带引用回答。
- `OllamaEmbeddings` 调用 `qwen3-embedding:0.6b`。导入命令按 Markdown 二级标题切分，保存片段与向量。现有维修资料有 24 个片段，模拟制度资料有 8 个片段。
- 自定义 LangChain `BaseRetriever` 在现有 pgvector 表执行主题过滤和余弦 Top-3 检索。最高相似度达到 `0.62` 后保留分数至少为 `0.45` 的片段。后端校验模型返回的引用 ID，从本次检索结果组装标题、章节和原文。

[LangChain 检索与模型实现](../backend/app/repair_ai.py) · [维修知识](../backend/app/knowledge/) · [模拟制度](../backend/app/knowledge/policies/)

### LangGraph

```mermaid
flowchart LR
    S["学生输入"] --> R{"识别意图"}
    R -->|"报修或双意图"| D["报修草稿与维修指引"]
    R -->|"制度"| P["制度答复与引用"]
    D -->|"双意图"| P
    D -->|"仅报修"| E["返回页面"]
    P --> E
    R -->|"查询本人住宿、报修或调宿"| L["引导对应业务页面"]
    R -->|"信息不明确"| Q["追问一句"]
    L --> E
    Q --> E
```

组合示例「帮我报修洗手池漏水，顺便问一下退宿要带什么材料」会在一个响应里返回可编辑草稿和制度答案。学生可以把草稿带到报修表单，确认后提交。询问调宿制度时，助手通过 LangGraph 进入制度分支，使用 LangChain 检索模拟调宿文档并附上引用。个人调宿进度经「打开我的调宿」跳转至账号页面查看。申请、撤回和审批由业务接口处理。证据不足时返回资料不足提示。模型服务不可用时，学生仍可从报修表单手动提交。

[LangGraph 定义](../backend/app/dorm_assistant.py) · [助手接口](../backend/app/api/routes/dorm_assistant.py)

## 6. 主要接口

| 方法和路径 | 用途 |
| --- | --- |
| `POST /api/v1/login/access-token` | 获取 JWT |
| `GET /api/v1/dorms/me` | 查询当前学生住宿 |
| `GET /api/v1/dorms/catalog` | 查询楼栋、房间、床位及占用状态 |
| `POST /api/v1/dorms/buildings` / `rooms` / `beds` | 新增台账记录 |
| `GET /api/v1/dorms/students` | 查找学生 |
| `GET /api/v1/dorms/stays` | 查询当前和历史入住 |
| `POST /api/v1/dorms/stays` | 分配床位 |
| `POST /api/v1/dorms/stays/{stay_id}/end` | 结束入住 |
| `PATCH /api/v1/dorms/beds/{bed_id}` | 修改床号或调整启用状态 |
| `GET /api/v1/dorm-transfers/available` / `mine` | 学生查询可选床位和个人申请 |
| `POST /api/v1/dorm-transfers/` | 学生提交申请 |
| `GET /api/v1/dorm-transfers/` | 管理员查看调宿申请 |
| `POST /api/v1/dorm-transfers/{transfer_id}/withdraw` / `approve` / `reject` | 学生撤回，管理员批准或驳回 |
| `POST /api/v1/dorm-assistant` | 统一问答、草稿和个人页面引导 |
| `GET /api/v1/repairs/` / `POST /api/v1/repairs/` | 查看工单列表、创建工单 |

接口入参、返回结构和完整路径见本机 [Swagger UI](http://127.0.0.1:8000/docs)。

## 7. 启动、演示与验证

已有依赖和数据库时，在 PowerShell 启动后端：

```powershell
Set-Location 'E:\resume-project'
.\scripts\windows-database.ps1
Set-Location backend
uv run --package app uvicorn app.main:app --host 127.0.0.1 --port 8000
```

在另一个 PowerShell 窗口启动开发前端：

```powershell
Set-Location 'E:\resume-project'
npx --yes bun run --filter frontend dev
```

Windows 本机数据库位于 `E:\development\postgresql`。升级已有项目时，先安装新依赖，再运行 Alembic 迁移、演示数据初始化和知识库导入。真实模型模式使用本地 Ollama，固定数据模式通过 `REPAIR_ASSISTANT_MODE=demo` 启用。[启动与升级步骤](../README.md#本地启动)

关键验收覆盖一床一人、一人一床、在住床位停用限制、结束入住保留历史、双意图答复、个人页面引导、报修地点预填和历史工单追踪，同时覆盖调宿换床、并发审批和退宿触发失效。旧版报修评测数据可用于对照回归。[调宿测试](../backend/tests/api/routes/test_dorm_transfers.py) · [入住测试](../backend/tests/api/routes/test_dorms.py) · [助手测试](../backend/tests/api/routes/test_dorm_assistant.py) · [浏览器测试](../frontend/tests/repairs.spec.ts) · [面试演示脚本](demo.md)
