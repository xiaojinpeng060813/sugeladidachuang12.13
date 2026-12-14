import { ref } from "vue";
export type User = {
  id: number;
  name: string;
  username: string;
  roles: string[];
  active: boolean;
};
export const user = ref<User>();
export const roles: Record<string, string> = {
  admin: "管理员",
  teacher: "教师",
  student: "学生",
  researcher: "研究人员",
};
export function allowed(path: string) {
  const r = user.value?.roles || [];
  if (!path.startsWith("/admin"))
    return !user.value || !["/login", "/register"].includes(path);
  return (
    r.includes("admin") ||
    (r.includes("teacher") &&
      [
        "/admin",
        "/admin/courses",
        "/admin/questions",
        "/admin/stats",
        "/admin/books",
        "/admin/entries",
        "/admin/review",
        "/admin/graph",
      ].includes(path)) ||
    (r.includes("researcher") &&
      ["/admin", "/admin/projects", "/admin/export"].includes(path))
  );
}
export function signOut() {
  sessionStorage.removeItem("session");
  for (const key of Object.keys(sessionStorage))
    if (key.startsWith("pendingTurn:")) sessionStorage.removeItem(key);
  user.value = undefined;
  location.replace("/login");
}
export async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const token = sessionStorage.getItem("session");
  const headers = new Headers(options.headers);
  if (token) headers.set("Authorization", "Bearer " + token);
  if (options.body && !(options.body instanceof FormData))
    headers.set("Content-Type", "application/json");
  const res = await fetch((import.meta.env.VITE_API_BASE || "/api") + path, {
    signal: AbortSignal.timeout(options.body ? 75000 : 6000),
    ...options,
    headers,
  }).catch(() => {
    throw Error("连接失败或超时，请刷新核对结果");
  });
  if (!res.ok) {
    if (
      res.status === 401 &&
      token &&
      token === sessionStorage.getItem("session")
    )
      signOut();
    const errors: Record<number, string> = {
      400: "请检查字段格式和长度",
      401: "账号或密码错误，或登录已失效",
      403: "无权限执行此操作",
      404: "记录不存在或不可访问",
      409: "记录冲突，请检查重复项或刷新页面",
      410: "测评时间窗已关闭或导出文件失效，请刷新",
      412: "未配置服务、缺少授权或演示资料不可抽取",
      413: "输入过长或文件超过 8 MiB",
      415: "文件类型与内容不符或不支持",
      422: "请检查定理条件、公式、演示标记或先修循环",
      502: "模型调用失败，请检查配置或稍后重试",
    };
    throw Error(errors[res.status] || "请求失败 " + res.status);
  }
  if (path.includes("/file/")) return (await res.blob()) as T;
  return res.json();
}
export function save<T>(path: string, data: unknown, method = "POST") {
  return request<T>(path, { method, body: JSON.stringify(data) });
}
