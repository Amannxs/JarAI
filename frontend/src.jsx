import React, { useState as state, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  LayoutDashboard,
  Newspaper,
  Layers,
  Radio,
  History,
  LogOut,
  CheckCircle2,
  FileText,
  Image,
  AlertCircle,
  ArrowUpRight,
  Plus,
  Download,
  Search,
  Activity,
  RefreshCw,
  X,
  ChevronRight,
} from "lucide-react";
import "./style.css";
const base = "/api/v1/admin",
  langs = { en: "English", hi: "Hindi", mr: "Marathi", hinglish: "Hinglish" };
const tabs = ["Overview", "Review desk", "Coverage", "Editions", "Run history"];
const icons = [LayoutDashboard, Layers, Radio, Newspaper, History];
const actions = "https://github.com/Amannxs/JarAI/actions";
function ist(value, date = false) {
  return new Date(value).toLocaleString("en-IN", {
    timeZone: "Asia/Kolkata", hour: "numeric", minute: "2-digit", hour12: true,
    ...(date ? { day: "numeric", month: "short", year: "numeric" } : {}),
  });
}

function Schedule({ api }) {
  const [info, setInfo] = state(null);
  useEffect(() => {
    let live = true;
    async function refresh() {
      const result = await api("/schedule").catch(() => ({ enabled: null }));
      if (live) setInfo(result);
    }
    refresh();
    const timer = setInterval(refresh, 60000);
    return () => { live = false; clearInterval(timer); };
  }, []);
  return (
    <section className="schedule">
      <h3>
        Daily newspaper
        <em className={info?.enabled ? "" : "warn"}>
          {!info ? "Checking…" : info.enabled == null ? "Unknown" : info.enabled ? "Schedule ON" : "Schedule OFF"}
        </em>
        <a href={actions + "/workflows/daily-newspaper.yml"} target="_blank" rel="noreferrer">
          GitHub Actions <ArrowUpRight size={14} />
        </a>
      </h3>
      {info && (info.enabled == null ? (
        <small>Couldn’t verify the schedule. Retrying automatically.</small>
      ) : (
        <>
          <div className="timings">
            <div><small>Daily time</small>{info.daily ? ist(info.daily) + " IST" : "Not configured"}{info.backup && <small>Backup · {ist(info.backup)}</small>}</div>
            <div><small>Next scheduled check</small>{info.upcoming ? ist(info.upcoming, true) : "None"}</div>
            <div><small>Today · scheduled checks</small>{info.today}</div>
            <div><small>Last scheduled check</small>
              {info.last ? <a href={actions + "/runs/" + info.last.id} target="_blank" rel="noreferrer">
                {info.last.result} · {ist(info.last.created, true)} ↗
              </a> : "No automatic runs yet"}
            </div>
          </div>
          <small>Latest public issue · <a href="https://amannxs.github.io/JarAI/" target="_blank" rel="noreferrer">{info.latest || "Check archive"}</a></small><br />
          <small>All times IST · Checked {ist(info.checked, true)} · GitHub may start late. Manual runs are excluded from scheduled checks.</small>
        </>
      ))}
    </section>
  );
}

const issueLabel = (r) =>
  /^\d{4}-\d{2}-\d{2}$/.test(r.id)
    ? "Edition · " + r.id
    : date(r) + " IST · " + r.id.slice(-8);
const date = (r) =>
  new Date(r.updated * 1000).toLocaleString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "Asia/Kolkata",
  });
const held = (s) =>
  s.missing.length || Object.values(s.drafts).some((d) => !d.passed);
