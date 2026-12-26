import { useEffect, useState } from "react";
import "./style.css";

interface Row {
  claim_id: string;
  name: string;
  summary: string;
  status: string;
  amount_claimed: number;
}
interface Claim extends Row {
  customer: { name: string };
  claim_type: string;
  incident_date: string;
  submitted_on: string;
  incident_location: string;
  policy: { policy_id: string };
  plan: { name: string };
  benefits: unknown[];
  story: string;
  items: { description: string; amount: number; category: string }[];
  documents: { name: string; content: string; type: string }[];
  decision: null | {
    outcome: string;
    explanation: string;
    section: string;
    calculation: string;
    payout: number;
  };
  signed: boolean;
  paid: number | null;
}
const money = (n: number) =>
  n.toLocaleString("en-US", { style: "currency", currency: "USD" });
const label = (s: string) =>
  s.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
async function api<T>(path: string, body?: object): Promise<T> {
  const response = await fetch(
    "/api/" + path,
    body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        }
      : undefined,
  );
  if (!response.ok) throw new Error("Request failed");
  return (await response.json()) as T;
}

function useData<T>(
  path: string,
  load: (path: string) => Promise<T> = api,
): { data?: T; failed?: boolean } | undefined {
  const [result, set] = useState<{
    path: string;
    data?: T;
    failed?: boolean;
  }>();
  useEffect(() => {
    let active = true;
    let timer: number;
    async function refresh() {
      try {
        const data = await load(path);
        if (active) set({ path, data });
      } catch {
        if (active) set({ path, failed: true });
      }
      if (active && path !== "instructions")
        timer = window.setTimeout(() => {
          void refresh();
        }, 1500);
    }
    void refresh();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [path, load]);
  return result?.path === path ? result : undefined;
}

function Status({ state }: { readonly state: string }) {
  return (
    <span className="badge" data-state={state}>
      {label(state)}
    </span>
  );
}

function Fields({ value }: { readonly value: unknown }) {
  if (Array.isArray(value))
    return value.length ? (
      <ol>
        {value.map((v: unknown, i) => (
          <li key={i}>
            <Fields value={v} />
          </li>
        ))}
      </ol>
    ) : (
      <>None</>
    );
  if (value && typeof value === "object")
    return (
      <dl>
        {Object.entries(value).map(([k, v]: [string, unknown]) => (
          <div key={k}>
            <dt>{label(k)}</dt>
            <dd>
              {typeof v === "number" && !k.endsWith("hours") ? (
                money(v)
              ) : (
                <Fields value={v} />
              )}
            </dd>
          </div>
        ))}
      </dl>
    );
  return <>{String(value)}</>;
}

function Decision({ claim }: { readonly claim: Claim }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const [receipt, setReceipt] = useState<Claim>();
  const d = claim.decision;
  if (!d)
    return (
      <section>
        <h2>Decision</h2>
        <p className="muted">No decision yet</p>
      </section>
    );
  const pending = claim.status === "waiting for sign-off";
  const paid = claim.paid ?? receipt?.paid;
  async function pay(amount: number) {
    setBusy(true);
    setError(false);
    const path = "claims/" + claim.claim_id;
    try {
      if (pending) await api(path + "/sign-off", {});
      setReceipt(await api<Claim>(path + "/pay", { amount }));
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  }
  return (
    <section>
      <h2>Decision</h2>
      <h3>
        {label(d.outcome)} · {money(d.payout)}
      </h3>
      <p>{d.explanation}</p>
      <strong>{d.section}</strong>
      <p>{d.calculation}</p>
      {claim.signed && <p>Handler signed off</p>}
      {paid && <strong>Paid {money(paid)}</strong>}
      {!paid && d.outcome === "approve" && (
        <button
          className="action"
          disabled={busy}
          onClick={() => {
            void pay(d.payout);
          }}
        >
          {pending ? "Sign off and pay" : "Retry payment"} {money(d.payout)}
        </button>
      )}
      {error && !paid && (
        <p role="alert">Payment incomplete. Check status and retry.</p>
      )}
    </section>
  );
}

function Activity({ path }: { readonly path: string }) {
  const events = useData<{ message: string }[]>(path + "/events");
  return (
    <section>
      <h2>Agent activity</h2>
      {events?.failed && <p>Activity unavailable</p>}
      {events?.data?.length === 0 && (
        <p className="muted">Waiting for the agent to start</p>
      )}
      <ol className="events" aria-live="polite">
        {events?.data?.map((e, i) => (
          <li key={i}>{e.message}</li>
        ))}
      </ol>
    </section>
  );
}

function Detail({ id }: { readonly id: string }) {
  const path = "claims/" + id;
  const result = useData<Claim>(path);
  const c = result?.data;
  if (!c)
    return <p>{result?.failed ? "Claim unavailable" : "Loading claim…"}</p>;
  return (
    <article>
      <section className="hero">
        <div className="line">
          <code>{id}</code>
          <Status state={c.status} />
        </div>
        <h1>{c.summary}</h1>
        <div className="facts">
          <div>
            Customer<b>{c.customer.name}</b>
          </div>
          <div>
            Policy<b>{c.plan.name}</b>
          </div>
          <div>
            Claimed<b>{money(c.amount_claimed)}</b>
          </div>
        </div>
      </section>
      <div className="columns">
        <div>
          <section>
            <h2>Claim details</h2>
            <p className="muted">
              {label(c.claim_type)} · {c.incident_location}
            </p>
            <p>
              Incident {c.incident_date} · Filed {c.submitted_on}
            </p>
            <h3>Customer statement</h3>
            <p>{c.story}</p>
            <h3>Expenses</h3>
            {c.items.map((item, i) => (
              <div className="line expense" key={i}>
                <span>
                  {item.description}
                  <small>{label(item.category)}</small>
                </span>
                <code>{money(item.amount)}</code>
              </div>
            ))}
          </section>
          <section>
            <h2>Supporting documents ({c.documents.length})</h2>
            {c.documents.map((doc, i) => (
              <details key={i}>
                <summary>{doc.name}</summary>
                <small>{label(doc.type)}</small>
                <p>{doc.content}</p>
              </details>
            ))}
          </section>
        </div>
        <aside>
          <Decision claim={c} />
          <Activity path={path} />
          <section>
            <h2>Records</h2>
            <details>
              <summary>Customer and history</summary>
              <Fields value={c.customer} />
            </details>
            <details>
              <summary>Policy · {c.policy.policy_id}</summary>
              <Fields value={c.policy} />
            </details>
            <details>
              <summary>Plan and add-ons</summary>
              <Fields value={c.plan} />
              <Fields value={c.benefits} />
            </details>
          </section>
        </aside>
      </div>
    </article>
  );
}

function Queue() {
  const result = useData<Row[]>("claims");
  const [selected, select] = useState("");
  const [filter, setFilter] = useState("");
  const rows = result?.data;
  if (!rows)
    return (
      <p>
        {result?.failed ? "Queue unavailable. Retrying…" : "Loading queue…"}
      </p>
    );
  if (!rows.length) return <p>No claims</p>;
  const visible = rows.filter((r) => !filter || r.status === filter);
  const id =
    visible.find((r) => r.claim_id === selected)?.claim_id ??
    visible[0]?.claim_id;
  return (
    <main>
      <section className="queue">
        <h2>
          Claims queue <code>{rows.length}</code>
        </h2>
        <select
          aria-label="Filter by status"
          value={filter}
          onChange={(e) => {
            setFilter(e.target.value);
          }}
        >
          <option value="">All statuses</option>
          {["waiting", "in progress", "waiting for sign-off", "decided"].map(
            (s) => (
              <option key={s} value={s}>
                {label(s)} ({rows.filter((r) => r.status === s).length})
              </option>
            ),
          )}
        </select>
        <div className="list">
          {!visible.length && <p>No matching claims</p>}
          {visible.map((r) => (
            <button
              key={r.claim_id}
              aria-current={id === r.claim_id}
              onClick={() => {
                select(r.claim_id);
              }}
            >
              <span className="line">
                <code>{r.claim_id}</code>
                <Status state={r.status} />
              </span>
              <span className="line">
                <b>{r.name}</b>
                <code>{money(r.amount_claimed)}</code>
              </span>
              <span className="summary">{r.summary}</span>
            </button>
          ))}
        </div>
      </section>
      {id && <Detail key={id} id={id} />}
    </main>
  );
}

function Instructions() {
  const result = useData<string>("instructions");
  return (
    <section className="instructions">
      <h1>Agent instructions</h1>
      <p>{result?.failed ? "Instructions unavailable" : result?.data}</p>
    </section>
  );
}

export function App() {
  const [show, toggle] = useState(false);
  return (
    <>
      <header>
        <nav>
          <strong>
            <svg width="30" height="34" viewBox="0 0 30 34" aria-hidden="true">
              <path
                fill="#92c3ff"
                d="M1 6 15 1 29 6V16Q29 26 15 33Q1 26 1 16Z"
              />
              <path
                fill="none"
                stroke="#04232e"
                strokeWidth="3"
                d="m8 16 5 5 9-11"
              />
            </svg>
            UnderCover
          </strong>
          <button
            aria-pressed={!show}
            onClick={() => {
              toggle(false);
            }}
          >
            Claims
          </button>
          <button
            aria-pressed={show}
            onClick={() => {
              toggle(true);
            }}
          >
            Instructions
          </button>
        </nav>
      </header>
      <div hidden={show}>
        <Queue />
      </div>
      {show && <Instructions />}
    </>
  );
}
