import { useEffect, useMemo, useState, type FormEvent } from "react";

import {
  analyzeTicket,
  approveTicket,
  assignTicket,
  clearAgentKey,
  deleteTicket,
  getApiHealth,
  getDatabaseHealth,
  hasAgentKey,
  hideTicket,
  listTickets,
  restoreTicket,
  saveAgentKey,
  saveNote,
  updateTicket,
} from "./api";
import { CustomerPage } from "./components/CustomerPage";
import { HealthBar } from "./components/HealthBar";
import { TicketDetail } from "./components/TicketDetail";
import { TicketList } from "./components/TicketList";
import type { Ticket, TicketApproval, TicketChanges, TicketNote } from "./types";

function currentPath(): string {
  return window.location.pathname.replace(/\/$/, "") || "/";
}

export function App() {
  const [path, setPath] = useState(currentPath);

  useEffect(() => {
    const onPop = () => setPath(currentPath());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const isDesk = path === "/desk";
  const params = new URLSearchParams(window.location.search);

  if (isDesk) {
    return (
      <div className="page">
        <header className="header">
          <div>
            <p className="eyebrow">Agent</p>
            <h1>Agent desk</h1>
          </div>
        </header>
        <Desk />
      </div>
    );
  }

  return (
    <div className="page">
      <header className="header">
        <div>
          <p className="eyebrow">Customer support</p>
          <h1>Your complaints</h1>
        </div>
      </header>
      <CustomerPage initialReference={params.get("id") ?? ""} initialEmail={params.get("email") ?? ""} />
    </div>
  );
}

function Desk() {
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [apiLabel, setApiLabel] = useState("Checking API");
  const [apiOk, setApiOk] = useState(false);
  const [databaseLabel, setDatabaseLabel] = useState("Checking database");
  const [databaseOk, setDatabaseOk] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [unlocked, setUnlocked] = useState(hasAgentKey);
  const [agentKey, setAgentKey] = useState("");
  const [showingRemoved, setShowingRemoved] = useState(false);

  const ordered = useMemo(() => sortByPriority(tickets), [tickets]);
  const selectedTicket = ordered.find((ticket) => ticket.id === selectedId) ?? null;

  useEffect(() => {
    if (unlocked) {
      void refresh(showingRemoved);
    }
  }, [unlocked, showingRemoved]);

  async function refresh(removed = showingRemoved) {
    setError("");
    try {
      const health = await getApiHealth();
      setApiOk(health.status === "ok");
      setApiLabel(health.status === "ok" ? "API running" : "API not ready");
    } catch {
      setApiOk(false);
      setApiLabel("API unreachable");
      setDatabaseOk(false);
      setDatabaseLabel("Database unknown");
      setTickets([]);
      setError("Start the FastAPI server on port 8000, then refresh this page.");
      return;
    }

    const database = await getDatabaseHealth();
    setDatabaseOk(database.ok);
    setDatabaseLabel(database.label);

    try {
      const nextTickets = await listTickets(removed);
      setTickets(nextTickets);
      setSelectedId((current) =>
        nextTickets.some((ticket) => ticket.id === current) ? current : null,
      );
    } catch (caught) {
      const message = caught instanceof Error ? caught.message : "Could not load complaints.";
      if (message === "The agent key is wrong.") {
        clearAgentKey();
        setUnlocked(false);
      }
      setTickets([]);
      setError(message);
    }
  }

  async function run(action: () => Promise<void>): Promise<boolean> {
    setBusy(true);
    setError("");
    try {
      await action();
      return true;
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "The request failed.");
      return false;
    } finally {
      setBusy(false);
    }
  }

  function replaceTicket(updated: Ticket) {
    setTickets((current) => current.map((ticket) => (ticket.id === updated.id ? updated : ticket)));
  }

  function handleUnlock(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    saveAgentKey(agentKey.trim());
    setUnlocked(true);
  }

  function handleSignOut() {
    clearAgentKey();
    setUnlocked(false);
    setTickets([]);
    setSelectedId(null);
    setAgentKey("");
  }

  function handleSave(changes: TicketChanges): Promise<boolean> {
    if (!selectedTicket) {
      return Promise.resolve(false);
    }
    const ticketId = selectedTicket.id;
    return run(async () => {
      replaceTicket(await updateTicket(ticketId, changes));
    });
  }

  function handleAnalyze(ticketId: string): Promise<boolean> {
    return run(async () => {
      replaceTicket(await analyzeTicket(ticketId));
    });
  }

  function handleAssign(ticketId: string, agentName: string): Promise<boolean> {
    return run(async () => {
      replaceTicket(await assignTicket(ticketId, agentName));
    });
  }

  function handleNote(ticketId: string, note: TicketNote): Promise<boolean> {
    return run(async () => {
      replaceTicket(await saveNote(ticketId, note));
    });
  }

  function handleApprove(ticketId: string, approval: TicketApproval): Promise<boolean> {
    return run(async () => {
      replaceTicket(await approveTicket(ticketId, approval));
    });
  }

  function dropTicket(ticketId: string) {
    setTickets((current) => current.filter((ticket) => ticket.id !== ticketId));
    setSelectedId((current) => (current === ticketId ? null : current));
  }

  function handleHide(ticketId: string): Promise<boolean> {
    const confirmed = window.confirm("Remove this complaint from the queue? It stays saved, and you can restore it.");
    if (!confirmed) {
      return Promise.resolve(false);
    }
    return run(async () => {
      await hideTicket(ticketId);
      dropTicket(ticketId);
    });
  }

  function handleRestore(ticketId: string): Promise<boolean> {
    return run(async () => {
      await restoreTicket(ticketId);
      dropTicket(ticketId);
    });
  }

  function handleDelete(ticketId: string): Promise<boolean> {
    const confirmed = window.confirm("Delete this complaint forever? This cannot be undone.");
    if (!confirmed) {
      return Promise.resolve(false);
    }
    return run(async () => {
      await deleteTicket(ticketId);
      dropTicket(ticketId);
    });
  }

  if (!unlocked) {
    return (
      <main className="customer-page">
        <form className="card" onSubmit={handleUnlock}>
          <h2>Agent sign in</h2>
          <p className="muted">This key is AGENT_KEY in backend/.env. Customers do not have it.</p>
          {error ? <p className="banner">{error}</p> : null}
          <label>
            Agent key
            <input
              type="password"
              value={agentKey}
              onChange={(event) => setAgentKey(event.target.value)}
              required
            />
          </label>
          <button type="submit" className="button">
            Open the desk
          </button>
        </form>
      </main>
    );
  }

  return (
    <>
      <div className="header-actions desk-toolbar">
        <HealthBar apiLabel={apiLabel} apiOk={apiOk} databaseLabel={databaseLabel} databaseOk={databaseOk} />
        <button type="button" className="button button-quiet" onClick={() => void refresh()} disabled={busy}>
          Refresh
        </button>
        <button type="button" className="button button-quiet" onClick={handleSignOut}>
          Sign out
        </button>
      </div>
      {error ? <p className="banner">{error}</p> : null}
      <main className="layout layout-desk">
        <TicketList
          tickets={ordered}
          selectedId={selectedId}
          showingRemoved={showingRemoved}
          onSelect={setSelectedId}
          onToggleRemoved={() => setShowingRemoved((current) => !current)}
        />
        {selectedTicket ? (
          <TicketDetail
            key={selectedTicket.id}
            ticket={selectedTicket}
            busy={busy}
            onSave={handleSave}
            onDelete={handleDelete}
            onHide={handleHide}
            onRestore={handleRestore}
            onAnalyze={handleAnalyze}
            onApprove={handleApprove}
            onAssign={handleAssign}
            onNote={handleNote}
          />
        ) : (
          <section className="card">
            <h2>Review</h2>
            <p className="muted">Select a complaint. High priority is at the top of the queue.</p>
          </section>
        )}
      </main>
    </>
  );
}

function sortByPriority(tickets: Ticket[]): Ticket[] {
  const rank: Record<string, number> = { High: 0, Medium: 1, Low: 2 };
  return [...tickets].sort((left, right) => {
    const leftOpen = left.status === "resolved" ? 1 : 0;
    const rightOpen = right.status === "resolved" ? 1 : 0;
    if (leftOpen !== rightOpen) {
      return leftOpen - rightOpen;
    }
    const byPriority = (rank[left.priority ?? ""] ?? 3) - (rank[right.priority ?? ""] ?? 3);
    if (byPriority !== 0) {
      return byPriority;
    }
    const byAge = left.created_at.localeCompare(right.created_at);
    return leftOpen === 0 ? byAge : -byAge;
  });
}
