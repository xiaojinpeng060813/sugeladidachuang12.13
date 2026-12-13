export async function request<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const res = await fetch((import.meta.env.VITE_API_BASE || "/api") + path, {
    signal: AbortSignal.timeout(6000),
    ...options,
  });
  if (!res.ok) throw new Error("请求失败 " + res.status);
  return res.json();
}
