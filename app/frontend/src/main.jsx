import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import "@fontsource/dm-sans/400.css";
import "@fontsource/dm-sans/500.css";
import "@fontsource/dm-sans/600.css";
import "@fontsource/dm-sans/700.css";
import "@fontsource/space-grotesk/400.css";
import "@fontsource/space-grotesk/500.css";
import "@fontsource/space-grotesk/600.css";
import "@fontsource/space-grotesk/700.css";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import "@fontsource/ibm-plex-mono/600.css";
import "./styles.css";

const navigation = [
  { id: "overview", label: "Overview", glyph: "◫" },
  { id: "review", label: "Review changes", glyph: "↗" },
  { id: "people", label: "People", glyph: "◎" },
  { id: "assistant", label: "Staffing assistant", glyph: "⌕" },
];

async function request(path, options = {}) {
  const response = await fetch(path, options);
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = body.detail;
    throw new Error(typeof detail === "string" ? detail : "The request could not be completed.");
  }
  return body;
}

function Mark({ children }) {
  return <span className="brand-mark" aria-hidden="true">{children}</span>;
}

function App() {
  const [page, setPage] = useState("overview");
  const [ready, setReady] = useState(null);
  const [dashboard, setDashboard] = useState(null);
  const [queue, setQueue] = useState([]);
  const [audit, setAudit] = useState([]);
  const [people, setPeople] = useState([]);
  const [person, setPerson] = useState(null);
  const [search, setSearch] = useState("");
  const [selected, setSelected] = useState([]);
  const [reviewer, setReviewer] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState(null);
  const [busy, setBusy] = useState(false);

  async function loadDesk() {
    try {
      const state = await request("/api/ready");
      setReady(state);
      if (!state.ready) {
        setDashboard(null);
        setQueue([]);
        setPeople([]);
        return;
      }
      const [summary, pending] = await Promise.all([
        request("/api/dashboard"), request("/api/review/queue"),
      ]);
      setDashboard(summary);
      setQueue(pending.changes);
      setError("");
    } catch (issue) {
      setError(issue.message);
    }
  }

  useEffect(() => { loadDesk(); }, []);

  useEffect(() => {
    if (!ready?.ready || page !== "people") return;
    let active = true;
    request(`/api/employees?q=${encodeURIComponent(search)}`)
      .then((result) => { if (active) setPeople(result.employees); })
      .catch((issue) => { if (active) setError(issue.message); });
    return () => { active = false; };
  }, [ready, page, search]);

  async function decide(approve) {
    if (!reviewer.trim()) {
      setError("Enter your name before recording a review decision.");
      return;
    }
    if (!selected.length) return;
    setBusy(true);
    try {
      const result = await request("/api/review/decision", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ change_ids: selected, approve, reviewer }),
      });
      setNotice(`${result.decided} change${result.decided === 1 ? "" : "s"} ${result.status}.`);
      setSelected([]);
      setError("");
      await loadDesk();
    } catch (issue) {
      setError(issue.message);
    } finally { setBusy(false); }
  }

  async function showAudit() {
    setBusy(true);
    try {
      const result = await request("/api/audit");
      setAudit(result.entries);
    } catch (issue) { setError(issue.message); }
    finally { setBusy(false); }
  }

  async function openPerson(code) {
    setBusy(true);
    setError("");
    try { setPerson(await request(`/api/employees/${code}`)); }
    catch (issue) { setError(issue.message); }
    finally { setBusy(false); }
  }

  async function processResume(event) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const file = formElement.elements.resume.files[0];
    if (!file) return;
    setBusy(true);
    const form = new FormData();
    form.append("file", file);
    form.append("provider", formElement.elements.provider.value);
    form.append("prompt", "v2");
    try {
      const result = await request("/api/resumes/process", { method: "POST", body: form });
      const message = result.errors.length ? result.errors.join(" ")
        : !result.match_code ? "Resume extracted, but no employee match was found; no changes were proposed."
        : result.change_ids.length ? `${result.change_ids.length} proposed changes are ready for HR review.`
        : "Resume processed; no new changes were found.";
      setNotice(message);
      await loadDesk();
      formElement.reset();
    } catch (issue) { setError(issue.message); }
    finally { setBusy(false); }
  }

  async function ask(event) {
    event.preventDefault();
    if (!question.trim()) return;
    setBusy(true);
    setAnswer(null);
    try {
      setAnswer(await request("/api/assistant/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      }));
      setError("");
    } catch (issue) { setError(issue.message); }
    finally { setBusy(false); }
  }

  const current = navigation.find((item) => item.id === page);
  const title = page === "overview" ? "A clearer view of your people." : current?.label;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <a className="brand" href="#" onClick={(event) => { event.preventDefault(); setPage("overview"); }}>
          <Mark>i</Mark><span>irm<span className="brand-period">.</span></span>
        </a>
        <p className="side-eyebrow">PEOPLE OPERATIONS</p>
        <nav aria-label="Main navigation">
          {navigation.map((item) => (
            <button key={item.id} className={`nav-item ${page === item.id ? "is-active" : ""}`}
              onClick={() => { setPage(item.id); setPerson(null); setError(""); }}>
              <span className="nav-glyph" aria-hidden="true">{item.glyph}</span>{item.label}
              {item.id === "review" && dashboard?.pending_changes > 0 &&
                <span className="nav-count">{dashboard.pending_changes}</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-note">
          <span className="note-stamp">FIELD NOTE</span>
          <p>Skills tell a story. Keep the evidence close.</p>
          <span className="note-rule" />
          <span className="note-foot">INTERNAL STAFFING · PILOT</span>
        </div>
        <div className="sidebar-bottom">
          <span className={`connection-dot ${ready?.ready ? "is-online" : ""}`} />
          <span>{ready?.ready ? "System connected" : "Data not connected"}</span>
        </div>
      </aside>

      <main className="main-panel">
        <header className="topbar">
          <div className="breadcrumb"><span>IRM</span><span className="crumb-slash">/</span>{current?.label}</div>
          <div className="topbar-right">
            <span className="privacy-label"><span aria-hidden="true">⌑</span> Pilot workspace</span>
            <span className={`status-pill ${ready?.ready ? "status-ready" : ""}`}>
              <span />{ready === null ? "Connecting" : ready.ready ? "System ready" : "Setup needed"}
            </span>
          </div>
        </header>

        <section className="page-content">
          <div className="page-heading">
            <div>
              <p className="eyebrow"><span className="eyebrow-line" /> PEOPLE, WITH PROOF</p>
              <h1>{title}</h1>
              <p className="page-subtitle">A careful record of experience, changes, and where people can make a difference.</p>
            </div>
            <div className="heading-index" aria-hidden="true"><span>HR</span><i /></div>
          </div>

          {error && <div className="alert alert-error" role="alert"><span>!</span><p>{error}</p><button aria-label="Dismiss error" onClick={() => setError("")}>×</button></div>}
          {notice && <div className="alert alert-success" role="status"><span>✓</span><p>{notice}</p><button aria-label="Dismiss message" onClick={() => setNotice("")}>×</button></div>}

          {ready && !ready.ready && <SetupCard detail={ready.detail} />}

          {page === "overview" && ready?.ready && dashboard &&
            <Overview dashboard={dashboard} setPage={setPage} queue={queue} />}
          {page === "review" && ready?.ready &&
            <Review queue={queue} selected={selected} setSelected={setSelected} reviewer={reviewer}
              setReviewer={setReviewer} decide={decide} busy={busy} onUpload={processResume}
              onAudit={showAudit} audit={audit} />}
          {page === "people" && ready?.ready &&
            <People search={search} setSearch={setSearch} people={people} person={person}
              openPerson={openPerson} setPerson={setPerson} />}
          {page === "assistant" && ready?.ready &&
            <Assistant question={question} setQuestion={setQuestion} answer={answer}
              onAsk={ask} busy={busy} />}

          {ready?.ready && <footer className="page-footer"><span>IRM · INTERNAL RESOURCE MANAGEMENT</span><span>Evidence first. People always.</span></footer>}
        </section>
      </main>
    </div>
  );
}

function SetupCard({ detail }) {
  return (
    <section className="setup-card" aria-labelledby="setup-title">
      <div className="setup-intro">
        <span className="setup-icon" aria-hidden="true">↗</span>
        <div><p className="eyebrow">YOUR WORKSPACE, READY WHEN YOU ARE</p>
          <h2 id="setup-title">No employee records loaded yet.</h2>
          <p>IRM does not invent a roster. Add your authorized pilot dataset to connect the review desk to real employee records.</p>
        </div>
      </div>
      <div className="setup-steps">
        <div><span className="step-marker">A</span><h3>Add the pilot profile</h3>
          <p>Place <code>employee_profile_dataset.csv</code> in <code>data/raw/</code>.</p></div>
        <div><span className="step-marker">B</span><h3>Build the record</h3>
          <code className="command">docker compose run --rm irm python run.py build-db</code></div>
        <div><span className="step-marker">C</span><h3>Index resumes for search</h3>
          <code className="command">docker compose run --rm irm python run.py index --embedder lsa</code></div>
      </div>
      <div className="setup-foot"><span>DATA STAYS IN YOUR PILOT WORKSPACE</span><span>{detail}</span></div>
    </section>
  );
}

function Overview({ dashboard, setPage, queue }) {
  const needsAttention = dashboard.flagged_changes;
  return (
    <>
      <div className="metrics-grid">
        <Metric label="People in the record" value={dashboard.employees} suffix="EMPLOYEES" mark="◎" />
        <Metric label="Changes to review" value={dashboard.pending_changes} suffix="PROPOSED" mark="↗" accent />
        <Metric label="Needs a closer look" value={needsAttention} suffix="FLAGGED" mark="!" />
        <Metric label="Skill records" value={dashboard.skill_records} suffix="EVIDENCE POINTS" mark="⌁" />
      </div>
      <div className="overview-grid">
        <section className="surface-card review-summary">
          <div className="section-head">
            <div><p className="eyebrow">THE REVIEW DESK</p><h2>Changes in the queue</h2></div>
            <button className="text-link" onClick={() => setPage("review")}>Open review desk <span>↗</span></button>
          </div>
          {queue.length ? <ChangeTable changes={queue.slice(0, 5)} compact /> :
            <div className="empty-state"><span className="empty-glyph">✓</span><p>All caught up.</p><span>New resume updates will appear here for HR review.</span></div>}
        </section>
        <aside className="surface-card desk-note">
          <div className="note-topline"><span>REVIEW PRINCIPLE</span><span className="note-star">✳</span></div>
          <blockquote>“A change is a proposal, not a fact, until a person confirms it.”</blockquote>
          <p>IRM keeps source details with each update, and records the reviewer on every decision.</p>
          <button className="quiet-button" onClick={() => setPage("review")}>Review proposed changes <span>→</span></button>
        </aside>
      </div>
      <section className="quick-actions">
        <button onClick={() => setPage("people")}><span className="quick-glyph">◎</span><span><b>Explore people</b><small>Find skills and experience in the pilot roster</small></span><i>↗</i></button>
        <button onClick={() => setPage("assistant")}><span className="quick-glyph">⌕</span><span><b>Ask the staffing assistant</b><small>Search the indexed resume evidence</small></span><i>↗</i></button>
      </section>
    </>
  );
}

function Metric({ label, value, suffix, mark, accent }) {
  return <article className={`metric-card ${accent ? "metric-accent" : ""}`}>
    <div className="metric-head"><span>{label}</span><span className="metric-mark" aria-hidden="true">{mark}</span></div>
    <div className="metric-value">{value.toLocaleString()}<span>{suffix}</span></div>
  </article>;
}

function Review({ queue, selected, setSelected, reviewer, setReviewer, decide, busy, onUpload, onAudit, audit }) {
  const [showAudit, setShowAudit] = useState(false);
  const toggle = (id) => setSelected((values) => values.includes(id) ? values.filter((value) => value !== id) : [...values, id]);
  return (
    <>
      <section className="surface-card upload-card">
        <div className="upload-copy"><p className="eyebrow">ANNUAL UPDATE</p><h2>Bring a resume into review.</h2>
          <p>Upload a PDF to extract changes and prepare them for a person to decide.</p></div>
        <form className="upload-form" onSubmit={onUpload}>
          <label className="file-control"><span>Choose PDF</span><input type="file" name="resume" accept="application/pdf,.pdf" required /></label>
          <label className="select-control"><span className="sr-only">Extraction method</span><select name="provider" aria-label="Extraction method"><option value="textlayer">Text layer · offline</option><option value="gemini">Gemini OCR · API key</option></select></label>
          <button className="button button-dark" type="submit" disabled={busy}>Process resume <span>↗</span></button>
        </form>
      </section>
      <section className="surface-card queue-card">
        <div className="section-head queue-heading">
          <div><p className="eyebrow">HUMAN REVIEW REQUIRED</p><h2>Proposed changes <span className="count-chip">{queue.length}</span></h2></div>
          <button className="text-link" onClick={() => { setShowAudit(!showAudit); if (!showAudit) onAudit(); }}>
            {showAudit ? "Hide audit trail" : "View audit trail"} <span>↗</span></button>
        </div>
        {showAudit ? <Audit entries={audit} /> : queue.length ? <>
          <div className="review-toolbar">
            <label className="reviewer-field">REVIEWER <input value={reviewer} onChange={(event) => setReviewer(event.target.value)} placeholder="Your name for the audit trail" /></label>
            <div className="decision-actions">
              <button className="button button-outline" disabled={!selected.length || busy} onClick={() => decide(false)}>Reject selected · {selected.length}</button>
              <button className="button button-dark" disabled={!selected.length || busy} onClick={() => decide(true)}>Approve selected · {selected.length}</button>
            </div>
          </div>
          <ChangeTable changes={queue} selected={selected} onToggle={toggle} />
          <p className="table-footnote">Flagged updates are surfaced first. Review each source before deciding.</p>
        </> : <div className="empty-state roomy"><span className="empty-glyph">✓</span><p>No proposed changes.</p><span>Upload a resume to start an update. Nothing is applied without HR approval.</span></div>}
      </section>
    </>
  );
}

function ChangeTable({ changes, selected = [], onToggle, compact = false }) {
  return <div className="table-scroll"><table className={`data-table ${compact ? "compact-table" : ""}`}>
    <thead><tr>{onToggle && <th className="check-col"><span className="sr-only">Select</span></th>}
      <th>EMPLOYEE</th><th>FIELD</th><th>BEFORE</th><th>PROPOSED</th><th>SOURCE</th><th>REVIEW</th></tr></thead>
    <tbody>{changes.map((change) => <tr key={change.change_id}>
      {onToggle && <td><input type="checkbox" aria-label={`Select ${change.field} for ${change.fullname}`} checked={selected.includes(change.change_id)} onChange={() => onToggle(change.change_id)} /></td>}
      <td><b>{change.fullname}</b><small className="cell-sub">ID {change.code}</small></td>
      <td><span className="field-name">{change.field}</span></td>
      <td className="value-cell">{display(change.old_value)}</td><td className="value-cell value-new">{display(change.new_value)}</td>
      <td className="source-cell">{change.source_file || "—"}</td>
      <td>{change.needs_review ? <span className="review-tag">Check source</span> : <span className="verified-tag">Ready</span>}</td>
    </tr>)}</tbody>
  </table></div>;
}

function Audit({ entries }) {
  if (!entries.length) return <div className="empty-state"><p>No audit entries yet.</p><span>Recorded approvals and rejections will appear here.</span></div>;
  return <div className="table-scroll"><table className="data-table"><thead><tr><th>EMPLOYEE</th><th>FIELD</th><th>DECISION</th><th>REVIEWER</th><th>RECORDED</th></tr></thead>
    <tbody>{entries.map((item) => <tr key={item.change_id}><td><b>{item.code}</b></td><td>{item.field}</td><td><span className={`decision-tag ${item.status}`}>{item.status}</span></td><td>{item.reviewer || "—"}</td><td>{item.decided_at || item.created_at}</td></tr>)}</tbody>
  </table></div>;
}

function People({ search, setSearch, people, person, openPerson, setPerson }) {
  return <section className="surface-card people-card">
    {person ? <div className="person-detail">
      <button className="back-link" onClick={() => setPerson(null)}>← Back to people</button>
      <div className="person-title"><span className="person-monogram">{person.fullname?.slice(0, 1)}</span><div><p className="eyebrow">EMPLOYEE RECORD · {person.code}</p><h2>{person.fullname}</h2><p>{[person.title, person.domain].filter(Boolean).join(" · ")}</p></div></div>
      <div className="detail-grid"><DetailList title="Skills in the record" rows={person.skills.map((skill) => [`${skill.years} years`, skill.skill])} />
        <DetailList title="Recent projects" rows={person.projects.map((project) => [project.project, project.role || project.technologies])} />
        <DetailList title="Education" rows={[[person.education, [person.major, person.school, person.graduation].filter(Boolean).join(" · ")]]} />
        <DetailList title="Languages" rows={person.languages.map((language) => [language.language, language.level])} /></div>
    </div> : <>
      <div className="section-head people-head"><div><p className="eyebrow">PILOT ROSTER</p><h2>People and experience</h2></div>
        <label className="search-field"><span aria-hidden="true">⌕</span><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search name, domain, or skill" aria-label="Search people by name, domain, or skill" /></label></div>
      <div className="table-scroll"><table className="data-table people-table"><thead><tr><th>EMPLOYEE</th><th>DOMAIN</th><th>ROLE</th><th></th></tr></thead>
        <tbody>{people.map((employee) => <tr key={employee.code} onClick={() => openPerson(employee.code)} tabIndex={0} onKeyDown={(event) => { if (event.key === "Enter") openPerson(employee.code); }}>
          <td><b>{employee.fullname}</b><small className="cell-sub">ID {employee.code}</small></td><td>{employee.domain || "—"}</td><td>{employee.title || "—"}</td><td className="row-arrow">↗</td>
        </tr>)}</tbody></table>
      {people.length === 0 && <div className="empty-state"><p>No matching people.</p><span>Try a different name, domain, or skill.</span></div>}</div>
    </>}
  </section>;
}

function DetailList({ title, rows }) {
  return <section className="detail-block"><h3>{title}</h3>{rows.length ? rows.map(([primary, secondary], index) =>
    <div className="detail-row" key={`${primary}-${index}`}><b>{primary || "—"}</b><span>{secondary || ""}</span></div>
  ) : <p className="detail-empty">No recorded details.</p>}</section>;
}

function Assistant({ question, setQuestion, answer, onAsk, busy }) {
  return <div className="assistant-layout">
    <section className="surface-card assistant-card">
      <p className="eyebrow">SKILLS · PROJECTS · EXPERIENCE</p><h2>Find the right experience,<br />with evidence attached.</h2>
      <p>Ask about the skills and work represented in your indexed pilot resumes. Sensitive personal fields are excluded.</p>
      <form className="question-form" onSubmit={onAsk}><label htmlFor="staffing-question">YOUR QUESTION</label>
        <textarea id="staffing-question" value={question} onChange={(event) => setQuestion(event.target.value)}
          placeholder="For example: Which employees have experience with Python?" rows={3} />
        <button className="button button-dark" disabled={busy || question.trim().length < 3}>Search resume evidence <span>↗</span></button>
      </form>
    </section>
    <section className="answer-panel" aria-live="polite">
      <div className="answer-label"><span>THE EVIDENCE DESK</span><span className="answer-asterisk">✳</span></div>
      {answer ? <><div className="answer-copy"><p>{answer.text}</p>{answer.offline && <span className="offline-note">Retrieved evidence only · no answer model configured</span>}</div>
        {answer.sources?.length > 0 && <div className="source-list"><h3>RESUME SOURCES</h3>{answer.sources.map((source) => typeof source === "string" ?
          <div className="source-item" key={source}><span>[{source}]</span></div> :
          <details className="source-item" key={source.id}><summary>[{source.id}]</summary><p>{source.text}</p></details>)}</div>}
      </> : <div className="answer-empty"><span>⌕</span><p>Your answer starts with the record.</p><small>Results will include the source excerpts behind them.</small></div>}
    </section>
  </div>;
}

function display(value) {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "object") return Object.entries(value).map(([key, item]) => `${key}: ${item ?? "—"}`).join(" · ");
  return String(value);
}

createRoot(document.getElementById("root")).render(<App />);
