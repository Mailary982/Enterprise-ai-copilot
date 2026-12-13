const API_BASE_URL =
  import.meta.env.VITE_API_URL || "http://localhost:8000";

/**
 * Custom API error.
 */
export class ApiError extends Error {
  status: number;

  constructor(
    message: string,
    status: number,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/**
 * Get the currently stored access token.
 */
export function getAccessToken(): string | null {
  return localStorage.getItem("access_token");
}

/**
 * Remove the access token.
 */
export function clearAccessToken(): void {
  localStorage.removeItem("access_token");
}

/**
 * Redirect the user to login.
 */
export function redirectToLogin(): void {
  clearAccessToken();

  if (window.location.pathname !== "/login") {
    window.location.href = "/login";
  }
}

/**
 * Extract a useful error message from an API response.
 */
async function getErrorMessage(
  response: Response,
): Promise<string> {
  try {
    const data = await response.json();

    if (typeof data?.detail === "string") {
      return data.detail;
    }

    if (typeof data?.message === "string") {
      return data.message;
    }
  } catch {
    // Response was not JSON.
  }

  switch (response.status) {
    case 400:
      return "Invalid request.";

    case 401:
      return "Your session has expired. Please sign in again.";

    case 403:
      return "You do not have permission to perform this action.";

    case 404:
      return "The requested resource was not found.";

    case 409:
      return "The request conflicts with the current resource state.";

    case 422:
      return "The request contains invalid data.";

    case 429:
      return "Too many requests. Please try again later.";

    case 500:
      return "The server encountered an unexpected error.";

    default:
      return `Request failed with status ${response.status}.`;
  }
}

/**
 * Main authenticated API request function.
 *
 * Automatically:
 * - Adds the Bearer token
 * - Detects 401
 * - Clears expired token
 * - Redirects to login
 * - Converts API errors into ApiError
 */
export async function apiFetch(
  path: string,
  options: RequestInit = {},
): Promise<Response> {
  const token = getAccessToken();

  const headers = new Headers(
    options.headers,
  );

  if (token) {
    headers.set(
      "Authorization",
      `Bearer ${token}`,
    );
  }

  let response: Response;

  try {
    response = await fetch(
      `${API_BASE_URL}${path}`,
      {
        ...options,
        headers,
      },
    );
  } catch {
    throw new ApiError(
      "Unable to connect to the server. Please make sure the API is running.",
      0,
    );
  }

  /**
   * JWT expired / invalid.
   */
  if (response.status === 401) {
    redirectToLogin();

    throw new ApiError(
      "Your session has expired. Please sign in again.",
      401,
    );
  }

  /**
   * Any other HTTP error.
   */
  if (!response.ok) {
    const message =
      await getErrorMessage(response);

    throw new ApiError(
      message,
      response.status,
    );
  }

  return response;
}

/**
 * Authenticated API request that automatically
 * parses JSON.
 */
export async function apiJson<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const response = await apiFetch(
    path,
    options,
  );

  return response.json() as Promise<T>;
}

/**
 * Login request.
 *
 * Login itself does NOT use apiFetch because
 * the user does not have a token yet.
 */
export async function login(
  email: string,
  password: string,
) {
  const response = await fetch(
    `${API_BASE_URL}/auth/login`,
    {
      method: "POST",

      headers: {
        "Content-Type": "application/json",
      },

      body: JSON.stringify({
        email,
        password,
      }),
    },
  );

  if (!response.ok) {
    const message =
      await getErrorMessage(response);

    throw new ApiError(
      message,
      response.status,
    );
  }

  return response.json();
}

export {
  API_BASE_URL,
};