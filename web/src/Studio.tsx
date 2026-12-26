import { submissionId } from "./steps";
import { useState } from "react";
import { create } from "zustand";
import { GripVertical, ArrowUp, ArrowDown, Trash2, Plus } from "lucide-react";
import { Flow, Action, reorder } from "./steps";
import { useQuery } from "@tanstack/react-query";

const initial: Flow = {
  site: "Ledger",
  name: "Outstanding invoices",
  steps: [
    { op: "read", target: "Balance", value: "" },
    { op: "table", target: "Invoices", value: "" },
  ],
};
const useDraft = create<{ flow: Flow; set: (f: Flow) => void }>((set) => ({
  flow: initial,
  set: (flow) => set({ flow }),
}));
export function clearDraft() {
  useDraft.setState({ flow: initial });
}
type Site = { name: string; url: string; enabled: boolean; writes: boolean };
export type Workspace = {
  accounts: { name: string; role: string; mfa: boolean }[];
  user: { name: string; tenant: string; role: string; mfa: boolean };
  sites: Site[];
  templates: Flow[];
  stats: { status: string; total: number; seconds: number | null }[];
  reports: {
    id: number;
    created: string;
    report: { task: string; passed: boolean; seconds: number }[];
  }[];
  models: {
    train: number;
    test: number;
    pairs: number;
    active: string;
    metrics: Record<string, { accuracy: number; log_loss: number }>;
  } | null;
};
type Props = {
  tab: number;
  w: Workspace;
  post: (path: string, data?: object, done?: (v: any) => void) => void;
  open: (n: number) => void;
  nav: (n: number) => void;
  busy: boolean;
  api: (path: string) => Promise<any>;
};
export function Studio({ tab, w, post, open, nav, busy, api }: Props) {
  const { flow, set } = useDraft();
  const [due, schedule] = useState(""),
    [notice, say] = useState(""),
    [seed, show] = useState(""),
    [code, enter] = useState("");
  const admin = w.user.role === "admin";
  const { data: audit, error } = useQuery({
    queryKey: ["audit"],
    queryFn: () => api("audit"),
    enabled: tab === 10 && admin,
    refetchInterval: 8000,
  });
  function update(i: number, patch: Partial<Action>) {
    set({
      ...flow,
      steps: flow.steps.map((s, n) => (n === i ? { ...s, ...patch } : s)),
    });
  }
  function move(i: number, j: number) {
    set({ ...flow, steps: reorder(flow.steps, i, j) });
  }
  return (
    <>
      {notice && <p role="status">{notice}</p>}
      {tab === 1 &&
        w.templates.map((f) => (
          <section key={f.name}>
            <h2>{f.name}</h2>
            <button
              onClick={() => {
                set(f);
                nav(4);
              }}
            >
              Edit {f.steps.length} steps · {f.site}
            </button>
          </section>
        ))}
      {tab === 3 &&
        w.sites.map((s) => (
          <section key={s.name}>
            <h2>{s.name}</h2>
            <small>{s.url}</small>
            <div className="line mt-4">
              {(["enabled", "writes"] as const).map((k) => (
                <label key={k}>
                  <input
                    type="checkbox"
                    disabled={!admin || busy}
                    checked={s[k]}
                    onChange={() => post("sites", { ...s, [k]: !s[k] })}
                  />
                  {k === "enabled"
                    ? "Allow site"
                    : "Allow approved interactions"}
                </label>
              ))}
            </div>
          </section>
        ))}
      {tab === 4 && w.user.role === "viewer" && (
        <p>Ask a workspace operator to run or save a workflow.</p>
      )}
      {tab === 4 && w.user.role !== "viewer" && (
        <>
          <p>
            Use the visible text or accessible label. All custom runs require
            approval. Values are recorded in history. Keep secrets out of these
            fields.
          </p>
          <div className="line">
            <label>
              Name
              <input
                maxLength={100}
                value={flow.name}
                onChange={(e) => set({ ...flow, name: e.target.value })}
              />
            </label>
            <label>
              Site
              <select
                value={flow.site}
                onChange={(e) => set({ ...flow, site: e.target.value })}
              >
                {w.sites.map((s) => (
                  <option key={s.name}>{s.name}</option>
                ))}
              </select>
            </label>
          </div>
          <ol className="p-0">
            {flow.steps.map((s, i) => (
              <li
                key={i}
                className="stage"
                draggable
                onDragStart={(e) =>
                  e.dataTransfer.setData("text/plain", String(i))
                }
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  move(Number(e.dataTransfer.getData("text/plain")), i);
                }}
              >
                <GripVertical />
                <small>{String(i + 1).padStart(2, "0")}</small>
                <select
                  aria-label={"Action " + (i + 1)}
                  value={s.op}
                  onChange={(e) => update(i, { op: e.target.value, value: "" })}
                >
                  {[
                    "read",
                    "table",
                    "fill",
                    "select",
                    "click",
                    "pages",
                    "expect",
                    "upload",
                    "download",
                  ].map((o) => (
                    <option key={o}>{o}</option>
                  ))}
                </select>
                <input
                  aria-label={"Target " + (i + 1)}
                  placeholder="Accessible label"
                  value={s.target}
                  maxLength={100}
                  onChange={(e) => update(i, { target: e.target.value })}
                />
                {["pages", "upload", "fill", "select", "expect"].includes(
                  s.op,
                ) && (
                  <input
                    aria-label={"Value " + (i + 1)}
                    maxLength={4000}
                    placeholder={
                      s.op === "pages"
                        ? "Pages (1–5)"
                        : s.op === "upload"
                          ? "Text file contents"
                          : "Value"
                    }
                    value={s.value}
                    onChange={(e) => update(i, { value: e.target.value })}
                  />
                )}
                <button
                  aria-label="Move up"
                  disabled={!i}
                  onClick={() => move(i, i - 1)}
                >
                  <ArrowUp />
                </button>
                <button
                  aria-label="Move down"
                  disabled={i === flow.steps.length - 1}
                  onClick={() => move(i, i + 1)}
                >
                  <ArrowDown />
                </button>
                <button
                  aria-label="Remove step"
                  onClick={() =>
                    set({
                      ...flow,
                      steps: flow.steps.filter((_, j) => i !== j),
                    })
                  }
                >
                  <Trash2 />
                </button>
              </li>
            ))}
          </ol>
          <div className="line">
            <button
              disabled={flow.steps.length >= 24}
              onClick={() =>
                set({
                  ...flow,
                  steps: [...flow.steps, { op: "read", target: "", value: "" }],
                })
              }
            >
              <Plus />
              Add step
            </button>
            <label>
              Start after
              <input
                type="datetime-local"
                value={due}
                onChange={(e) => schedule(e.target.value)}
              />
            </label>
          </div>
          <section className="line">
            <button
              disabled={busy}
              onClick={() =>
                post("templates", flow, () => say("Template saved"))
              }
            >
              Save template
            </button>
            <button
              className="primary"
              disabled={busy}
              onClick={() =>
                post(
                  "workflows",
                  {
                    ...flow,
                    token: submissionId(),
                    due: due ? new Date(due).toISOString() : null,
                  },
                  open,
                )
              }
            >
              Send for review
            </button>
          </section>
        </>
      )}
      {tab === 5 && (
        <>
          <p>
            All saved runs in {w.user.tenant}. Duration is the mean across timed
            runs.
          </p>
          {!w.stats.length && <p>No completed activity yet.</p>}
          {w.stats.map((r) => (
            <section key={r.status}>
              <div className="line">
                <strong>{r.status}</strong>
                <small>
                  {r.seconds != null
                    ? Number(r.seconds).toFixed(2) + " s · "
                    : ""}
                  {r.total} runs
                </small>
              </div>
              <meter
                className="w-full"
                value={r.total}
                max={w.stats.reduce((n, x) => n + x.total, 0)}
                aria-label={r.status}
              />
            </section>
          ))}
        </>
      )}
      {tab === 6 &&
        (w.models ? (
          <>
            <p>
              {w.models.train} training phrases · {w.models.test} held-out
              phrases · {w.models.pairs} element pairs
            </p>
            {Object.entries(w.models.metrics).map(([k, v]) => (
              <section key={k} className="line">
                <strong>
                  {k} {k === w.models?.active ? "· in use" : ""}
                </strong>
                <small>
                  {(v.accuracy * 100).toFixed(1)}% accuracy ·{" "}
                  {v.log_loss.toFixed(3)} log loss
                </small>
              </section>
            ))}
          </>
        ) : (
          <p>Run training to generate an evaluation.</p>
        ))}
      {tab === 7 && (
        <>
          {admin && (
            <button
              className="primary"
              disabled={busy}
              onClick={() =>
                post("benchmark", {}, () =>
                  say("Benchmark queued. Completed reports appear below."),
                )
              }
            >
              Approve Depot simulation benchmark
            </button>
          )}
          {!w.reports.length && <p>No benchmark recorded yet.</p>}
          {w.reports.map((r) => (
            <section key={r.id}>
              <h2>{new Date(r.created).toLocaleString()}</h2>
              {r.report.map((x, i) => (
                <p className="line" key={i}>
                  {x.task}
                  <small>
                    {x.passed ? "Passed" : "Failed"} · {x.seconds}s
                  </small>
                </p>
              ))}
            </section>
          ))}
        </>
      )}
      {tab === 10 &&
        (admin ? (
          <>
            <form
              className="grid gap-3 sm:grid-cols-2"
              onSubmit={(e) => {
                e.preventDefault();
                const form = e.currentTarget;
                post("accounts", Object.fromEntries(new FormData(form)), () => {
                  form.reset();
                  say("Account created");
                });
              }}
            >
              <label>
                Tenant
                <input name="tenant" required defaultValue={w.user.tenant} />
              </label>
              <label>
                Name
                <input name="name" required />
              </label>
              <label>
                Password
                <input name="key" type="password" minLength={14} required />
              </label>
              <label>
                Role
                <select name="role">
                  <option>viewer</option>
                  <option>operator</option>
                  <option>admin</option>
                </select>
              </label>
              <button disabled={busy} className="primary">
                Create account
              </button>
            </form>
            <h2>Workspace accounts</h2>
            {w.accounts.map((a) => (
              <section key={a.name} className="line">
                {a.name}
                <small>
                  {a.role} · {a.mfa ? "MFA enabled" : "Password only"}
                </small>
              </section>
            ))}
            <h2>Verified audit trail</h2>
            {error && <p role="alert">{error.message}</p>}
            {audit?.map((r: any) => (
              <section key={r.id} className="line">
                {r.actor} · {r.action}
                <small>{new Date(r.stamp).toLocaleString()}</small>
              </section>
            ))}
          </>
        ) : (
          <p>Administrator access required.</p>
        ))}
      {tab === 11 && (
        <>
          <h2>
            {w.user.name} · {w.user.role}
          </h2>
          <button
            onClick={() =>
              post("revoke", {}, () => say("Other sessions revoked"))
            }
          >
            Sign out other sessions
          </button>
          <section>
            {w.user.mfa ? (
              "Authenticator enabled"
            ) : seed ? (
              <>
                <p>Add this key to your authenticator</p>
                <code>{seed}</code>
                <label>
                  Verification code
                  <input value={code} onChange={(e) => enter(e.target.value)} />
                </label>
                <button
                  onClick={() => post("mfa", { code }, () => show(""))}
                  disabled={code.length !== 6}
                >
                  Verify
                </button>
              </>
            ) : (
              <button onClick={() => post("mfa", {}, show)}>
                Set up an authenticator
              </button>
            )}
          </section>
        </>
      )}
    </>
  );
}
