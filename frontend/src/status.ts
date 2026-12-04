import type { TicketStatus } from "./types";

const LABELS: Record<TicketStatus, string> = {
  open: "Open",
  in_progress: "In progress",
  resolved: "Resolved",
};

export function statusLabel(status: TicketStatus): string {
  return LABELS[status];
}

export function waitingLabel(createdAt: string, status: TicketStatus): string {
  if (status === "resolved") {
    return "";
  }
  const hours = Math.floor((Date.now() - new Date(createdAt).getTime()) / 3600000);
  if (hours < 1) {
    return "Waiting under an hour";
  }
  if (hours < 48) {
    return `Waiting ${hours} hours`;
  }
  return `Waiting ${Math.floor(hours / 24)} days`;
}

export const STATUS_OPTIONS: TicketStatus[] = ["open", "in_progress", "resolved"];
