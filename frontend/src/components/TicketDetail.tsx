import { useEffect, useState, type FormEvent } from "react";

import { STATUS_OPTIONS, statusLabel } from "../status";
import type { Ticket, TicketApproval, TicketChanges, TicketNote, TicketStatus } from "../types";

const DESK_NAME_KEY = "agentName";

type TicketDetailProps = {
  ticket: Ticket;
  busy: boolean;
  onSave: (changes: TicketChanges) => Promise<boolean>;
  onDelete: (ticketId: string) => Promise<boolean>;
  onHide: (ticketId: string) => Promise<boolean>;
  onRestore: (ticketId: string) => Promise<boolean>;
  onAnalyze: (ticketId: string) => Promise<boolean>;
  onApprove: (ticketId: string, approval: TicketApproval) => Promise<boolean>;
  onAssign: (ticketId: string, agentName: string) => Promise<boolean>;
  onNote: (ticketId: string, note: TicketNote) => Promise<boolean>;
};

export function TicketDetail({
  ticket,
  busy,
  onSave,
  onDelete,
  onHide,
  onRestore,
  onAnalyze,
  onApprove,
  onAssign,
  onNote,
}: TicketDetailProps) {
  const [customerName, setCustomerName] = useState(ticket.customer_name);
  const [customerEmail, setCustomerEmail] = useState(ticket.customer_email);
  const [message, setMessage] = useState(ticket.message);
  const [status, setStatus] = useState<TicketStatus>(ticket.status);
  const [agentName, setAgentName] = useState(() => localStorage.getItem(DESK_NAME_KEY) ?? "");
  const [note, setNote] = useState(ticket.internal_note ?? "");

  // After a save, the parent passes the ticket returned by the API.
  useEffect(() => {
    setCustomerName(ticket.customer_name);
    setCustomerEmail(ticket.customer_email);
    setMessage(ticket.message);
    setStatus(ticket.status);
    setNote(ticket.internal_note ?? "");
  }, [ticket]);

  function rememberName(value: string) {
    setAgentName(value);
    localStorage.setItem(DESK_NAME_KEY, value);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await onSave({
      customer_name: customerName,
      customer_email: customerEmail,
      message,
      status,
      agent_name: agentName.trim() || undefined,
    });
  }

  const createdAt = new Date(ticket.created_at).toLocaleString();

  return (
    <section className="card">
      <form onSubmit={handleSubmit}>
      <h2>Review</h2>
      {ticket.reference ? <p className="receipt">{ticket.reference}</p> : null}
      <p className="muted">
        Received {createdAt}
        {ticket.status !== "resolved" ? ` · ${waitingText(ticket.created_at)}` : ""}
      </p>
      <p className="muted">{ticket.assignee ? `Assigned to ${ticket.assignee}` : "Not assigned"}</p>
      <Analysis ticket={ticket} busy={busy} onAnalyze={onAnalyze} />
      <label>
        Customer name
        <input value={customerName} onChange={(event) => setCustomerName(event.target.value)} required />
      </label>
      <label>
        Email
        <input
          type="email"
          value={customerEmail}
          onChange={(event) => setCustomerEmail(event.target.value)}
          required
        />
      </label>
      <label>
        Message
        <textarea value={message} onChange={(event) => setMessage(event.target.value)} rows={6} required />
      </label>
      <label>
        Status
        <select value={status} onChange={(event) => setStatus(event.target.value as TicketStatus)}>
          {STATUS_OPTIONS.map((option) => (
            <option key={option} value={option}>
              {statusLabel(option)}
            </option>
          ))}
        </select>
      </label>
      <div className="button-row">
        <button type="submit" className="button" disabled={busy}>
          Save changes
        </button>
        {ticket.deleted_at ? (
          <button type="button" className="button button-quiet" disabled={busy} onClick={() => void onRestore(ticket.id)}>
            Restore
          </button>
        ) : (
          <button type="button" className="button button-quiet" disabled={busy} onClick={() => void onHide(ticket.id)}>
            Remove from queue
          </button>
        )}
        <button
          type="button"
          className="button button-danger"
          disabled={busy}
          onClick={() => void onDelete(ticket.id)}
        >
          Delete forever
        </button>
      </div>
      </form>
      <DeskTools
        ticket={ticket}
        busy={busy}
        agentName={agentName}
        note={note}
        onName={rememberName}
        onNoteText={setNote}
        onAssign={onAssign}
        onNote={onNote}
      />
      <ReplyForm ticket={ticket} busy={busy} agentName={agentName} onName={rememberName} onApprove={onApprove} />
      <ActivityList ticket={ticket} />
    </section>
  );
}

function waitingText(createdAt: string): string {
  const hours = Math.floor((Date.now() - new Date(createdAt).getTime()) / 3600000);
  if (hours < 1) {
    return "waiting under an hour";
  }
  if (hours < 48) {
    return `waiting ${hours} hours`;
  }
  return `waiting ${Math.floor(hours / 24)} days`;
}

