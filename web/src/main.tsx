import { submissionId } from "./steps";
import { Studio, Workspace, clearDraft } from "./Studio";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import {
  createHashHistory,
  createRootRoute,
  createRoute,
  createRouter,
  RouterProvider,
  useRouterState,
} from "@tanstack/react-router";
import {
  Workflow,
  ChartColumn,
  BrainCircuit,
  Timer,
  Folder,
  Bell,
  Users,
  Settings,
} from "lucide-react";
const queries = new QueryClient();
let rotating: Promise<Response> | null = null;
import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Check,
  ChevronRight,
  Command,
  Download,
  Layers,
  LogOut,
  Monitor,
  Play,
  RotateCcw,
  ShieldCheck,
  SlidersHorizontal,
} from "lucide-react";
import "@fontsource/ibm-plex-sans/latin-400.css";
import "@fontsource/ibm-plex-sans/latin-500.css";
import "@fontsource/ibm-plex-sans/latin-600.css";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "./style.css";
type Run = {
  id: number;
  instruction: string;
  status: string;
  created: string;
  plan: {
    intent: string;
    confidence: number;
    site?: string;
    steps?: object[];
    origin?: string;
    threshold?: number;
    sku?: string;
    quantity?: number;
  };
  due?: string;
  result?: { output?: unknown[]; message: string; rows?: string[][] };
  changed: boolean;
};
type Step = { id: number; label: string; at: string; capture: boolean };
const templates = [
  "Export stock below 10",
  "Read dashboard summary",
  "Restock KB-101 with 8 units",
];
const headings = [
  "Run desk",
  "Templates",
  "Approvals",
  "Site rules",
  "Workflow builder",
  "Analytics",
  "Models",
  "Benchmarks",
  "Artifacts",
  "Notifications",
  "Administration",
  "Settings",
];
const icons = [
  Layers,
  BookOpen,
  ShieldCheck,
  SlidersHorizontal,
  Workflow,
  ChartColumn,
  BrainCircuit,
  Timer,
  Folder,
  Bell,
  Users,
  Settings,
];
const clock = (s: string) => new Date(s).toLocaleTimeString("en-GB");
function Brand() {
  return (
    <strong className="brand">
      <svg width="35" height="35" viewBox="0 0 40 40" aria-hidden>
        <circle cx="20" cy="20" r="17" fill="none" stroke="currentColor" />
        <path d="M4 36L15 15 36 4 25 25Z" fill="#ff6949" />
        <path d="M4 36L15 15 25 25Z" fill="currentColor" />
      </svg>
      Navigator
    </strong>
  );
}
function App() {
  const [signed, sign] = useState<boolean | null>(null),
    [key, setKey] = useState(""),
    [error, err] = useState(""),
    [runs, setRuns] = useState<Run[]>([]),
    [review, setReview] = useState(false),
    [tenant, workspace] = useState("local"),
    [name, identify] = useState("operator"),
    [code, otp] = useState(""),
    [selected, select] = useState(0),
    [task, set] = useState(templates[0]),
    [changed, change] = useState(false),
    [steps, log] = useState<Step[]>([]),
    [frame, view] = useState(0),
    [busy, lock] = useState(false),
    [filter, search] = useState("");
  const usePath = useRouterState({ select: (s) => s.location.pathname });
  const tab = Math.max(
    0,
    headings.findIndex(
      (h) => "/" + h.replaceAll(" ", "-").toLowerCase() === usePath,
    ),
  );
  function go(i: number) {
    router.navigate({
      to: "/" + headings[i].replaceAll(" ", "-").toLowerCase(),
    });
  }
  const { data: w, error: issue } = useQuery<Workspace>({
    queryKey: ["workspace"],
    enabled: !!signed,
    queryFn: () => api("workspace"),
    refetchInterval: 6000,
  });
  useEffect(() => {
    if (!selected || !signed) return;
    const socket = new WebSocket(
      (location.protocol === "https:" ? "wss://" : "ws://") +
        location.host +
        "/live/" +
        selected,
    );
    socket.onmessage = (e) => log(JSON.parse(e.data));
    return () => socket.close();
  }, [selected, signed]);
  const viewer = w?.user.role === "viewer";
  const run = runs.find((r) => r.id === selected),
    pending = runs.filter((r) => r.status === "Review");
  const frames = steps.filter((s) => s.capture);
  async function api(path: string, data?: object) {
    let r = await fetch(
      "/api/" + path,
      data
        ? {
            method: "POST",
            body: JSON.stringify(data),
            headers: {
              "Content-Type": "application/json",
              "X-Navigator": "local",
            },
          }
        : {},
    );
    if (r.status === 401 && path !== "login") {
      rotating ??= fetch("/api/refresh", {
        method: "POST",
        headers: { "X-Navigator": "local" },
      }).finally(() => (rotating = null));
      if ((await rotating).ok)
        r = await fetch(
          "/api/" + path,
          data
            ? {
                method: "POST",
                body: JSON.stringify(data),
                headers: {
                  "Content-Type": "application/json",
                  "X-Navigator": "local",
                },
              }
            : {},
        );
    }
    if (r.status === 401) {
      queries.clear();
      clearDraft();
      setRuns([]);
      select(0);
      log([]);
      sign(false);
      if (!data) return;
    }
    const value = await r.json();
    if (!r.ok)
      throw Error(
        typeof value.detail === "string" ? value.detail : "Check your input.",
      );
    return value;
  }
  async function refresh() {
    const value = await api("runs");
    if (value) {
      sign(true);
      setRuns(value.runs);
      setReview(value.review);
    }
  }
  useEffect(() => {
    if (signed === false) return;
    let live = true;
    const tick = async () => {
      try {
        await refresh();
        if (selected) {
          const events = await api("events/" + selected);
          if (live && events) log(events);
        }
      } catch (e) {
        err(String(e));
      }
    };
    tick();
    const id = setInterval(tick, 2200);
    return () => {
      live = false;
      clearInterval(id);
    };
  }, [signed, selected]);
  function open(id: number) {
    select(id);
    log([]);
    view(0);
    err("");
    window.scrollTo(0, 0);
  }
  function nav(i: number) {
    go(i);
    open(0);
    search("");
  }
  async function post(
    path: string,
    data = {},
    done: (v: any) => void = () => {},
  ) {
    if (busy) return;
    lock(true);
    err("");
    try {
      const v = await api(path, data);
      done(v);
      queries.invalidateQueries();
      if (path !== "logout") await refresh();
    } catch (e) {
      err((e as Error).message);
    } finally {
      lock(false);
    }
  }
  const warning = error && (
    <p className="warning" role="alert">
      {error}
    </p>
  );
  if (signed === null) return <main>Connecting to Navigator…{warning}</main>;
  if (!signed)
    return (
      <div className="gate">
        <article>
          <Brand />
          <div className="chart" aria-hidden="true">
            <svg viewBox="0 0 500 160">
              <path
                d="M0 130H100L185 45H340L425 130H500"
                fill="none"
                stroke="#fd7857"
                strokeWidth="3"
              />
              {[
                [100, 130],
                [185, 45],
                [340, 45],
                [425, 130],
              ].map(([x, y]) => (
                <circle
                  key={x}
                  cx={x}
                  cy={y}
                  r="8"
                  fill="#172f35"
                  stroke="white"
                  strokeWidth="3"
                />
              ))}
            </svg>
          </div>
          <h1>
            Put browser work
            <br />
            on the record.
          </h1>
          <p>
            Build a sequence, review what will change, and follow each step in
            Chromium.
          </p>
          <ol>
            <li>Choose an authorized site</li>
            <li>Approve the exact instructions</li>
            <li>Inspect captures and export results</li>
          </ol>
        </article>
        <section>
          <h2>Operator sign-in</h2>
          <p>Use the local key created by the setup script.</p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              post("login", { key, tenant, name, code }, () => {
                setKey("");
                otp("");
              });
            }}
          >
            <label>
              Workspace
              <input
                required
                value={tenant}
                onChange={(e) => workspace(e.target.value)}
              />
            </label>
            <label>
              Account
              <input
                required
                autoComplete="username"
                value={name}
                onChange={(e) => identify(e.target.value)}
              />
            </label>
            <label>
              Operator key
              <input
                type="password"
                required
                autoComplete="current-password"
                value={key}
                onChange={(e) => setKey(e.target.value)}
              />
            </label>
            <label>
              Authenticator code, if enabled
              <input
                inputMode="numeric"
                autoComplete="one-time-code"
                value={code}
                onChange={(e) => otp(e.target.value)}
              />
            </label>
            {warning}
            <button className="primary" disabled={busy}>
              Open workspace <ArrowRight />
            </button>
          </form>
        </section>
      </div>
    );
  const list = (
    tab === 2
      ? pending
      : tab === 8
        ? runs.filter((r) => r.result)
        : tab === 9
          ? runs.filter((r) =>
              ["Review", "Failed", "Interrupted", "Expired"].includes(r.status),
            )
          : runs
  ).filter((r) => r.instruction.toLowerCase().includes(filter.toLowerCase()));
  return (
    <div className="layout">
      <aside>
        <Brand />
        <nav>
          {headings.map((t, i) => {
            if (i === 10 && w?.user.role !== "admin") return null;
            const Icon = icons[i];
            return (
              <button
                key={t}
                aria-current={i === tab ? "page" : undefined}
                onClick={() => nav(i)}
              >
                <Icon />
                {t}
                {i === 2 && pending.length > 0 && <b>{pending.length}</b>}
              </button>
            );
          })}
        </nav>
        <footer>
          <small>Local workspace</small>
          <button
            onClick={() =>
              post("logout", {}, () => {
                queries.clear();
                clearDraft();
                setRuns([]);
                sign(false);
                nav(0);
              })
            }
          >
            <LogOut />
            Sign out
          </button>
        </footer>
      </aside>
      <main>
        <header>
          <span>
            <Monitor /> {w?.user.tenant} <ChevronRight /> {headings[tab]}
          </span>
          <small>
            {w?.user.name} · {w?.user.role}
          </small>
        </header>
        {warning}
        {issue && <p role="alert">{issue.message}</p>}
        {run ? (
          <>
            <button className="back" onClick={() => open(0)}>
              ← {headings[tab]}
            </button>
            <h1>{run.instruction}</h1>
            <div className="line">
              <span className={run.status}>{run.status}</span>
              <small>
                #{run.id} · {run.plan.intent} ·{" "}
                {run.plan.site ||
                  Math.round(run.plan.confidence * 100) + "% classifier score"}
              </small>
              {!run.plan.steps && (
                <button
                  onClick={() => {
                    set(run.instruction);
                    change(run.changed);
                    nav(0);
                  }}
                >
                  <RotateCcw />
                  Use again
                </button>
              )}
              {!viewer && ["Queued", "Running"].includes(run.status) && (
                <button
                  disabled={busy}
                  onClick={() => post("runs/" + run.id + "/cancel")}
                >
                  Cancel run
                </button>
              )}
            </div>
            {run.due && (
              <p>Scheduled for {new Date(run.due).toLocaleString()}</p>
            )}
            {run.plan.steps && (
              <details open={run.status === "Review"}>
                <summary>
                  {run.plan.origin} · {run.plan.steps.length} steps
                </summary>
                <pre>{JSON.stringify(run.plan.steps, null, 2)}</pre>
              </details>
            )}
            {run.result?.output && (
              <pre>{JSON.stringify(run.result.output, null, 2)}</pre>
            )}
            {!viewer && run.status === "Review" && (
              <section className="review">
                <h2>
                  {run.plan.site
                    ? "Review " + run.plan.site
                    : run.plan.sku
                      ? "Request " +
                        run.plan.quantity +
                        " units of " +
                        run.plan.sku
                      : "Export stock below " + run.plan.threshold}
                </h2>
                <p>
                  Applies once to this run. This decision expires 30 minutes
                  after creation.
                </p>
                <div className="line">
                  <button
                    disabled={busy}
                    className="primary"
                    onClick={() => post("runs/" + run.id + "/approve")}
                  >
                    Approve
                  </button>
                  <button
                    disabled={busy}
                    onClick={() => post("runs/" + run.id + "/reject")}
                  >
                    Reject
                  </button>
                </div>
              </section>
            )}
            {run.result && (
              <div className="line">
                <h2>{run.result.message}</h2>
                <a
                  download={"run-" + run.id + ".json"}
                  href={
                    "data:application/json;charset=utf-8," +
                    encodeURIComponent(JSON.stringify(run.result, null, 2))
                  }
                >
                  <Download />
                  JSON
                </a>
                {run.result.rows && (
                  <a href={"/api/csv/" + run.id}>
                    <Download /> Download CSV
                  </a>
                )}
              </div>
            )}
            <div className="evidence">
              <div>
                <div className="line">
                  <h3>Browser capture</h3>
                  {frames.length > 0 && (
                    <a
                      download={"capture-" + run.id + ".jpg"}
                      href={"/api/frames/" + (frame || frames.at(-1)?.id)}
                    >
                      <Download />
                      JPEG
                    </a>
                  )}
                </div>
                {frames.length ? (
                  <img
                    alt={(run.plan.site || "Depot") + " at the selected step"}
                    src={"/api/frames/" + (frame || frames.at(-1)?.id)}
                  />
                ) : (
                  <p>Captures appear as the browser runs.</p>
                )}
              </div>
              <div>
                <h3>Execution log</h3>
                {steps.map((s) => (
                  <button
                    key={s.id}
                    disabled={!s.capture}
                    className={
                      (frame || frames.at(-1)?.id) === s.id ? "active" : ""
                    }
                    onClick={() => view(s.id)}
                  >
                    <small>{clock(s.at)}</small>
                    {s.label}
                  </button>
                ))}
                {frame > 0 && (
                  <button onClick={() => view(0)}>Follow latest</button>
                )}
              </div>
            </div>
          </>
        ) : (
          <>
            <h1>{headings[tab]}</h1>
            {w && (
              <Studio key={tab} {...{ tab, w, post, open, nav, busy, api }} />
            )}
            {!viewer && tab === 0 && (
              <>
                <div className="line desk-intro">
                  <p>
                    Run a Depot preset here or build a sequence for another
                    site.
                  </p>
                  <button onClick={() => nav(4)}>
                    Build workflow <ArrowRight />
                  </button>
                </div>
                <form
                  className="composer"
                  onSubmit={(e) => {
                    e.preventDefault();
                    post(
                      "runs",
                      {
                        instruction: task,
                        changed,
                        token: submissionId(),
                      },
                      open,
                    );
                  }}
                >
                  <label htmlFor="cmd">
                    <Command /> Depot instruction
                  </label>
                  <textarea
                    id="cmd"
                    required
                    maxLength={180}
                    rows={2}
                    value={task}
                    onChange={(e) => set(e.target.value)}
                  />
                  <div className="line">
                    <label>
                      <input
                        type="checkbox"
                        checked={changed}
                        onChange={(e) => change(e.target.checked)}
                      />{" "}
                      Test changed labels
                    </label>
                    <button className="primary" disabled={busy || !task.trim()}>
                      <Play />
                      Run task
                    </button>
                  </div>
                </form>
                <div className="shortcuts">
                  {["Filter stock", "Read totals", "Restock form"].map(
                    (t, i) => (
                      <button key={t} onClick={() => set(templates[i])}>
                        {t}
                        <ArrowUpRight />
                      </button>
                    ),
                  )}
                </div>
              </>
            )}
            {[0, 2, 8, 9].includes(tab) && (
              <>
                <div className="line history">
                  <h2>
                    {tab === 0
                      ? "Recent runs"
                      : tab === 2
                        ? "Waiting for review"
                        : tab === 8
                          ? "Outputs and captures"
                          : "Needs attention"}
                  </h2>
                  <input
                    type="search"
                    placeholder="Filter instructions"
                    aria-label="Filter instructions"
                    value={filter}
                    onChange={(e) => search(e.target.value)}
                  />
                </div>
                {list.length ? (
                  list.map((r) => (
                    <button
                      key={r.id}
                      className="row"
                      onClick={() => open(r.id)}
                    >
                      <small>#{r.id}</small>
                      <strong>{r.instruction}</strong>
                      <span className={r.status}>{r.status}</span>
                      <small>
                        {new Date(r.created).toLocaleDateString(undefined, {
                          month: "short",
                          day: "numeric",
                        })}{" "}
                        · {clock(r.created)}
                      </small>
                      <ChevronRight />
                    </button>
                  ))
                ) : (
                  <div className="empty">
                    {filter
                      ? "No matching instructions."
                      : tab === 2
                        ? "No decisions pending."
                        : "No runs in this view."}
                  </div>
                )}
              </>
            )}
            {tab === 1 &&
              templates.map((t, i) => (
                <section key={t}>
                  <h2>{t}</h2>
                  <p>
                    {
                      [
                        "Choose a threshold from 1 to 999. Results exclude the threshold itself.",
                        "Read product count and total units from the dashboard.",
                        "Use KB-101, MS-202, ST-303 or CB-404 and 1–999 units. Requires approval.",
                      ][i]
                    }
                  </p>
                  <button
                    onClick={() => {
                      set(t);
                      nav(0);
                    }}
                  >
                    Use template <ArrowRight />
                  </button>
                </section>
              ))}
            {tab === 3 && (
              <>
                <h2>Depot permissions</h2>
                <p>
                  Rules are checked again at execution. A blocked run stops.
                </p>
                <section>
                  <label>
                    <input
                      type="checkbox"
                      disabled={w?.user.role !== "admin"}
                      checked={review}
                      onChange={() => post("policy?review=" + !review)}
                    />{" "}
                    Require approval for inventory exports
                  </label>
                </section>
                {[
                  "Read dashboard totals automatically",
                  "Always review restock submissions",
                  "Limit Depot presets to the portal",
                ].map((t) => (
                  <section key={t}>
                    <span>
                      <Check />
                      {t}
                    </span>
                  </section>
                ))}
              </>
            )}
          </>
        )}
      </main>
    </div>
  );
}
const root = createRootRoute();
const route = createRoute({
  getParentRoute: () => root,
  path: "$",
  component: App,
});
const router = createRouter({
  routeTree: root.addChildren([route]),
  history: createHashHistory(),
});
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={queries}>
    <RouterProvider router={router} />
  </QueryClientProvider>,
);
