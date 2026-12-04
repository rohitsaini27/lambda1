// These strings match the TicketStatus values accepted by the API.
export type TicketStatus = "open" | "in_progress" | "resolved";

export type TicketActivity = {
  agent_name: string;
  action: string;
  detail: string;
  at: string;
};
export type AnalysisStatus = "completed" | "skipped" | "failed";

export type Ticket = {
  id: string;
  reference: string | null;
  customer_name: string;
  customer_email: string;
  message: string;
  status: TicketStatus;
  created_at: string;
  category: string | null;
  priority: string | null;
  sentiment: string | null;
  suggested_reply: string | null;
  analysis_status: AnalysisStatus;
  approved_reply: string | null;
  approved_at: string | null;
  agent_name: string | null;
  assignee: string | null;
  internal_note: string | null;
  activity: TicketActivity[];
  deleted_at: string | null;
};

export type CustomerTicket = {
  id: string;
  reference: string | null;
  message: string;
  status: TicketStatus;
  created_at: string;
  approved_reply: string | null;
  approved_at: string | null;
  agent_name: string | null;
  removed: boolean;
};

export type TicketApproval = {
  agent_name: string;
  reply: string;
};

export type TicketDraft = {
  customer_name: string;
  customer_email: string;
  message: string;
};

export type TicketChanges = TicketDraft & {
  status: TicketStatus;
  agent_name?: string;
};

export type TicketNote = {
  agent_name: string;
  note: string;
};
