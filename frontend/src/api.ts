import type { CustomerTicket, Ticket, TicketApproval, TicketChanges, TicketDraft, TicketNote } from "./types";

// Vite injects variables that start with VITE_. The fallback is the local API.
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

export type DatabaseHealth = {
  ok: boolean;
  label: string;
};

// fetch() returns a Response. response.ok is false for 400, 404, 422, and 503.
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      Accept: "application/json",
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(readError(body));
  }
  return body as T;
}

function readError(body: unknown): string {
  if (typeof body !== "object" || body === null) {
    return "The API returned an error.";
  }

  if ("errors" in body && Array.isArray(body.errors) && body.errors[0] && typeof body.errors[0] === "object") {
    const firstError = body.errors[0] as { msg?: unknown };
    if (typeof firstError.msg === "string") {
      return firstError.msg.replace(/^Value error,\s*/, "");
    }
  }

  if ("detail" in body && typeof body.detail === "string") {
    return body.detail;
  }
  return "The API returned an error.";
}

export function getApiHealth(): Promise<{ status: string }> {
  return request("/health");
}

export async function getDatabaseHealth(): Promise<DatabaseHealth> {
  try {
    const body = await request<{ status: string; database: string }>("/health/db");
    if (body.database === "connected") {
      return { ok: true, label: "Database connected" };
    }
    if (body.database === "not_configured") {
      return { ok: false, label: "Database not configured" };
    }
    return { ok: false, label: "Database check failed" };
  } catch (error) {
    const message = error instanceof Error ? error.message : "Database unavailable";
    return { ok: false, label: message };
  }
}

// localStorage keeps the desk signed in after the browser closes. Sign out removes it.
const AGENT_KEY_STORAGE = "agentKey";

export function saveAgentKey(key: string) {
  localStorage.setItem(AGENT_KEY_STORAGE, key);
}

export function clearAgentKey() {
  localStorage.removeItem(AGENT_KEY_STORAGE);
}

export function hasAgentKey(): boolean {
  return Boolean(localStorage.getItem(AGENT_KEY_STORAGE));
}

function agentHeaders(): Record<string, string> {
  const key = localStorage.getItem(AGENT_KEY_STORAGE) ?? "";
  return key ? { "X-Agent-Key": key } : {};
}

export function listTickets(removed = false): Promise<Ticket[]> {
  const path = removed ? "/tickets?removed=true" : "/tickets";
  return request(path, { headers: agentHeaders() });
}

export function createTicket(draft: TicketDraft): Promise<Ticket> {
  return request("/tickets", {
    method: "POST",
    body: JSON.stringify(draft),
  });
}

export function updateTicket(ticketId: string, changes: TicketChanges): Promise<Ticket> {
  return request(`/tickets/${ticketId}`, {
    method: "PATCH",
    headers: agentHeaders(),
    body: JSON.stringify(changes),
  });
}

export function deleteTicket(ticketId: string): Promise<void> {
  return request(`/tickets/${ticketId}`, { method: "DELETE", headers: agentHeaders() });
}

// Soft delete: the row stays in MongoDB and leaves the live queue.
export function hideTicket(ticketId: string): Promise<Ticket> {
  return request(`/tickets/${ticketId}/hide`, { method: "POST", headers: agentHeaders() });
}

export function restoreTicket(ticketId: string): Promise<Ticket> {
  return request(`/tickets/${ticketId}/restore`, { method: "POST", headers: agentHeaders() });
}

export function analyzeTicket(ticketId: string): Promise<Ticket> {
  return request(`/tickets/${ticketId}/analyze`, { method: "POST", headers: agentHeaders() });
}

export function assignTicket(ticketId: string, agentName: string): Promise<Ticket> {
  return request(`/tickets/${ticketId}/assign`, {
    method: "POST",
    headers: agentHeaders(),
    body: JSON.stringify({ agent_name: agentName }),
  });
}

export function saveNote(ticketId: string, note: TicketNote): Promise<Ticket> {
  return request(`/tickets/${ticketId}/note`, {
    method: "POST",
    headers: agentHeaders(),
    body: JSON.stringify(note),
  });
}

export function approveTicket(ticketId: string, approval: TicketApproval): Promise<Ticket> {
  return request(`/tickets/${ticketId}/approve`, {
    method: "POST",
    headers: agentHeaders(),
    body: JSON.stringify(approval),
  });
}

export function lookupTicket(ticketId: string, customerEmail: string): Promise<CustomerTicket> {
  return request("/tickets/lookup", {
    method: "POST",
    body: JSON.stringify({ reference: ticketId, customer_email: customerEmail }),
  });
}
