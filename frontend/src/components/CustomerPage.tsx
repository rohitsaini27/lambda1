import { useEffect, useState, type FormEvent } from "react";

import { createTicket, lookupTicket } from "../api";
import { statusLabel } from "../status";
import type { CustomerTicket, TicketDraft } from "../types";
import { TicketForm } from "./TicketForm";

const STORAGE_KEY = "myComplaints";

type SavedComplaint = {
  reference: string;
  email: string;
};

type CustomerPageProps = {
  initialReference: string;
  initialEmail: string;
};

export function CustomerPage({ initialReference, initialEmail }: CustomerPageProps) {
  const [saved, setSaved] = useState<SavedComplaint[]>([]);
  const [tickets, setTickets] = useState<CustomerTicket[]>([]);
  const [selectedReference, setSelectedReference] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [number, setNumber] = useState(initialReference);
  const [email, setEmail] = useState(initialEmail);
  const [showAdd, setShowAdd] = useState(false);

  const selected = tickets.find((ticket) => (ticket.reference ?? ticket.id) === selectedReference) ?? null;
  const sessionEmail = saved[0]?.email ?? "";

  useEffect(() => {
    const stored = readSaved();
    const withLink = remember(stored, initialReference, initialEmail);
    setSaved(withLink);
    if (withLink[0]) {
      setSelectedReference(withLink[0].reference);
    }
    void loadTickets(withLink, setTickets, setError);
  }, [initialEmail, initialReference]);

  async function handleCreate(draft: TicketDraft): Promise<boolean> {
    setBusy(true);
    setError("");
    try {
      const created = await createTicket(draft);
      const next = remember(saved, created.reference ?? created.id, created.customer_email);
      setSaved(next);
      setTickets((current) => [toCustomerTicket(created), ...current.filter((ticket) => ticket.id !== created.id)]);
      setSelectedReference(created.reference ?? created.id);
      return true;
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The complaint could not be saved.");
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function handleAdd(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const ticket = await lookupTicket(number.trim(), email.trim());
      const next = remember(saved, ticket.reference ?? ticket.id, email.trim());
      setSaved(next);
      setTickets((current) => [ticket, ...current.filter((item) => item.id !== ticket.id)]);
      setSelectedReference(ticket.reference ?? ticket.id);
      setNumber("");
      setShowAdd(false);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not find that complaint.");
    } finally {
      setBusy(false);
    }
  }

  function handleSignOut() {
    localStorage.removeItem(STORAGE_KEY);
    setSaved([]);
    setTickets([]);
    setSelectedReference(null);
    setShowAdd(false);
    setError("");
  }

  return (
    <main className="layout layout-desk">
      <div>
        {error ? <p className="banner">{error}</p> : null}
        {sessionEmail ? <p className="muted session-line">This browser is signed in as {sessionEmail}</p> : null}
        <TicketForm busy={busy} defaultEmail={sessionEmail} onSubmit={handleCreate} />
        {saved.length === 0 || showAdd ? (
          <form className="card add-number" onSubmit={handleAdd}>
            <h2>Already have a number?</h2>
            <p className="muted">The complaint number is enough. Email is optional.</p>
            <label>
              Complaint number
              <input value={number} onChange={(event) => setNumber(event.target.value)} placeholder="CS-K7M4P2" required />
            </label>
            <label>
              Email
              <input type="email" value={email} onChange={(event) => setEmail(event.target.value)} />
            </label>
            <button type="submit" className="button button-quiet" disabled={busy}>
              Add to my list
            </button>
          </form>
        ) : (
          <button type="button" className="button button-quiet add-number" onClick={() => setShowAdd(true)}>
            Add another number
          </button>
        )}
      </div>
      <section className="card">
        <div className="ticket-list-header">
          <h2>Your complaints</h2>
          {saved.length > 0 ? (
            <button type="button" className="button button-quiet" onClick={handleSignOut}>
              Sign out
            </button>
          ) : null}
          <button
            type="button"
            className="button button-quiet"
            disabled={busy}
            onClick={() => void loadTickets(saved, setTickets, setError)}
          >
            Refresh
          </button>
        </div>
        {saved.length === 0 ? (
          <p className="muted">Complaints you send from this browser show up here, with their status and reply.</p>
        ) : (
          <ul className="ticket-list">
            {saved.map((item) => {
              const ticket = tickets.find((row) => (row.reference ?? row.id) === item.reference);
              const label = ticket ? statusLabel(ticket.status) : "Checking";
              return (
                <li key={item.reference}>
                  <button
                    type="button"
                    className={item.reference === selectedReference ? "ticket-row is-selected" : "ticket-row"}
                    onClick={() => setSelectedReference(item.reference)}
                  >
                    <span className="ticket-row-top">
                      <strong className="reference">{item.reference}</strong>
                      <span className={ticket ? `status status-${ticket.status}` : "status"}>{label}</span>
                    </span>
                    <span className="muted ticket-preview">{ticket?.message ?? item.email}</span>
                  </button>
                </li>
              );
            })}
          </ul>
        )}
        {selected ? <CustomerResult ticket={selected} /> : null}
      </section>
    </main>
  );
}

function CustomerResult({ ticket }: { ticket: CustomerTicket }) {
  return (
    <div className="analysis">
      <h3>{ticket.removed ? "Removed" : statusLabel(ticket.status)}</h3>
      {ticket.removed ? <p className="muted">An agent removed this complaint from the queue.</p> : null}
      <p className="muted">Received {new Date(ticket.created_at).toLocaleString()}</p>
      <p>{ticket.message}</p>
      {ticket.approved_reply ? (
        <>
          <h3>Reply</h3>
          <p className="reply">{ticket.approved_reply}</p>
          <p className="muted">
            {ticket.agent_name ? `${ticket.agent_name} · ` : ""}
            {ticket.approved_at ? new Date(ticket.approved_at).toLocaleString() : ""}
          </p>
        </>
      ) : (
        <p className="muted">An agent has not sent a reply yet.</p>
      )}
    </div>
  );
}

function toCustomerTicket(created: {
  id: string;
  reference: string | null;
  message: string;
  status: CustomerTicket["status"];
  created_at: string;
  approved_reply: string | null;
  approved_at: string | null;
  agent_name: string | null;
}): CustomerTicket {
  return {
    id: created.id,
    reference: created.reference,
    message: created.message,
    status: created.status,
    created_at: created.created_at,
    approved_reply: created.approved_reply,
    approved_at: created.approved_at,
    agent_name: created.agent_name,
    removed: false,
  };
}

async function loadTickets(
  items: SavedComplaint[],
  setTickets: (tickets: CustomerTicket[]) => void,
  setError: (message: string) => void,
) {
  const loaded = await Promise.all(
    items.map(async (item) => {
      try {
        return await lookupTicket(item.reference, item.email);
      } catch {
        return null;
      }
    }),
  );
  const tickets = loaded.filter((ticket): ticket is CustomerTicket => ticket !== null);
  setTickets(tickets);
  if (items.length > 0 && tickets.length === 0) {
    setError("Saved complaints could not be loaded. Check that the API is running.");
  }
}

function remember(current: SavedComplaint[], reference: string, email: string): SavedComplaint[] {
  const cleanReference = reference.replace(/\s/g, "").trim().toUpperCase();
  const cleanEmail = email.trim();
  if (!cleanReference) {
    return current;
  }
  const next = [
    { reference: cleanReference, email: cleanEmail },
    ...current.filter((item) => item.reference !== cleanReference),
  ];
  localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  return next;
}

function readSaved(): SavedComplaint[] {
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "[]");
    if (!Array.isArray(parsed)) {
      return [];
    }
    return parsed.filter(
      (item): item is SavedComplaint =>
        typeof item === "object" &&
        item !== null &&
        "reference" in item &&
        "email" in item &&
        typeof item.reference === "string" &&
        typeof item.email === "string",
    );
  } catch {
    return [];
  }
}
