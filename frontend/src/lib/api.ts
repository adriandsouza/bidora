export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export const csrfToken = () =>
  document.cookie
    .split("; ")
    .find((cookie) => cookie.startsWith("csrf="))
    ?.split("=")[1] ?? "";

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch("/api" + path, {
    ...init,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": csrfToken(),
      ...init.headers,
    },
  });
  const body = await response.json().catch(() => null);
  if (response.status >= 500)
    throw new ApiError(
      "The marketplace service is temporarily unavailable. Please try again.",
      response.status,
    );
  if (!response.ok)
    throw new ApiError(
      body?.error?.message ??
        (typeof body?.detail === "string"
          ? body.detail
          : "Please check your input and try again."),
      response.status,
    );
  return body as T;
}
export const money = (value: string | number | null | undefined) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  }).format(Number(value ?? 0));
export { date } from "./datetime";
export const key = () => crypto.randomUUID();
