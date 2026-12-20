export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const csrf =
    document.cookie
      .split("; ")
      .find((x) => x.startsWith("csrf="))
      ?.split("=")[1] ?? "";
  const response = await fetch("/api" + path, {
    ...init,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": csrf,
      ...init.headers,
    },
  });
  const body = await response.json().catch(() => null);
  if (response.status >= 500)
    throw new Error(
      "The marketplace service is temporarily unavailable. Please try again.",
    );
  if (!response.ok)
    throw new Error(
      body?.error?.message ??
        (typeof body?.detail === "string"
          ? body.detail
          : "Please check your input and try again."),
    );
  return body as T;
}
export const money = (value: string | number | null | undefined) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(Number(value ?? 0));
export const date = (value: string) =>
  new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "Asia/Kolkata",
  }).format(new Date(value));
export const key = () => crypto.randomUUID();