function Bars({ title, data }) {
  const list = Object.entries(data).sort((a, b) => b[1] - a[1]);
  return (
    <section>
      <h3>{title}</h3>
      {list.length
        ? list.map(([name, n]) => (
            <div className="bar" key={name}>
              <label>
                {name.replaceAll("_", " ")}
                <strong>{n}</strong>
              </label>
              <div>
                <i style={{ width: (n / list[0][1]) * 100 + "%" }} />
              </div>
            </div>
          ))
        : "No activity recorded"}
    </section>
  );
}
function App() {
  const [user, U] = state(null),
    [err, E] = state(""),
    [sync, setSync] = state(null),
    [jobs, J] = state([]),
    [runs, R] = state([]),
    [id, I] = state(""),
    [data, D] = state(null),
    [tab, T] = state(0),
    [mode, M] = state(""),
    [busy, B] = state(false),
    [story, S] = state(null),
    [filter, F] = state("All"),
    [q, Q] = state(""),
    [lang, L] = state("en");
  const active = jobs.find((j) => ["queued", "running"].includes(j.status));
  const file = base + "/reports/" + id + "/files/";
  async function api(path, body) {
    const r = await fetch(base + path, {
      method: body ? "POST" : "GET",
      headers: { "Content-Type": "application/json", "X-JarAI-Admin": "1" },
      body: JSON.stringify(body),
    });
    if (r.status === 401) {
      U(false);
      D(null);
      S(null);
      R([]);
      J([]);
      I("");
      M("");
      T(0);
      throw Error(path === "/login" ? "Incorrect username or password" : "");
    }
    if (!r.ok) {
      const msg = (await r.json()).detail;
      throw Error(typeof msg === "string" ? msg : "Request failed");
    }
    return r.json();
  }
  function fail(e) {
    E(e.message);
  }
  function open(key) {
    I(key);
    S(null);
    Q("");
    F("All");
    T(0);
  }
  useEffect(() => {
    if (user === false) return;
    let stop = false,
      timer,
      last;
    async function poll() {
      let running;
      try {
        const list = await api("/runs");
        running = list.find((j) => ["queued", "running"].includes(j.status));
        if (running) Object.assign(running, await api("/runs/" + running.id));
        if (stop) return;
        J(list);
        U(true);
        const syncState = await api("/sync");
        if (stop) return;
        setSync(syncState);
        const version = [list[0]?.id, list[0]?.status, syncState.checked].join(":");
        if (version !== last) {
          const reports = await api("/reports");
          if (stop) return;
          R(reports);
          I((old) =>
            list[0]?.output && last
              ? list[0].output
              : old || reports[0]?.id || "",
          );
          last = version;
        }
      } catch (e) {
        if (!stop) fail(e);
      }
      if (!stop) timer = setTimeout(poll, running ? 2000 : 6000);
    }
    poll();
    return () => {
      stop = true;
      clearTimeout(timer);
    };
  }, [user, busy]);
  useEffect(() => {
    let valid = true;
    D(null);
    S(null);
    if (id && user)
      api("/reports/" + id)
        .then((d) => {
          if (valid) D(d);
        })
        .catch(fail);
    return () => {
      valid = false;
    };
  }, [id, user, runs]);
  async function start(e) {
    e.preventDefault();
    B(true);
    E("");
    const paid = mode !== "collect",
      retry = mode === "retry",
      storage = retry ? mode + id : mode;
    try {
      const key = sessionStorage.getItem(storage) || crypto.randomUUID();
      sessionStorage.setItem(storage, key);
      const job = await api(
        "/runs" + (retry ? "/" + id + "/retry-translations" : ""),
        {
          mode: paid ? "generate" : "collect",
          confirm_spend: paid,
          max_calls: Number(e.target.elements.limit?.value || 900),
          request_key: key,
        },
      );
      sessionStorage.removeItem(storage);
      M("");
      J([job, ...jobs.filter((j) => j.id !== job.id)]);
    } catch (e) {
      M("");
      fail(e);
    } finally {
      B(false);
    }
  }
  const logo = (
    <div className="logo">
      <Newspaper size={26} />
      JarAI
    </div>
  );
  if (!user)
    return (
      <div className="login">
        <section>
          {logo}
          <h1>Admin sign in</h1>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              try {
                await api("/login", Object.fromEntries(new FormData(e.target)));
                E("");
                U(true);
              } catch (e) {
                fail(e);
              }
            }}
          >
            <label>
              Username
              <input name="username" maxLength={64} autoComplete="username" required />
            </label>
            <label>
              Password
              <input
                type="password"
                name="password"
                maxLength={256}
                autoComplete="current-password"
                required
              />
            </label>
            <button>
              Sign in <ChevronRight />
            </button>
            <p role="alert">{err}</p>
          </form>
          <a href="https://amannxs.github.io/JarAI/">← Back to newspaper</a>
        </section>
      </div>
    );
  const stories = data?.stories || [],
    waiting = stories.filter(held),
    run = runs.find((r) => r.id === id),
    progress = active?.progress;
  const counts = (k) =>
    stories.reduce((a, s) => {
      a[s[k]] = (a[s[k]] || 0) + 1;
      return a;
    }, Object.create(null));
  const visible = stories.filter(
    (s) =>
      (filter === "All" ||
        (filter === "Needs review" ? held(s) : s.missing.length)) &&
      (s.title + s.publisher + (s.drafts.en?.headline || ""))
        .toLowerCase()
        .includes(q.toLowerCase()),
  );
  const list = (items) =>
    items.map((s) => (
      <button
        className="row"
        key={s.id}
        onClick={() => {
          S(s);
          L(
            s.missing[0] ||
              Object.keys(s.drafts).find((l) => !s.drafts[l].passed) ||
              "en",
          );
        }}
      >
        <div>
          <small>
            {s.publisher} · {s.category}
          </small>
          <strong>{s.drafts.en?.headline || s.title}</strong>
        </div>
        <em className={held(s) ? "warn" : ""}>
          {held(s) ? "Review" : s.drafts.en ? "Passed" : "Collected"}
        </em>
        <ChevronRight />
      </button>
    ));
  const retry = data?.missing > 0 && data.status === "incomplete" && (
    <button disabled={!!active} onClick={() => M("retry")}>
      <RefreshCw />
      Retry {data.missing} translations
    </button>
  );
  const draft = story?.drafts[lang];
  return (
    <>
      <aside>
        {logo}
        <small>Workspace</small>
        <nav>
          {tabs.map((t, i) => {
            const Icon = icons[i];
            return (
              <button
                key={t}
                className={tab === i ? "on" : ""}
                onClick={() => T(i)}
              >
                <Icon />
                {t}
              </button>
            );
          })}
          <button onClick={() => location.assign("/reader/")}>
            <Newspaper /> Open reader
          </button>
        </nav>
        <button
          className="logout"
          onClick={async () => {
            try {
              await api("/logout", {});
              location.replace("/api/v1/admin");
            } catch (e) {
              fail(e);
            }
          }}
        >
          <LogOut />
          Sign out
        </button>
      </aside>
      <main>
        <header>
          <div>
            <small>Newsroom / Admin</small>
            <h1>{tabs[tab]}</h1>
          </div>
          <div className="tools">
            <button
              className="light"
              disabled={!!active}
              onClick={() => M("collect")}
            >
              <Download />
              Collect news
            </button>
            <button disabled={!!active} onClick={() => M("generate")}>
              <Plus />
              New edition
            </button>
          </div>
        </header>
        {err && <p role="alert">{err}</p>}
        {active && (
          <section>
            <h3>
              <Activity />
              {active.mode} · {active.status}
            </h3>
            {progress ? (
              <>
                <p>
                  {progress.stage} {progress.language} · {progress.status} ·{" "}
                  {progress.sent || 0} requests
                </p>
                {Object.entries(progress.approved || {}).map(([l, n]) => (
                  <em key={l}>
                    {langs[l]} {n}
                  </em>
                ))}
              </>
            ) : (
              "Waiting for worker updates"
            )}
          </section>
        )}
        {tab === 0 && <Schedule api={api} />}
        {tab === 0 && sync && (
          <section aria-label="Report sync">
            <strong>Report sync · {sync.status}</strong>
            {sync.checked && <div>Last check {ist(sync.checked, true)} IST · Every 5 minutes</div>}
            {sync.errors?.length > 0 && <div>Pending · {sync.errors.join(", ")}</div>}
          </section>
        )}
        {tab !== 4 && runs.length > 0 && (
          <div className="selector">
            <select
              aria-label="Saved run"
              value={id}
              onChange={(e) => I(e.target.value)}
            >
              {runs.map((r) => (
                <option key={r.id} value={r.id}>
                  {issueLabel(r)}
                </option>
              ))}
            </select>
            <em className={run?.status === "incomplete" ? "warn" : ""}>
              {run?.status.replaceAll("_", " ")}
            </em>
            <small>Private draft</small>
          </div>
        )}
        {tab !== 4 && !data && (
          <section>
            {id
              ? "Loading saved report…"
              : "No saved reports yet. Collect news to start."}
          </section>
        )}
        {data && tab === 0 && (
          <>
            <div className="metrics">
              {[
                [FileText, "Selected stories", stories.length],
                [
                  CheckCircle2,
                  "English passed",
                  stories.filter((s) => s.drafts.en?.passed).length,
                ],
                [AlertCircle, "Needs review", waiting.length],
                [Image, "With photos", stories.filter((s) => s.photo).length],
              ].map(([Icon, name, n]) => (
                <section key={name}>
                  <label>
                    {name}
                    <Icon />
                  </label>
                  <b>{n}</b>
                </section>
              ))}
            </div>
            <div className="grid">
              <section>
                <h3>
                  Story review{" "}
                  <button className="link" onClick={() => T(1)}>
                    View all <ArrowUpRight />
                  </button>
                </h3>
                {list(
                  [...waiting, ...stories.filter((s) => !held(s))].slice(0, 5),
                )}
              </section>
              <div>
                <section>
                  <h3>
                    Edition status{" "}
                    <button className="link" onClick={() => T(3)}>
                      Open <ArrowUpRight />
                    </button>
                  </h3>
                  {Object.entries(langs).map(([l, name]) => (
                    <label key={l} className="edition">
                      {name}
                      <strong>
                        {data.pages[l]
                          ? data.included[l] +
                            " stories · " +
                            data.pages[l] +
                            " pages"
                          : "No PDF"}
                      </strong>
                    </label>
                  ))}
                </section>
                <section className="usage">
                  <h3>
                    Claude usage <Activity />
                  </h3>
                  <small>{data.model}</small>
                  <div className="tools">
                    <div>
                      <b>{data.requests.sent || 0}</b>Requests
                    </div>
                    <div>
                      <b>{data.requests.reused || 0}</b>Cache hits
                    </div>
                  </div>
                  <p>Request limit · {data.requests.limit ?? "Unlimited"}</p>
                </section>
              </div>
            </div>
          </>
        )}
        {data && tab === 1 && (
          <section>
            <div className="tools">
              <Search />
              <input
                placeholder="Search stories or sources"
                value={q}
                onChange={(e) => Q(e.target.value)}
              />
              <select value={filter} onChange={(e) => F(e.target.value)}>
                {["All", "Needs review", "Missing translations"].map((t) => (
                  <option key={t}>{t}</option>
                ))}
              </select>
              {retry}
            </div>
            {visible.length ? list(visible) : <p>No matching stories</p>}
          </section>
        )}
        {data && tab === 2 && (
          <>
            <p>
              {data.collected ?? "Unknown"} collected · {stories.length}{" "}
              selected including replacements
            </p>
            <div className="grid">
              <Bars title="Stories by publisher" data={counts("publisher")} />
              <Bars title="Categories" data={counts("category")} />
            </div>
            <Bars
              title="Agent activity including earlier attempts"
              data={data.agents}
            />
          </>
        )}
        {data && tab === 3 && (
          <>
            <section>
              <h3>Edition downloads</h3>
              {data.pdf.length
                ? data.pdf.map((l) => (
                    <a key={l} className="edition" href={file + l + ".pdf"}>
                      {langs[l]} · {data.pages[l]} pages <Download />
                    </a>
                  ))
                : "No PDFs generated"}
            </section>
            <section>
              <h3>
                Orchestrator note{" "}
                {data.note && (
                  <a href={file + "orchestrator-note.txt"}>
                    <Download />
                  </a>
                )}
              </h3>
              <pre>{data.note || "No note available"}</pre>
            </section>
          </>
        )}
        {data && tab !== 4 && data.feed_warnings?.length > 0 && (
          <section>
            <h2>Unavailable feeds</h2>
            <p>Coverage may be limited. Other feeds were processed.</p>
            {data.feed_warnings.map((warning, i) => <p key={i}>{warning}</p>)}
          </section>
        )}
        {data && tab !== 4 && data.errors.length > 0 && (
          <section>
            <h3>Run issues</h3>
            {data.errors.map((s, i) => (
              <p key={i}>{s}</p>
            ))}
          </section>
        )}
        {tab === 4 && (
          <>
            <section>
              <h3>Worker jobs</h3>
              {jobs.length
                ? jobs.map((j) => (
                    <p key={j.id}>
                      {j.mode} · {j.status} ·{" "}
                      {new Date(j.created * 1000).toLocaleString()}{" "}
                      <small>
                        {j.id} {j.parent && "from " + j.parent}
                      </small>
                    </p>
                  ))
                : "No jobs queued from this console"}
            </section>
            <section>
              <h3>Saved reports</h3>
              {runs.map((r) => (
                <button key={r.id} className="row" onClick={() => open(r.id)}>
                  <div>
                    {issueLabel(r)} · {r.stories} stories · {r.calls} calls
                    <small>{r.id}</small>
                  </div>
                  <em>{r.status}</em>
                  <ChevronRight />
                </button>
              ))}
            </section>
          </>
        )}
      </main>
      {story && (
        <div className="shade">
          <section className="drawer">
            <h3>
              Review story
              <button
                className="light"
                aria-label="Close"
                onClick={() => S(null)}
              >
                <X />
              </button>
            </h3>
            <small>
              {story.publisher} · {story.date}
            </small>
            <h2>{story.title}</h2>
            {/^https?:\/\//.test(story.source) && (
              <a target="_blank" rel="noreferrer" href={story.source}>
                Original report ↗
              </a>
            )}
            <div className="tools">
              {Object.entries(langs).map(([l, n]) => (
                <button
                  key={l}
                  className={lang === l ? "" : "light"}
                  onClick={() => L(l)}
                >
                  {n}
                </button>
              ))}
            </div>
            <em className={!draft?.passed ? "warn" : ""}>
              {draft?.passed ? "Passed" : draft ? "Needs review" : "No draft"}
            </em>
            {draft?.issues.map((s, i) => (
              <p className="issue" key={i}>
                {s}
              </p>
            ))}
            {[...new Set([lang, "en"])].map(
              (l) =>
                story.drafts[l] && (
                  <div key={l}>
                    <h4>
                      {langs[l]} · {story.drafts[l].headline}
                    </h4>
                    {story.drafts[l].sentences.map((c, i) => (
                      <p key={i}>
                        {c.text} <small>{c.evidence.join(", ")}</small>
                      </p>
                    ))}
                  </div>
                ),
            )}
            <h3>Retrieved evidence</h3>
            {story.evidence.map((p) => (
              <blockquote key={p.id}>
                <small>{p.id}</small>
                {p.passage}
              </blockquote>
            ))}
          </section>
        </div>
      )}
      {mode && (
        <div className="shade">
          <section className="modal">
            <h2>
              {mode === "collect"
                ? "Collect today’s news"
                : mode === "retry"
                  ? "Retry missing translations"
                  : "Generate four editions"}
            </h2>
            <form onSubmit={start}>
              {mode === "collect" ? (
                <p>Collection and ranking use no Claude credits.</p>
              ) : (
                <>
                  <p>
                    This job spends Anthropic credits. The request limit
                    includes retries and is not a dollar budget.
                  </p>
                  <label>
                    Maximum requests
                    <input
                      name="limit"
                      type="number"
                      min="1"
                      max="900"
                      defaultValue={mode === "retry" ? 240 : 900}
                      required
                    />
                  </label>
                </>
              )}
              <div className="tools">
                <button type="button" className="light" onClick={() => M("")}>
                  Cancel
                </button>
                <button disabled={busy}>
                  {mode === "collect" ? "Start collection" : "Confirm paid run"}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
