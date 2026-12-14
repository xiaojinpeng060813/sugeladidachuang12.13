import { test, expect } from "@playwright/test";
test("研究项目与参与者端到端合成流程", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  page.setDefaultTimeout(12000);
  const api = page.request;
  const login = async (username: string) =>
    (
      await (
        await api.post("/api/login", {
          data: { username, password: process.env.TEST_PASSWORD },
        })
      ).json()
    ).token;
  const headers = { Authorization: "Bearer " + (await login("demo_admin")) };
  async function post(path: string, data: any) {
    const r = await api.post("/api/" + path, { headers, data });
    expect(r.ok(), path).toBeTruthy();
    return r.json();
  }
  const cid = (
    await post("courses", { code: "research6", name: "实验流程测试" })
  ).id;
  const kb = "kb/" + cid + "/";
  const up = await api.post("/api/" + kb + "upload", {
    headers,
    multipart: {
      rights: "yes",
      file: {
        name: "math.txt",
        mimeType: "text/plain",
        buffer: Buffer.from("合并同类项"),
      },
    },
  });
  const mid = (await up.json()).id;
  await post(kb + "parse/" + mid, {});
  const source = await (
    await api.get("/api/kb/" + cid + "?manage=1", { headers })
  ).json();
  const k = (
    await post(kb + "entry", {
      fragment: source.chunks[0].id,
      data: {
        名称: "同类项",
        内容: "合并同类项",
        类型: "数学定义",
        来源类型: "原文提取",
      },
    })
  ).id;
  await post(kb + "review", {
    id: k,
    version: 1,
    status: "已发布",
    reason: "测试",
  });
  const ch = await post("chapters", {
    course_id: cid,
    name: "合并",
    position: 1,
  });
  const q = await post("questions", {
    chapter_id: ch.id,
    name: "化简 x+x",
    answer: "2*x",
    kind: "计算",
  });
  await post("learning/review/" + q.id, {
    entry: k,
    purpose: "研究专用",
    family: "sum",
  });
  const register = async (username: string) =>
    (
      await (
        await api.post("/api/register", {
          data: { username, password: process.env.TEST_PASSWORD },
        })
      ).json()
    ).id;
  const uid = await register("demo_research");
  await register("demo_subject");
  expect(
    (
      await api.patch("/api/users/" + uid, {
        headers,
        data: { roles: ["researcher"] },
      })
    ).ok(),
  ).toBeTruthy();
  await page.addInitScript(
    (t) => sessionStorage.setItem("session", t),
    await login("demo_research"),
  );
  const student = await page.context().newPage();
  await student.addInitScript(
    (t) => sessionStorage.setItem("session", t),
    await login("demo_subject"),
  );
  await student.setViewportSize({ width: 390, height: 844 });
  student.on("dialog", (d) => d.accept());
  page.on("dialog", (d) => d.accept());
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.goto("/admin/projects");
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  await click("新建实验");
  await page
    .locator("form select")
    .first()
    .selectOption({ label: "实验流程测试" });
  for (const label of [
    "项目名称",
    "研究问题",
    "参与者说明",
    "同意书版本",
    "同意说明",
    "保留及退出处理方案",
    "同题或平行题组方案",
    "条件名称",
  ])
    await page.getByLabel(label, { exact: true }).fill("合成" + label);
  for (const k of ["前测", "后测", "延迟测试"])
    await page.getByLabel(k + " · 启用后必做").uncheck();
  await page.getByLabel(/题 .*sum/).check();
  await click("保存草稿");
  const transition = async (name: string) => {
    await page.getByLabel(/操作依据/).fill("合成演练");
    await click(name);
    await expect(page.getByLabel(/操作依据/)).toHaveValue("");
  };
  for (const a of ["锁定方案", "转为待审核", "转为已批准待启动", "转为招募中"])
    await transition(a);
  await page.getByLabel(/授权的学生账号/).fill("demo_subject");
  await transition("分配邀请");
  await student.goto("/tasks");
  await student.getByText("我已阅读并同意").click();
  await expect(student.getByText(/知情同意 .*已同意/)).toBeVisible();
  await transition("转为进行中");
  await transition("执行随机分组");
  await student.getByText("刷新任务").click();
  await student.getByText("开始干预").click();
  await expect(student.getByText(/无提示测评/)).toBeVisible();
  expect(
    await student.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await student.getByLabel(/作答（数学表达式）/).fill("2*x");
  await student.getByText("提交测评").click();
  await expect(student.getByText("进行中 · 已完成")).toBeVisible();
  await click("运行检查");
  await expect(page.getByText(/本轮需核查/)).toBeVisible();
  await page.goto("/admin/export");
  await page.getByText(/配置导出 · v/).click();
  await page.getByLabel(/明确导出/).check();
  await page.getByLabel(/导出用途/).fill("合成流程检查");
  await click("预览字段与样本");
  await click("生成当前页");
  const download = page.waitForEvent("download");
  await click("下载 ZIP");
  expect((await download).suggestedFilename()).toMatch(/^synthetic-/);
});
