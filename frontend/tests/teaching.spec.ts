import { test, expect } from "@playwright/test";
test("追问、提示、自行修正与恢复", async ({ page }) => {
  const r = await page.request.post("/api/login", {
    data: { username: "demo_admin", password: process.env.TEST_PASSWORD },
  });
  await page.addInitScript(
    (t) => sessionStorage.setItem("session", t),
    (await r.json()).token,
  );
  await page.goto("/chat");
  await page.getByLabel("数学问题").fill("y=sin(x^2)");
  await page.getByLabel("我的答案", { exact: true }).fill("cos(x^2)");
  await page.getByText("发送问题", { exact: true }).click();
  await expect(page.locator(".bubble").last()).toContainText("哪两层", {
    timeout: 15000,
  });
  await page.getByText("请求提示", { exact: true }).click();
  await expect(page.locator(".bubble").last()).toContainText("H2");
  await page.getByLabel("我的答案", { exact: true }).fill("2*x*cos(x^2)");
  await page.getByText("提交修正答案").click();
  await expect(page.locator(".bubble").last()).toContainText("核验范围内一致", {
    timeout: 15000,
  });
  await page.getByText("暂停学习").click();
  await expect(page.getByText("恢复学习")).toBeVisible();
  await page.reload();
  await page.getByText("恢复学习").click();
  await page.getByText("结束学习并总结").click();
  await expect(page.getByText(/最高帮助 H2/)).toBeVisible();
});

test("文本和公式保持惰性，无提示练习不显示核验", async ({page}) => {
  const res = await page.request.post("/api/login", {
    data: { username: "demo_admin", password: process.env.TEST_PASSWORD },
  });
  await page.addInitScript(
    (token) => sessionStorage.setItem("session", token),
    (await res.json()).token,
  );
  await page.goto("/chat");
  await page.getByLabel("学习方式").selectOption({label:"无提示练习"});
  await page.getByLabel("数学问题").fill('<img src=x onerror="document.title=1">');
  await page.getByLabel(/公式输入/).fill(String.raw`\href{javascript:alert(1)}{x}`);
  await page.getByText("发送问题", {exact:true}).click();
  await expect(page.locator(".bubble").last()).toContainText("H0");
  await expect(page.locator(".bubble").first()).toContainText("<img");
  await expect(page.locator(".bubble img, .bubble a")).toHaveCount(0);
  await expect(page.getByText("数学辅助核验")).toHaveCount(0);
  await expect(page.getByText("请求提示")).toHaveCount(0);
});
