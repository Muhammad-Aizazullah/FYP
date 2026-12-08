import { apiRequest } from "./api";

export interface AuthUser {
  id: string;
  full_name: string;
  email: string;
  role: "main_admin" | "admin" | "security_operator";
}

export interface AuthMessage {
  message: string;
}

export async function getCurrentUser(): Promise<AuthUser> {
  return apiRequest<AuthUser>("/api/auth/me");
}

export async function signIn(email: string, password: string): Promise<AuthUser> {
  return apiRequest<AuthUser>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password })
  });
}

export async function signOut(): Promise<void> {
  await apiRequest<AuthMessage>("/api/auth/logout", {
    method: "POST"
  });
}

export async function requestPasswordReset(email: string): Promise<AuthMessage> {
  return apiRequest<AuthMessage>("/api/auth/forgot-password", {
    method: "POST",
    body: JSON.stringify({ email })
  });
}

export async function confirmPasswordReset(
  token: string,
  newPassword: string
): Promise<AuthMessage> {
  return apiRequest<AuthMessage>("/api/auth/reset-password", {
    method: "POST",
    body: JSON.stringify({ token, new_password: newPassword })
  });
}

export async function acceptInvitation(
  token: string,
  password: string
): Promise<AuthUser> {
  return apiRequest<AuthUser>("/api/users/accept-invitation", {
    method: "POST",
    body: JSON.stringify({ token, password })
  });
}
