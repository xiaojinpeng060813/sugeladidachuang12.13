import { test, expect } from "@playwright/test";
import { pages } from "../src/catalog";
for (const [width, height] of [
  [1440, 960],
  [768, 1024],
  [390, 844],
]) {
  test("navigation " + width, async ({ page }) => {
    await page.setViewportSize({ width, height });
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(String(e)));
    page.on("console", (m) => {
      if (["error", "warning"].includes(m.type())) errors.push(m.text());
    });
    const response = page.waitForResponse((r) =>
      r.url().endsWith("/api/health"),
    );
    await page.goto("/");
    expect((await response).status()).toBe(200);
    await expect(page.locator(".health")).toHaveText("服务在线");
    expect(pages.filter((p) => p.management)).toHaveLength(20);
    expect(new Set(pages.map((p) => p.path)).size).toBe(36);
    for (const item of pages) {
      if (item.path === "/") {
        if (width <= 1000) await page.getByLabel("打开导航").click();
        await page.locator('nav:visible .links a[href="/"]').click();
      } else {
        if (item.group === "个人中心") {
          await page.locator(".account summary").click();
          await page.locator('.menu a[href="' + item.path + '"]').click();
        } else {
          if (width <= 1000) await page.getByLabel("打开导航").click();
          const nav = page.locator("nav:visible");
          const link = nav.locator('a[href="' + item.path + '"]').last();
          await expect(nav).toBeVisible();
          await expect(link).toBeAttached();
          if (!(await link.isVisible()))
            await nav
              .locator("summary")
              .filter({ hasText: item.group })
              .click();
          await link.click();
        }
      }
      await expect(page.locator("h1")).toHaveText(item.title);
      await expect(page.locator(".el-drawer:visible")).toHaveCount(0);
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
        item.path,
      ).toBeLessThanOrEqual(width);
      if (process.env.CAPTURE && ["/", "/chat", "/admin"].includes(item.path))
        await page.screenshot({
          path: "../../work/" + width + item.title + ".png",
          fullPage: true,
        });
    }
    expect(errors).toEqual([]);
  });
}
test("session and evidence", async ({ page }) => {
  await page.goto("/");
  await page.keyboard.press("Tab");
  expect(
    await page.evaluate(() =>
      document.activeElement?.matches(":focus-visible"),
    ),
  ).toBeTruthy();
  await page.locator(".goal").click();
  await page.getByLabel("本次学习目标").fill("测试目标");
  await page.getByRole("button", { name: "确认" }).click();
  await expect(page.locator(".hero h2")).toHaveText("测试目标");
  await page.getByText("开始新问题").click();
  await expect(page.locator(".side a").first()).toBeVisible();
  await page.getByLabel("数学问题", { exact: true }).fill("测试草稿");
  await page.getByLabel(/公式输入/).fill("x^2+".repeat(120) + "1");
  await expect(page.locator(".katex")).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    390,
  );
  await page.locator(".side button").click();
  await expect(page.locator(".side a").first()).toBeVisible();
  await page.getByText("清空草稿").click();
  await page.getByText("确认清空").click();
  await expect(page.locator("textarea").first()).toHaveValue("");
  await page.goto("/profile");
  await page.getByRole("button", { name: "学习证据详情" }).click();
  await expect(page.getByText("暂无知识点关联记录")).toBeVisible();
});
test("connection failure and retry", async ({ page }) => {
  await page.route("**/api/health", (route) => route.abort(), { times: 1 });
  await page.goto("/");
  await page.getByText("重试连接").click();
  await expect(page.locator(".health")).toHaveText("服务在线");
});
test("draft replacement requires confirmation", async ({ page }) => {
  await page.goto("/chat");
  await page.locator("textarea").first().fill("临时草稿");
  await page.locator('nav .links a[href="/"]').click();
  await page.getByText("开始新问题").click();
  await page.getByText("清空并开始").click();
  await expect(page.locator("textarea").first()).toHaveValue("");
});
