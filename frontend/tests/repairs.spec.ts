import { expect, type Page, test } from "@playwright/test"

async function enter(page: Page, role: "学生" | "管理员" | "维修人员") {
  await page.goto("/login")
  await page.getByRole("button", { name: role, exact: true }).click()
  await expect(page.getByRole("button", { name: "退出登录" })).toBeVisible()
}

async function leave(page: Page) {
  await page.getByRole("button", { name: "退出登录" }).click()
  await expect(page.getByRole("heading", { name: "登录工作台" })).toBeVisible()
}

test("办理入住后学生可组合问答和报修，工单独立跟踪", async ({ page }) => {
  test.setTimeout(180_000)
  const description = `洗手池下方漏水 · 流程测试 ${Date.now()}`

  await enter(page, "管理员")
  await page.getByLabel("查找学生").fill("student@demo")
  await page
    .getByLabel("选择学生")
    .selectOption({ label: "林同学 · student@demo.example.com" })
  await page.getByLabel("分配楼栋").selectOption({ label: "3号楼" })
  await page.getByLabel("分配房间").selectOption({ label: "502" })
  await page.getByLabel("分配床位").selectOption({ label: "1 号床" })
  await page.getByRole("button", { name: "确认分配" }).click()
  await expect(page.getByRole("button", { name: "结束入住" })).toBeVisible()
  await leave(page)

  await enter(page, "学生")
  await expect(page.getByRole("heading", { name: "我的住宿" })).toBeVisible()
  await expect(page.getByText("502", { exact: true })).toBeVisible()
  await page.getByRole("button", { name: "宿舍助手", exact: true }).click()
  await page.getByRole("button", { name: "组合示例" }).click()
  await page.getByRole("button", { name: "发送给助手" }).click()
  await expect(page.getByRole("heading", { name: "报修草稿" })).toBeVisible({
    timeout: 150_000,
  })
  await expect(page.getByRole("heading", { name: "制度答案" })).toBeVisible()
  await expect(page.getByText(/退宿需携带的材料/)).toBeVisible()
  await expect(page.getByText("洗手池漏水 · 洗手池下方渗漏")).toBeVisible()

  await page.getByRole("button", { name: "编辑报修草稿" }).click()
  await expect(page.getByLabel("宿舍位置")).toHaveValue("3号楼502")
  await expect(page.getByLabel("故障分类")).toHaveValue("plumbing")
  await page.getByLabel("宿舍位置").fill("3号楼502 门口洗手池")
  await page.getByLabel("故障描述").fill(description)
  await page.getByRole("button", { name: "提交报修" }).click()
  const dialog = page.getByRole("dialog")
  await expect(dialog.getByRole("heading", { name: description })).toBeVisible()
  await dialog.getByRole("button", { name: "关闭详情" }).click()
  await leave(page)

  await enter(page, "管理员")
  await page.getByRole("button", { name: "结束入住" }).click()
  await page.getByRole("button", { name: "确认结束" }).click()
  await page.getByRole("button", { name: "查看历史入住" }).click()
  const latestStay = page
    .getByRole("listitem")
    .filter({
      has: page.getByText("3号楼502 · 1 号床", { exact: true }),
    })
    .first()
  await expect(latestStay.getByText("已结束", { exact: true })).toBeVisible()
  await page.getByRole("button", { name: "报修工单", exact: true }).click()
  await page.getByRole("button", { name: new RegExp(description) }).click()
  await dialog.getByLabel("选择维修人员").selectOption({ label: "王师傅" })
  await dialog.getByRole("button", { name: "确认派单" }).click()
  await expect(
    dialog.getByRole("list").getByText("已派单", { exact: true }),
  ).toBeVisible()
  await dialog.getByRole("button", { name: "关闭详情" }).click()
  await leave(page)

  await enter(page, "维修人员")
  await page.getByRole("button", { name: new RegExp(description) }).click()
  await dialog.getByRole("button", { name: "开始处理" }).click()
  await dialog.getByRole("button", { name: "标记完成" }).click()
  await expect(
    dialog.getByRole("list").getByText("已完成", { exact: true }),
  ).toBeVisible()
  await dialog.getByRole("button", { name: "关闭详情" }).click()
  await leave(page)

  await enter(page, "学生")
  await expect(page.getByText("当前暂无床位分配。")).toBeVisible()
  await page.getByRole("button", { name: "宿舍助手", exact: true }).click()
  await page.getByLabel("宿舍问题或故障描述").fill("我的报修修好了吗")
  await page.getByRole("button", { name: "发送给助手" }).click()
  await page.getByRole("button", { name: "打开我的报修" }).click()
  await page.getByRole("button", { name: new RegExp(description) }).click()
  await expect(
    dialog.getByText("3号楼502 门口洗手池", { exact: true }),
  ).toBeVisible()
  await expect(
    dialog.getByRole("list").getByText("已完成", { exact: true }),
  ).toBeVisible()
  await expect(dialog.getByRole("listitem")).toHaveCount(4)
})

