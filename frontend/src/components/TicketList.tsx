import { useState } from "react";

import type { Ticket, TicketStatus } from "../types";
import { STATUS_OPTIONS, statusLabel, waitingLabel } from "../status";

type TicketListProps = {
  tickets: Ticket[];
  selectedId: string | null;
  showingRemoved: boolean;
  onSelect: (ticketId: string) => void;
  onToggleRemoved: () => void;
};

export function TicketList({ tickets, selectedId, showingRemoved, onSelect, onToggleRemoved }: TicketListProps) {
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<"all" | TicketStatus>("all");
  const [highOnly, setHighOnly] = useState(false);
  const query = search.trim().toLowerCase();
  const visible = tickets.filter((ticket) => {
    if (highOnly && ticket.priority !== "High") {
      return false;
    }
    if (statusFilter !== "all" && ticket.status !== statusFilter) {
      return false;
    }
    if (!query) {
      return true;
    }
    const haystack = [ticket.reference, ticket.customer_email, ticket.customer_name, ticket.message]
      .filter(Boolean)
      .join(" ")
      .toLowerCase();
    return haystack.includes(query);
  });

  return (
    <section className="card">
      <div className="ticket-list-header">
        <h2>{showingRemoved ? "Removed" : "Complaints"}</h2>
        <button type="button" className="button button-quiet" onClick={onToggleRemoved}>
          {showingRemoved ? "Back to queue" : "Removed"}
        </button>
      </div>
      <label>
        Search
        <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Number, email, or name" />
      </label>
      <div className="filter-row">
        <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value as "all" | TicketStatus)}>
          <option value="all">All statuses</option>
          {STATUS_OPTIONS.map((option) => (
            <option key={option} value={option}>
              {statusLabel(option)}
            </option>
          ))}
        </select>
        <label className="check-line">
          <input type="checkbox" checked={highOnly} onChange={(event) => setHighOnly(event.target.checked)} />
          High only
        </label>
      </div>
      {visible.length === 0 ? (
        <p className="muted">
          {tickets.length > 0
            ? "Nothing matches this search."
            : showingRemoved
              ? "Nothing has been removed from the queue."
              : "No complaints in the queue."}
        </p>
      ) : (
        <ul className="ticket-list">
          {visible.map((ticket) => (
            <li key={ticket.id}>
              <button
                type="button"
                className={ticket.id === selectedId ? "ticket-row is-selected" : "ticket-row"}
                onClick={() => onSelect(ticket.id)}
              >
                <span className="ticket-row-top">
                  <strong>{ticket.customer_name}</strong>
                  {ticket.reference ? <span className="reference">{ticket.reference}</span> : null}
                  <span className={`status status-${ticket.status}`}>{statusLabel(ticket.status)}</span>
                </span>
                <span className="ticket-meta">
                  {ticket.priority ? (
                    <span className={`priority priority-${ticket.priority}`}>{ticket.priority}</span>
                  ) : (
                    <span className="muted">Not ranked</span>
                  )}
                  {ticket.category ? <span className="muted">{ticket.category}</span> : null}
                  {ticket.assignee ? <span className="muted">{ticket.assignee}</span> : null}
                  {waitingLabel(ticket.created_at, ticket.status) ? (
                    <span className="muted">{waitingLabel(ticket.created_at, ticket.status)}</span>
                  ) : null}
                </span>
                <span className="muted ticket-preview">{ticket.message}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
