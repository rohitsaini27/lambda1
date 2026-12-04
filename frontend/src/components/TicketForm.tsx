import { useEffect, useState, type FormEvent } from "react";

import type { TicketDraft } from "../types";

type TicketFormProps = {
  busy: boolean;
  defaultEmail?: string;
  onSubmit: (draft: TicketDraft) => Promise<boolean>;
};

export function TicketForm({ busy, defaultEmail = "", onSubmit }: TicketFormProps) {
  const [customerName, setCustomerName] = useState("");
  const [customerEmail, setCustomerEmail] = useState(defaultEmail);
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (defaultEmail) {
      setCustomerEmail(defaultEmail);
    }
  }, [defaultEmail]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const saved = await onSubmit({
      customer_name: customerName,
      customer_email: customerEmail,
      message,
    });
    if (!saved) {
      return;
    }
    setCustomerName("");
    setCustomerEmail(defaultEmail);
    setMessage("");
  }

  return (
    <form className="card" onSubmit={handleSubmit}>
      <h2>New complaint</h2>
      <label>
        Customer name
        <input
          value={customerName}
          onChange={(event) => setCustomerName(event.target.value)}
          maxLength={100}
          required
        />
      </label>
      <label>
        Email
        <input
          type="email"
          value={customerEmail}
          onChange={(event) => setCustomerEmail(event.target.value)}
          maxLength={200}
          required
        />
      </label>
      <label>
        Message
        <textarea
          value={message}
          onChange={(event) => setMessage(event.target.value)}
          maxLength={5000}
          rows={6}
          placeholder="I paid $65 for my subscription, but my account is still inactive."
          required
        />
      </label>
      <button type="submit" className="button" disabled={busy}>
        Save complaint
      </button>
    </form>
  );
}