test("学生提交调宿，管理员批准后学生可从助手查看结果", async ({ page }) => {
  test.setTimeout(180_000)
  const reason = `调到相邻宿舍方便学习 ${Date.now()}`
  await enter(page, "管理员")
  await page.getByLabel("查找学生").fill("student@demo")
  await page
    .getByLabel("选择学生")
    .selectOption({ label: "林同学 · student@demo.example.com" })
  await page.getByLabel("分配楼栋").selectOption({ label: "3号楼" })
  await page.getByLabel("分配房间").selectOption({ label: "502" })
  await page.getByLabel("分配床位").selectOption({ label: "1 号床" })
  await page.getByRole("button", { name: "确认分配" }).click()
  await expect(page.getByRole("button", { name: "结束入住" })).toBeVisible()
  await leave(page)

  await enter(page, "学生")
  await page.getByRole("button", { name: "我的调宿", exact: true }).click()
  await page
    .getByLabel("目标床位")
    .selectOption({ label: "3号楼 503 · 1 号床" })
  await page.getByLabel("调宿理由").fill(reason)
  await page.getByRole("button", { name: "提交调宿申请" }).click()
  const request = page.getByRole("listitem").filter({ hasText: reason })
  await expect(request.getByText("待审核", { exact: true })).toBeVisible()
  await page.getByRole("button", { name: "返回我的住宿" }).click()
  await expect(page.getByText("502", { exact: true })).toBeVisible()
  await leave(page)

  await enter(page, "管理员")
  await page.getByRole("button", { name: "调宿审核", exact: true }).click()
  await request.getByRole("button", { name: "批准换床" }).click()
  await expect(page.getByText("暂无待审核申请。")).toBeVisible()
  await page.getByRole("button", { name: "处理记录" }).click()
  await expect(request.getByText("已批准", { exact: true })).toBeVisible()
  await leave(page)

  await enter(page, "学生")
  await expect(page.getByText("503", { exact: true })).toBeVisible()
  await page.getByRole("button", { name: "宿舍助手", exact: true }).click()
  await page.getByLabel("宿舍问题或故障描述").fill("调宿期间原床还在吗")
  await page.getByRole("button", { name: "发送给助手" }).click()
  await expect(page.getByText(/学生宿舍调宿办理说明/)).toBeVisible({
    timeout: 150_000,
  })
  await page.getByLabel("宿舍问题或故障描述").fill("我的调宿通过了吗")
  await page.getByRole("button", { name: "发送给助手" }).click()
  await page.getByRole("button", { name: "打开我的调宿" }).click()
  await expect(request.getByText("已批准", { exact: true })).toBeVisible()
  await expect(request.getByText("处理时间", { exact: true })).toBeVisible()
  await leave(page)

  await enter(page, "管理员")
  await page.getByRole("button", { name: "结束入住" }).click()
  await page.getByRole("button", { name: "确认结束" }).click()
  await expect(page.getByRole("button", { name: "结束入住" })).toHaveCount(0)
})

test("管理员能预览、发布、检索和下架知识文档", async ({ page }) => {
  test.setTimeout(120_000)
  const title = `演示调宿审批观察 ${Date.now()}`
  await enter(page, "管理员")
  await page.getByRole("button", { name: "知识库管理" }).click()
  await expect(
    page.getByRole("button", { name: /学生宿舍调宿办理说明/ }),
  ).toBeVisible()
  await page.getByRole("button", { name: "新建资料" }).click()
  await page.getByLabel("标题", { exact: true }).fill(title)
  await page
    .getByLabel("Markdown 正文")
    .fill("## 调宿审批观察\n演示调宿审批观察使用蓝色回执，审核员核对回执编号。")
  await page.getByText("草稿预览", { exact: true }).click()
  await expect(
    page.getByRole("heading", { name: "调宿审批观察", exact: true }),
  ).toBeVisible()
  await page.getByRole("button", { name: "保存草稿" }).click()
  const record = page.getByRole("listitem").filter({ hasText: title })
  await expect(record.getByText("宿舍制度 · 草稿")).toBeVisible()
  await page.getByRole("button", { name: "发布草稿" }).click()
  await expect(record.getByText("宿舍制度 · 已发布")).toBeVisible({
    timeout: 60_000,
  })
  await page.getByRole("button", { name: "检索测试", exact: true }).click()
  await page.getByLabel("测试问题").fill("演示调宿审批观察使用什么颜色的回执？")
  await page.getByRole("button", { name: "运行检索" }).click()
  await expect(
    page
      .getByRole("listitem")
      .filter({ hasText: title })
      .getByText(/相似度/),
  ).toBeVisible({ timeout: 30_000 })
  await page.getByRole("button", { name: "文档管理", exact: true }).click()
  await page.getByRole("button", { name: "下架", exact: true }).click()
  await expect(record.getByText("宿舍制度 · 已下架")).toBeVisible()
})

test("未分配床位也可以在窄屏手动填写报修表单", async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await enter(page, "学生")
  await page.getByRole("button", { name: "发起报修" }).click()
  await expect(page.getByRole("heading", { name: "报修表单" })).toBeVisible()
  await page.getByLabel("宿舍位置").fill("5号楼306")
  await page.getByLabel("故障描述").fill("窗户关合困难")
  await expect(page.getByRole("button", { name: "提交报修" })).toBeEnabled()
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(391)
  await page.screenshot({
    path: testInfo.outputPath("mobile-workspace.png"),
    fullPage: true,
  })
})