function DeskTools({
  ticket,
  busy,
  agentName,
  note,
  onName,
  onNoteText,
  onAssign,
  onNote,
}: {
  ticket: Ticket;
  busy: boolean;
  agentName: string;
  note: string;
  onName: (value: string) => void;
  onNoteText: (value: string) => void;
  onAssign: (ticketId: string, agentName: string) => Promise<boolean>;
  onNote: (ticketId: string, note: TicketNote) => Promise<boolean>;
}) {
  const takenBySomeoneElse = Boolean(ticket.assignee && ticket.assignee.toLowerCase() !== agentName.trim().toLowerCase());

  return (
    <div className="analysis">
      <h3>Assignment and note</h3>
      <p className="muted">The note stays on the desk. The customer does not see it.</p>
      <label>
        Your name
        <input value={agentName} onChange={(event) => onName(event.target.value)} required />
      </label>
      <button
        type="button"
        className="button button-quiet"
        disabled={busy || !agentName.trim() || takenBySomeoneElse}
        onClick={() => void onAssign(ticket.id, agentName.trim())}
      >
        {ticket.assignee ? "Assigned" : "Assign to me"}
      </button>
      {takenBySomeoneElse ? <p className="muted">Already assigned to {ticket.assignee}.</p> : null}
      <label>
        Internal note
        <textarea value={note} onChange={(event) => onNoteText(event.target.value)} rows={3} />
      </label>
      <button
        type="button"
        className="button button-quiet"
        disabled={busy || !agentName.trim() || !note.trim()}
        onClick={() => void onNote(ticket.id, { agent_name: agentName.trim(), note: note.trim() })}
      >
        Save note
      </button>
    </div>
  );
}

function ActivityList({ ticket }: { ticket: Ticket }) {
  const lines = [...(ticket.activity ?? [])].reverse();
  if (lines.length === 0) {
    return null;
  }
  return (
    <div className="analysis">
      <h3>Record</h3>
      <ul className="activity-list">
        {lines.map((item) => (
          <li key={`${item.at}-${item.action}`}>
            {item.agent_name} · {item.action} · {new Date(item.at).toLocaleString()}
            {item.detail ? ` · ${item.detail}` : ""}
          </li>
        ))}
      </ul>
    </div>
  );
}

function ReplyForm({
  ticket,
  busy,
  agentName,
  onName,
  onApprove,
}: {
  ticket: Ticket;
  busy: boolean;
  agentName: string;
  onName: (value: string) => void;
  onApprove: (ticketId: string, approval: TicketApproval) => Promise<boolean>;
}) {
  const [reply, setReply] = useState(ticket.approved_reply ?? ticket.suggested_reply ?? "");

  useEffect(() => {
    setReply(ticket.approved_reply ?? ticket.suggested_reply ?? "");
  }, [ticket]);

  async function handleApprove(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await onApprove(ticket.id, { agent_name: agentName, reply });
  }

  const approvedAt = ticket.approved_at ? new Date(ticket.approved_at).toLocaleString() : "";

  return (
    <form className="analysis" onSubmit={handleApprove}>
      <h3>Reply the customer will see</h3>
      {ticket.approved_at ? (
        <p className="muted">
          {ticket.agent_name} approved this on {approvedAt}. The customer sees it when they check their complaint.
        </p>
      ) : (
        <p className="muted">
          Edit the suggestion if you need to, then approve it. That marks the complaint resolved and records who sent it.
        </p>
      )}
      <label>
        Your name
        <input value={agentName} onChange={(event) => onName(event.target.value)} required />
      </label>
      <label>
        Reply
        <textarea value={reply} onChange={(event) => setReply(event.target.value)} rows={5} required />
      </label>
      <button type="submit" className="button" disabled={busy}>
        {ticket.approved_at ? "Update the reply" : "Approve reply"}
      </button>
    </form>
  );
}

function Analysis({
  ticket,
  busy,
  onAnalyze,
}: {
  ticket: Ticket;
  busy: boolean;
  onAnalyze: (ticketId: string) => Promise<boolean>;
}) {
  return (
    <section className="analysis">
      <h3>AI analysis</h3>
      {ticket.analysis_status === "completed" ? (
        <>
          <p>
            {ticket.category} · {ticket.priority} priority · {ticket.sentiment}
          </p>
          <p className="reply">{ticket.suggested_reply}</p>
        </>
      ) : null}
      {ticket.analysis_status === "skipped" ? (
        <p className="muted">Not analyzed yet. Add GROQ_API_KEY, restart the API, then analyze.</p>
      ) : null}
      {ticket.analysis_status === "failed" ? (
        <p className="muted">Groq could not analyze this complaint.</p>
      ) : null}
      <button
        type="button"
        className="button button-quiet"
        disabled={busy}
        onClick={() => void onAnalyze(ticket.id)}
      >
        {ticket.analysis_status === "completed" ? "Analyze again" : "Analyze complaint"}
      </button>
    </section>
  );
}
