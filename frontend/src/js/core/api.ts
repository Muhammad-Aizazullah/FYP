export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

let csrfToken: string | null = null;

async function getCsrfToken(): Promise<string> {
  const response = await fetch("/api/auth/csrf", {
    credentials: "same-origin",
    headers: { Accept: "application/json" }
  });

  if (!response.ok) {
    throw new ApiError("Unable to initialize secure session.", response.status);
  }

  const data = (await response.json()) as { csrf_token: string };
  csrfToken = data.csrf_token;
  return csrfToken;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const method = (options.method ?? "GET").toUpperCase();
  const headers = new Headers(options.headers);
  headers.set("Accept", "application/json");

  if (options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
    headers.set("X-CSRF-Token", csrfToken ?? (await getCsrfToken()));
  }

  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 20000);
  let response: Response;
  try {
    response = await fetch(path, {
      ...options,
      method,
      headers,
      credentials: "same-origin",
      signal: controller.signal
    });
  } catch (error) {
    if (controller.signal.aborted) {
      throw new ApiError("The server did not respond. Check the connection and try again.", 0);
    }
    throw error;
  } finally {
    window.clearTimeout(timeout);
  }

  if (response.status === 401 && !path.startsWith("/api/auth/login") && !path.startsWith("/api/auth/csrf") && !path.startsWith("/api/auth/forgot-password") && !path.startsWith("/api/auth/reset-password") && !path.startsWith("/api/users/accept-invitation")) {
    csrfToken = null;
    window.dispatchEvent(new Event("eyesecure:session-expired"));
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get("content-type") ?? "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : null;

  if (!response.ok) {
    const detail =
      data && typeof data.detail === "string"
        ? data.detail
        : data && Array.isArray(data.detail)
          ? data.detail.map((item: { msg?: string }) => item?.msg?.replace(/^Value error,\s*/i, "")).filter(Boolean).join(" ")
          : data && typeof data.message === "string"
            ? data.message
            : "The request could not be completed.";
    throw new ApiError(detail, response.status);
  }

  return data as T;
}
