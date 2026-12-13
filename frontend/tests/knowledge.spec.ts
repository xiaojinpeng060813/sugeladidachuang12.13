import { test, expect } from "@playwright/test";
test("资料导入、审核、降级检索", async ({ page }) => {
  const login = await page.request.post("/api/login", {
    data: { username: "demo_admin", password: process.env.TEST_PASSWORD },
  });
  const { token } = await login.json();
  await page.addInitScript((t) => sessionStorage.setItem("session", t), token);
  const c = await page.request.post("/api/courses", {
    headers: { Authorization: "Bearer " + token },
    data: { code: "kb03", name: "知识测试" },
  });
  const { id } = await c.json();
  await page.goto("/admin/books?course=" + id);
  await page
    .locator("input[type=file]")
    .setInputFiles({
      name: "demo.txt",
      mimeType: "text/plain",
      buffer: Buffer.from("测试术语"),
    });
  await page.getByLabel("来源说明").fill("自编测试");
  await page.getByLabel("我有权使用").check();
  await page.getByText("上传资料", { exact: true }).click();
  await page.getByText("解析 / 重试").click();
  await expect(page.getByText("测试术语", { exact: true })).toBeVisible();
  await page.goto("/admin/review?course=" + id);
  await page.locator("form select").nth(0).selectOption({ index: 0 });
  await page.locator("form select").nth(1).selectOption({ index: 0 });
  await page.locator("form select").nth(2).selectOption({ index: 0 });
  await page.locator("form textarea").nth(0).fill("测试术语");
  await page.locator("form textarea").nth(1).fill("测试术语");
  await page.getByText("保存并送审").click();
  await expect(page.getByText("审核发布", { exact: true })).toBeVisible();
  await page.getByLabel("本次审核理由").fill("核对测试");
  await page.getByText("审核发布", { exact: true }).click();
  await expect(
    page.locator("strong").filter({ hasText: "已发布" }),
  ).toBeVisible();
  await page.goto("/graph?course=" + id);
  await page.getByLabel("输入术语").fill("测试术语");
  await page.getByText("检索", { exact: true }).click();
  await expect(page.getByText(/关键词降级/)).toBeVisible();
  await expect(page.getByText(/demo.txt · v1/)).toBeVisible();
});
