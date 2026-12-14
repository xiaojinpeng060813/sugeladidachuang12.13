import { test, expect } from "@playwright/test";
test("手机端从记录告知到独立作答和证据回看", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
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
  const cid = (await post("courses", { code: "lp5", name: "学习轨迹测试" })).id;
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
    purpose: "无提示独立练习",
    family: "sum",
  });
  await api.post("/api/register", {
    data: { username: "demo_flow", password: process.env.TEST_PASSWORD },
  });
  await page.addInitScript(
    (t) => sessionStorage.setItem("session", t),
    await login("demo_flow"),
  );
  await page.goto("/recommend");
  const click = async (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  await click("开启学习记录");
  await expect(page.getByText("学习记录已开启")).toBeVisible();
  await page.locator(".learn select").first().selectOption(String(cid));
  await click("获取下一步建议");
  for (const name of ["查看推荐详情", "接受", "开始任务"]) await click(name);
  await page.getByLabel(/我的答案/).fill("2*x");
  await page.getByLabel(/关键理由/).fill("同类项相加");
  await click("提交并完成");
  await expect(page.getByText(/更新后快照/)).toBeVisible({ timeout: 15000 });
  await page.goto("/profile");
  await page.locator(".learn select").first().selectOption(String(cid));
  await expect(page.getByText(/已有初步独立作答证据/)).toBeVisible();
  await click("学习证据详情");
  await expect(page.getByText(/SymPy 等价规则/)).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await page.goto("/records");
  await expect(page.getByText(/完成无提示练习/)).toBeVisible();
});
