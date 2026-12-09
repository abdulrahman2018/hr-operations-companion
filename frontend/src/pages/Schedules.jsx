import { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import EmptyState from "../components/EmptyState";
import Modal from "../components/Modal";
import PageHeader from "../components/PageHeader";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { api, downloadCsv } from "../services/api";

const WEEKDAYS = [
  ["saturday", "Saturday"],
  ["sunday", "Sunday"],
  ["monday", "Monday"],
  ["tuesday", "Tuesday"],
  ["wednesday", "Wednesday"],
  ["thursday", "Thursday"],
  ["friday", "Friday"],
];

const EMPTY_SWAP = {
  requester_employee_id: "",
  target_employee_id: "",
  request_type: "swap_both",
  scope: "single_day",
  requester_weekday: "friday",
  target_weekday: "friday",
  selected_weekdays: ["friday"],
  message: "",
  apply_immediately: true,
};

function shiftTone(label) {
  const text = String(label || "").toLowerCase();
  if (!text || text === "—" || text === "-") return "empty";
  if (text.includes("vacation")) return "vacation";
  if (text === "day off" || text === "off") return "off";
  if (text.includes("08:00 pm") || text.includes("10:00 pm") || text.includes("03:00 pm")) return "late";
  if (text.includes("07:00 am") || text.includes("06:00 pm")) return "day";
  if (text.includes("02:00 pm") || text.includes("04:00 pm")) return "mid";
  if (text.includes("–") || text.includes("-")) return "mid";
  return "mid";
}

export default function Schedules() {
  const { user } = useAuth();
  const canEdit = user.role === "super_admin" || user.role === "hr_admin" || user.role === "team_leader";
  const canManageRoster = user.role === "super_admin" || user.role === "team_leader";
  const isAgent = user.role === "employee";
  return <AgentSchedules canEdit={canEdit} canManageRoster={canManageRoster} isAgent={isAgent} user={user} />;
}

function AgentSchedules({ canEdit, canManageRoster, isAgent, user }) {
  const { notify } = useToast();
  const [roster, setRoster] = useState(null);
  const [swaps, setSwaps] = useState(null);
  const [query, setQuery] = useState("");
  const [shift, setShift] = useState("");
  const [draft, setDraft] = useState(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [importing, setImporting] = useState(false);
  const [swapOpen, setSwapOpen] = useState(false);
  const [swapForm, setSwapForm] = useState(EMPTY_SWAP);
  const [swapBusy, setSwapBusy] = useState(false);
  const [addOpen, setAddOpen] = useState(false);
  const [addSearch, setAddSearch] = useState("");
  const [candidates, setCandidates] = useState([]);
  const [candidateBusy, setCandidateBusy] = useState(false);
  const [selectedCandidate, setSelectedCandidate] = useState(null);
  const [addHrid, setAddHrid] = useState("");
  const [addTemplate, setAddTemplate] = useState("shift_pm");
  const [addRestWeekday, setAddRestWeekday] = useState("5");
  const [addBusy, setAddBusy] = useState(false);
  const [removeTarget, setRemoveTarget] = useState(null);
  const [removeBusy, setRemoveBusy] = useState(false);
  const [marketplace, setMarketplace] = useState(null);
  const [marketQueue, setMarketQueue] = useState(null);
  const [marketOpen, setMarketOpen] = useState(false);
  const [marketBusy, setMarketBusy] = useState(false);
  const [marketForm, setMarketForm] = useState({
    requester_weekday: "friday",
    request_type: "swap_both",
    desired_weekday: "",
    desired_is_rest_day: "",
    message: "",
  });
  const [nowTick, setNowTick] = useState(Date.now());

  function load() {
    const tasks = [
      api.get("/schedules/supabase").then((result) => setRoster(result.data)),
      api.get("/schedules/swaps").then((result) => setSwaps(result.data)).catch(() => setSwaps({ items: [] })),
      api.get("/schedules/marketplace?scope=active").then((result) => setMarketplace(result.data)).catch(() => setMarketplace({ items: [] })),
    ];
    if (canEdit) {
      tasks.push(
        api.get("/schedules/marketplace?scope=queue").then((result) => setMarketQueue(result.data)).catch(() => setMarketQueue({ items: [] })),
      );
    } else {
      setMarketQueue({ items: [] });
    }
    return Promise.all(tasks).catch((err) => notify(err.message, "error"));
  }

  useEffect(() => {
    load();
  }, []);

  useEffect(() => {
    const timer = setInterval(() => setNowTick(Date.now()), 30000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    if (!addOpen || !canManageRoster) return undefined;
    const handle = setTimeout(() => {
      setCandidateBusy(true);
      api
        .get(`/schedules/supabase/candidates?search=${encodeURIComponent(addSearch.trim())}`)
        .then((result) => setCandidates(result.data?.items || []))
        .catch((err) => notify(err.message, "error"))
        .finally(() => setCandidateBusy(false));
    }, 250);
    return () => clearTimeout(handle);
  }, [addOpen, addSearch, canManageRoster]);

  function openAddAgent() {
    setAddSearch("");
    setCandidates([]);
    setSelectedCandidate(null);
    setAddHrid("");
    setAddTemplate("shift_pm");
    setAddRestWeekday("5");
    setAddOpen(true);
  }

  async function submitAddAgent(event) {
    event.preventDefault();
    setAddBusy(true);
    try {
      const payload = {
        template: addTemplate,
        rest_weekday: Number(addRestWeekday),
      };
      if (selectedCandidate?.employee_id) payload.employee_id = selectedCandidate.employee_id;
      else if (addHrid.trim()) payload.hrid = addHrid.trim();
      else {
        notify("Choose an agent from the list or type their HRID.", "error");
        setAddBusy(false);
        return;
      }
      const result = await api.post("/schedules/supabase/members", payload);
      notify(result.data?.message || "Agent added to the weekly roster.", "success");
      setAddOpen(false);
      await load();
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setAddBusy(false);
    }
  }

  async function confirmRemoveAgent() {
    if (!removeTarget?.employee_id) return;
    setRemoveBusy(true);
    try {
      const result = await api.delete(`/schedules/supabase/members/${removeTarget.employee_id}`);
      notify(result.data?.message || "Agent removed from the weekly roster.", "success");
      setRemoveTarget(null);
      await load();
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setRemoveBusy(false);
    }
  }

  const rows = (roster?.rows || []).filter((row) => {
    const text = `${row.hrid} ${row.name}`.toLowerCase();
    if (query.trim() && !text.includes(query.trim().toLowerCase())) return false;
    if (shift && !Object.values(row.days).some((day) => day.label === shift)) return false;
    return true;
  });

  const teammates = useMemo(() => (roster?.rows || []).filter((row) => row.employee_id), [roster]);

  const coverage = useMemo(() => {
    const counts = {};
    WEEKDAYS.forEach(([, label]) => {
      counts[label] = { working: 0, off: 0, byShift: {} };
    });
    (roster?.rows || []).forEach((row) => {
      WEEKDAYS.forEach(([key, label]) => {
        const day = row.days?.[key];
        if (!day) return;
        if (day.is_rest_day) counts[label].off += 1;
        else {
          counts[label].working += 1;
          const shiftLabel = day.label || `${day.start_time}-${day.end_time}`;
          counts[label].byShift[shiftLabel] = (counts[label].byShift[shiftLabel] || 0) + 1;
        }
      });
    });
    return counts;
  }, [roster]);

  const openSwaps = (swaps?.items || []).filter((item) => item.status === "pending_tl" || item.status === "awaiting_peer");

  function openExchange(seed = {}) {
    setSwapForm({
      ...EMPTY_SWAP,
      apply_immediately: canEdit,
      message: canEdit ? "Confirmed schedule exchange." : "",
      ...seed,
    });
    setSwapOpen(true);
  }

  function edit(row) {
    setError("");
    setDraft({
      employee_id: row.employee_id,
      hrid: row.hrid,
      name: row.name,
      days: WEEKDAYS.map(([key]) => ({ ...row.days[key] })),
    });
  }

  function updateDay(index, patch) {
    setDraft((current) => ({
      ...current,
      days: current.days.map((day, position) => (position === index ? { ...day, ...patch } : day)),
    }));
  }

  async function save(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await api.put(`/schedules/supabase/${draft.employee_id}`, {
        days: draft.days.map((day) => ({
          id: day.id,
          is_rest_day: day.is_rest_day,
          start_time: day.is_rest_day ? "" : day.start_time,
          end_time: day.is_rest_day ? "" : day.end_time,
        })),
      });
      notify("Schedule saved.", "success");
      setDraft(null);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function importExcel(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setImporting(true);
    try {
      const body = new FormData();
      body.append("file", file);
      const result = await api.form("/schedules/supabase/import", "POST", body);
      const { updated, skipped, errors } = result.data;
      notify(`Imported ${updated} agent schedule(s).`, errors?.length ? "warning" : "success");
      if (skipped?.length) notify(`Skipped ${skipped.length} row(s) outside your team or unknown HRID.`, "warning");
      if (errors?.length) notify(errors[0].message, "error");
      await load();
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setImporting(false);
    }
  }

  async function submitSwap(event) {
    event.preventDefault();
    if (canEdit && !swapForm.requester_employee_id) {
      notify("Choose the first agent by name or HRID.", "error");
      return;
    }
    if (!swapForm.target_employee_id) {
      notify("Choose the second agent by name or HRID.", "error");
      return;
    }
    if (swapForm.scope === "selected_days" && swapForm.selected_weekdays.length === 0) {
      notify("Select at least one day to change.", "error");
      return;
    }
    setSwapBusy(true);
    try {
      const payload = {
        requester_employee_id: canEdit ? swapForm.requester_employee_id : undefined,
        target_employee_id: swapForm.target_employee_id,
        request_type: swapForm.request_type,
        scope: swapForm.scope,
        requester_weekday: swapForm.requester_weekday,
        target_weekday: swapForm.scope === "single_day" ? swapForm.target_weekday : swapForm.requester_weekday,
        selected_weekdays: swapForm.selected_weekdays,
        message: swapForm.message,
        apply_immediately: canEdit ? Boolean(swapForm.apply_immediately) : false,
      };
      const result = await api.post("/schedules/swaps", payload);
      if (canEdit && swapForm.apply_immediately) {
        notify("Exchange applied. Confirmation sent to both agents.", "success");
      } else if (canEdit) {
        notify("Exchange saved. Waiting for the other agent to agree.", "success");
      } else {
        notify("Swap request sent. A team leader or admin must approve it.", "success");
      }
      setSwapOpen(false);
      setSwapForm(EMPTY_SWAP);
      await load();
      return result;
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setSwapBusy(false);
    }
  }

  async function actOnSwap(item, action, decision) {
    setSwapBusy(true);
    try {
      if (action === "forward") await api.post(`/schedules/swaps/${item.id}/forward`, {});
      else if (action === "peer") await api.post(`/schedules/swaps/${item.id}/peer-decide`, { decision });
      else if (action === "reject") await api.post(`/schedules/swaps/${item.id}/reject`, { review_note: "Rejected by team leader or admin." });
      else if (action === "cancel") await api.post(`/schedules/swaps/${item.id}/cancel`, {});
      notify("Swap updated.", "success");
      await load();
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setSwapBusy(false);
    }
  }

  async function submitMarketplace(event) {
    event.preventDefault();
    setMarketBusy(true);
    try {
      const payload = {
        requester_weekday: marketForm.requester_weekday,
        request_type: marketForm.request_type,
        message: marketForm.message,
      };
      if (marketForm.desired_weekday) payload.desired_weekday = marketForm.desired_weekday;
      if (marketForm.desired_is_rest_day !== "") payload.desired_is_rest_day = marketForm.desired_is_rest_day === "true";
      const result = await api.post("/schedules/marketplace", payload);
      const matchCount = (result.data?.matches || []).length;
      notify(
        matchCount
          ? `Request published. ${matchCount} match(es) found — waiting for team leader approval.`
          : "Request published. No match yet; it stays open for 4 hours.",
        "success",
      );
      setMarketOpen(false);
      setMarketForm({
        requester_weekday: "friday",
        request_type: "swap_both",
        desired_weekday: "",
        desired_is_rest_day: "",
        message: "",
      });
      await load();
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setMarketBusy(false);
    }
  }

  async function actMarketplace(kind, id, body = {}) {
    setMarketBusy(true);
    try {
      if (kind === "cancel") await api.post(`/schedules/marketplace/${id}/cancel`, body);
      else if (kind === "refresh") await api.post(`/schedules/marketplace/${id}/refresh`, {});
      else if (kind === "approve") await api.post(`/schedules/marketplace/matches/${id}/approve`, body);
      else if (kind === "reject") await api.post(`/schedules/marketplace/matches/${id}/reject`, body);
      notify("Marketplace updated.", "success");
      await load();
    } catch (err) {
      notify(err.message, "error");
    } finally {
      setMarketBusy(false);
    }
  }

  const marketItems = marketplace?.items || [];
  const queueItems = marketQueue?.items || [];

  const subtitle = canEdit
    ? "Excel-style weekly roster. Named exchanges, open marketplace matching, edit cells, or import from Excel."
    : "Your weekly schedule is read-only. Use named exchange or the open marketplace (auto-match, 4-hour expiry).";

  const agentA = teammates.find((row) => row.employee_id === swapForm.requester_employee_id);
  const agentB = teammates.find((row) => row.employee_id === swapForm.target_employee_id);

  return (
    <>
      <PageHeader
        title="Weekly Schedule"
        subtitle={subtitle}
        actions={(
          <>
            <button type="button" className="btn btn-outline-primary" onClick={() => setMarketOpen(true)}>
              Open marketplace
            </button>
            <button type="button" className="btn btn-primary" onClick={() => openExchange()}>
              {canEdit ? "Exchange schedules" : "Request exchange"}
            </button>
            {canEdit && <Link className="btn btn-light" to="/schedule-ops">Shift templates</Link>}
            {canEdit && (
              <label className="btn btn-outline-primary mb-0">
                {importing ? "Importing…" : "Import Excel"}
                <input type="file" accept=".xlsx,.xlsm,.xls" hidden disabled={importing} onChange={importExcel} />
              </label>
            )}
            {canManageRoster && (
              <button type="button" className="btn btn-outline-primary" onClick={openAddAgent}>
                Add agent to roster
              </button>
            )}
            <button type="button" className="btn btn-outline-secondary" onClick={() => downloadCsv("/schedules/supabase/export", "weekly-schedules.xlsx").catch((err) => notify(err.message, "error"))}>Export to Excel</button>
            <button
              type="button"
              className="btn btn-outline-secondary"
              onClick={async () => {
                try {
                  const result = await api.post("/schedules/email-weekly", {});
                  notify(result.data?.message || `Weekly schedule emailed to ${result.data?.to_email || "your email"}.`, "success");
                } catch (err) {
                  notify(err.message, "error");
                }
              }}
            >
              Email my week
            </button>
          </>
        )}
      />

      <section className="stat-row">
        <Stat label="Agents" value={roster ? roster.agents : "—"} />
        <Stat label="Schedule entries" value={roster ? roster.entries : "—"} />
        <Stat label="Open swaps" value={openSwaps.length} />
      </section>

      {canEdit && (
        <section className="panel">
          <div className="panel-heading">
            <h2>Coverage planning</h2>
            <span>Working vs day-off headcount</span>
          </div>
          <div className="table-responsive">
            <table className="table align-middle">
              <thead><tr><th>Day</th><th>Working</th><th>Day off</th><th>By shift</th></tr></thead>
              <tbody>
                {WEEKDAYS.map(([, label]) => (
                  <tr key={label}>
                    <td>{label}</td>
                    <td>{coverage[label]?.working || 0}</td>
                    <td>{coverage[label]?.off || 0}</td>
                    <td>{Object.entries(coverage[label]?.byShift || {}).map(([name, count]) => `${name}: ${count}`).join(" · ") || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <section className="panel schedule-exchange-panel">
        <div className="panel-heading">
          <div>
            <h2>Open Schedule Exchange Marketplace</h2>
            <span>Publish without naming a teammate. Matches are found company-wide within your department only. Any authorized team leader can approve. Expires in exactly 4 hours.</span>
          </div>
          <button type="button" className="btn btn-sm btn-primary" onClick={() => setMarketOpen(true)} disabled={marketBusy}>
            Publish open request
          </button>
        </div>
        {!marketplace ? (
          <p className="text-secondary mb-0">Loading marketplace…</p>
        ) : marketItems.length === 0 ? (
          <EmptyState
            icon="bi-shop-window"
            title="No open marketplace requests"
            message="Publish an open request to find eligible colleagues in your department. Requests expire 4 hours after publish."
          />
        ) : (
          <div className="table-responsive">
            <table className="table align-middle">
              <thead>
                <tr>
                  <th>Requester</th>
                  <th>Department</th>
                  <th>Day</th>
                  <th>Want</th>
                  <th>Status</th>
                  <th>Expires</th>
                  <th>Matches</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {marketItems.map((item) => (
                  <tr key={item.id}>
                    <td>
                      {item.requester_name}
                      <div className="small text-secondary">{item.requester_hrid}</div>
                    </td>
                    <td>
                      <span className="small">{item.department_name || "—"}</span>
                    </td>
                    <td>{item.requester_day}</td>
                    <td>
                      {typeLabel(item.request_type)}
                      <div className="small text-secondary">
                        {item.desired_day ? `Prefer ${item.desired_day}` : "Any eligible day"}
                        {item.desired_is_rest_day === true ? " · off" : item.desired_is_rest_day === false ? " · working" : ""}
                      </div>
                    </td>
                    <td><span className={`badge text-bg-${marketStatusTone(item.status)}`}>{marketStatusLabel(item.status)}</span></td>
                    <td>
                      <Countdown remaining={item.remaining} expiresAt={item.expires_at} nowTick={nowTick} />
                    </td>
                    <td>{(item.matches || []).filter((m) => m.status === "proposed").length}</td>
                    <td className="text-nowrap">
                      {(isAgent || canEdit) && ["open", "match_found", "awaiting_tl_approval"].includes(item.status) && (
                        <>
                          <button type="button" className="btn btn-sm btn-outline-secondary me-1" disabled={marketBusy} onClick={() => actMarketplace("refresh", item.id)}>Refresh</button>
                          <button type="button" className="btn btn-sm btn-link" disabled={marketBusy} onClick={() => actMarketplace("cancel", item.id)}>Cancel</button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {canEdit && (
          <div className="marketplace-queue mt-4">
            <h3 className="h6">Company-wide marketplace approval queue</h3>
            <p className="small text-secondary mb-2">Any authorized team leader can approve an eligible exchange. One approval completes it.</p>
            {!marketQueue ? (
              <p className="text-secondary mb-0">Loading approval queue…</p>
            ) : queueItems.length === 0 ? (
              <p className="text-secondary mb-0">No marketplace matches waiting for approval.</p>
            ) : (
              <div className="d-grid gap-3">
                {queueItems.map((item) => (
                  <div key={item.id} className="marketplace-card">
                    <div className="marketplace-card-head">
                      <div>
                        <strong>{item.requester_name}</strong>
                        <span className="text-secondary"> · {item.requester_hrid} · {item.requester_day}</span>
                        <div className="small text-secondary">Department: {item.department_name || "—"}</div>
                      </div>
                      <Countdown remaining={item.remaining} expiresAt={item.expires_at} nowTick={nowTick} />
                    </div>
                    <p className="mb-2 small">{item.message}</p>
                    {(item.matches || []).filter((m) => m.status === "proposed").length === 0 ? (
                      <p className="small text-secondary mb-0">No valid matches yet. Matching will keep looking until expiry.</p>
                    ) : (item.matches || []).filter((m) => m.status === "proposed").map((match) => (
                      <div key={match.id} className="marketplace-match">
                        <div>
                          <strong>{match.candidate_name}</strong>
                          <span className="text-secondary"> · {match.candidate_hrid} · score {match.score}</span>
                          <div className="small text-secondary">Department: {match.department_name || item.department_name || "—"}</div>
                          <div className="small text-secondary">{(match.explanation || []).join(" · ")}</div>
                          <div className="small">
                            Proposed: {(match.day_pairs || []).map((pair) => `${weekdayTitle(pair.requester_weekday)} ↔ ${weekdayTitle(pair.target_weekday)}`).join(", ")}
                          </div>
                          <div className="small text-secondary">
                            After swap rest check: {match.validation?.twelve_hour_rest ? "OK" : "Failed"}
                          </div>
                        </div>
                        <div className="text-nowrap">
                          <button
                            type="button"
                            className="btn btn-sm btn-success me-1"
                            disabled={marketBusy}
                            onClick={() => {
                              if (window.confirm(`Approve exchange between ${item.requester_name} and ${match.candidate_name}? Both schedules will change.`)) {
                                actMarketplace("approve", match.id, { review_note: "Approved from marketplace queue." });
                              }
                            }}
                          >
                            Approve
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm btn-outline-danger"
                            disabled={marketBusy}
                            onClick={() => actMarketplace("reject", match.id, { review_note: "Rejected from marketplace queue." })}
                          >
                            Reject
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </section>

      <section className="panel schedule-exchange-panel">
        <div className="panel-heading">
          <div>
            <h2>Named schedule exchanges</h2>
            <span>{canEdit ? "Admin / team leader can apply and confirm. Agent requests need your approval." : "Agent → team leader/admin → other agent → both agree"}</span>
          </div>
          <button type="button" className="btn btn-sm btn-primary" onClick={() => openExchange()}>
            {canEdit ? "New named exchange" : "New named request"}
          </button>
        </div>
        {!swaps ? (
          <p className="text-secondary mb-0">Loading swap requests…</p>
        ) : (swaps.items || []).length === 0 ? (
          <EmptyState icon="bi-arrow-left-right" title="No exchange requests" message="Use Exchange schedules to swap days, off days, or both between two agents." />
        ) : (
          <div className="table-responsive">
            <table className="table align-middle">
              <thead>
                <tr>
                  <th>From</th>
                  <th>With</th>
                  <th>What</th>
                  <th>Days</th>
                  <th>Status</th>
                  <th>Note</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {swaps.items.map((item) => (
                  <tr key={item.id}>
                    <td>{item.requester_name}<div className="small text-secondary">{item.requester_hrid}</div></td>
                    <td>{item.target_name}<div className="small text-secondary">{item.target_hrid}</div></td>
                    <td>{typeLabel(item.request_type)}<div className="small text-secondary">{scopeLabel(item.scope)}</div></td>
                    <td>{item.days_summary || `${item.requester_day} ↔ ${item.target_day}`}</td>
                    <td><span className={`badge text-bg-${statusTone(item.status)}`}>{statusLabel(item.status)}</span></td>
                    <td>{item.message}</td>
                    <td className="text-nowrap">
                      {canEdit && item.status === "pending_tl" && (
                        <>
                          <button type="button" className="btn btn-sm btn-primary me-1" disabled={swapBusy} onClick={() => actOnSwap(item, "forward")}>Send to agent</button>
                          <button type="button" className="btn btn-sm btn-outline-danger" disabled={swapBusy} onClick={() => actOnSwap(item, "reject")}>Reject</button>
                        </>
                      )}
                      {item.status === "awaiting_peer" && (isAgent || user.role === "super_admin" || user.role === "hr_admin") && (
                        <>
                          <button type="button" className="btn btn-sm btn-success me-1" disabled={swapBusy} onClick={() => actOnSwap(item, "peer", "accepted")}>Agree</button>
                          <button type="button" className="btn btn-sm btn-outline-danger" disabled={swapBusy} onClick={() => actOnSwap(item, "peer", "rejected")}>Decline</button>
                        </>
                      )}
                      {isAgent && (item.status === "pending_tl" || item.status === "awaiting_peer") && (
                        <button type="button" className="btn btn-sm btn-link" disabled={swapBusy} onClick={() => actOnSwap(item, "cancel")}>Cancel</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2>Weekly roster</h2>
            <span>Search by employee name or HRID. Add or remove agents that already exist in the directory.</span>
          </div>
          {canManageRoster && (
            <button type="button" className="btn btn-sm btn-primary" onClick={openAddAgent}>
              Add agent to roster
            </button>
          )}
        </div>
        <div className="row g-2 mb-3">
          <div className="col-md-6">
            <label className="form-label" htmlFor="schedule-search">Agent or HRID</label>
            <input id="schedule-search" className="form-control" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search by name or HRID" />
          </div>
          <div className="col-md-4">
            <label className="form-label" htmlFor="schedule-shift">Shift</label>
            <select id="schedule-shift" className="form-select" value={shift} onChange={(event) => setShift(event.target.value)}>
              <option value="">All shifts</option>
              <option value="02:00 PM–11:00 PM">02:00 PM–11:00 PM</option>
              <option value="08:00 PM–05:00 AM">08:00 PM–05:00 AM</option>
              <option value="Day off">Day off</option>
            </select>
          </div>
        </div>
        <div className="schedule-legend mb-3">
          <span className="schedule-chip schedule-chip-day">Day / early</span>
          <span className="schedule-chip schedule-chip-mid">Mid / evening</span>
          <span className="schedule-chip schedule-chip-late">Late / overnight</span>
          <span className="schedule-chip schedule-chip-off">OFF</span>
          <span className="schedule-chip schedule-chip-vacation">Vacation</span>
        </div>
        {!roster ? (
          <EmptyState icon="bi-calendar-week" title="Loading schedules" message="Reading the weekly schedule." />
        ) : rows.length === 0 ? (
          <EmptyState icon="bi-calendar-week" title="No matching agents" message="Try another name, HRID, or shift." />
        ) : (
          <div className="table-responsive schedule-sheet-wrap">
            <table className="table align-middle schedule-sheet">
              <thead>
                <tr>
                  <th>HRID</th>
                  <th>Employee</th>
                  {WEEKDAYS.map(([key, title]) => <th key={key}>{title}</th>)}
                  {canEdit && <th />}
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.employee_id}>
                    <td className="schedule-id">{row.hrid}</td>
                    <td className="schedule-name">{row.name}</td>
                    {WEEKDAYS.map(([key]) => {
                      const day = row.days[key];
                      const label = day?.label || "—";
                      const tone = shiftTone(label);
                      return (
                        <td key={key} className={`schedule-cell schedule-cell-${tone}`}>
                          {tone === "off" ? "OFF" : label}
                        </td>
                      );
                    })}
                    {canEdit && (
                      <td className="text-nowrap">
                        <button type="button" className="btn btn-sm btn-outline-primary me-1" onClick={() => edit(row)}>Edit week</button>
                        <button
                          type="button"
                          className="btn btn-sm btn-outline-secondary me-1"
                          onClick={() => openExchange({ requester_employee_id: row.employee_id })}
                        >
                          Exchange
                        </button>
                        {canManageRoster && (
                          <button
                            type="button"
                            className="btn btn-sm btn-outline-danger"
                            onClick={() => setRemoveTarget(row)}
                          >
                            Remove
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <Modal
        open={addOpen}
        title="Add agent to weekly roster"
        onClose={() => setAddOpen(false)}
        size="modal-lg modal-dialog-scrollable"
        footer={(
          <>
            <button className="btn btn-link" type="button" onClick={() => setAddOpen(false)}>Cancel</button>
            <button className="btn btn-primary" type="submit" form="roster-add-form" disabled={addBusy}>
              {addBusy ? "Adding…" : "Add to roster"}
            </button>
          </>
        )}
      >
        <form id="roster-add-form" onSubmit={submitAddAgent}>
          <p className="text-secondary">
            Pick someone who already has an account or HRID in the directory. This creates their seven weekly schedule rows. It does not create a new employee record.
          </p>
          <div className="row g-3">
            <div className="col-md-7">
              <label className="form-label" htmlFor="roster-add-search">Search directory</label>
              <input
                id="roster-add-search"
                className="form-control"
                value={addSearch}
                onChange={(event) => {
                  setAddSearch(event.target.value);
                  setSelectedCandidate(null);
                }}
                placeholder="Name or HRID"
                autoComplete="off"
              />
              <div className="employee-picker-menu mt-2">
                {candidateBusy ? (
                  <div className="employee-picker-empty">Searching…</div>
                ) : candidates.length === 0 ? (
                  <div className="employee-picker-empty">No directory agents left off the roster match that search.</div>
                ) : (
                  candidates.map((item) => (
                    <button
                      key={item.employee_id}
                      type="button"
                      className={`employee-picker-option${selectedCandidate?.employee_id === item.employee_id ? " active" : ""}`}
                      onClick={() => {
                        setSelectedCandidate(item);
                        setAddHrid(item.hrid || "");
                        setAddSearch(`${item.name} (${item.hrid})`);
                      }}
                    >
                      <strong>{item.name}</strong>
                      <span>{item.hrid}</span>
                    </button>
                  ))
                )}
              </div>
            </div>
            <div className="col-md-5">
              <label className="form-label" htmlFor="roster-add-hrid">Or enter HRID exactly</label>
              <input
                id="roster-add-hrid"
                className="form-control"
                value={addHrid}
                onChange={(event) => {
                  setAddHrid(event.target.value);
                  setSelectedCandidate(null);
                }}
                placeholder="Saved HRID / employee code"
              />
              <label className="form-label mt-3" htmlFor="roster-add-template">Default shift</label>
              <select id="roster-add-template" className="form-select" value={addTemplate} onChange={(event) => setAddTemplate(event.target.value)}>
                <option value="shift_pm">02:00 PM–11:00 PM</option>
                <option value="shift_night">08:00 PM–05:00 AM</option>
              </select>
              <label className="form-label mt-3" htmlFor="roster-add-rest">Day off</label>
              <select id="roster-add-rest" className="form-select" value={addRestWeekday} onChange={(event) => setAddRestWeekday(event.target.value)}>
                <option value="6">Saturday</option>
                <option value="0">Sunday</option>
                <option value="1">Monday</option>
                <option value="2">Tuesday</option>
                <option value="3">Wednesday</option>
                <option value="4">Thursday</option>
                <option value="5">Friday</option>
              </select>
            </div>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(removeTarget)}
        title="Remove agent from weekly roster"
        onClose={() => setRemoveTarget(null)}
        footer={(
          <>
            <button className="btn btn-link" type="button" onClick={() => setRemoveTarget(null)}>Cancel</button>
            <button className="btn btn-danger" type="button" disabled={removeBusy} onClick={confirmRemoveAgent}>
              {removeBusy ? "Removing…" : "Remove from roster"}
            </button>
          </>
        )}
      >
        {removeTarget && (
          <p className="mb-0">
            Remove <strong>{removeTarget.name}</strong> ({removeTarget.hrid}) from the weekly roster?
            Their seven schedule rows will be deleted. The employee account and HRID stay in the directory.
          </p>
        )}
      </Modal>

      <Modal
        open={Boolean(draft)}
        title={draft ? `Edit schedule · ${draft.name}` : "Edit schedule"}
        onClose={() => setDraft(null)}
        size="modal-lg modal-dialog-scrollable"
        footer={(
          <>
            <button className="btn btn-link" type="button" onClick={() => setDraft(null)}>Cancel</button>
            <button className="btn btn-primary" type="submit" form="schedule-edit-form" disabled={saving}>{saving ? "Saving…" : "Save schedule"}</button>
          </>
        )}
      >
        {draft && (
          <form id="schedule-edit-form" onSubmit={save}>
            <p className="text-secondary">{draft.hrid}. Saving keeps at least 12 hours between shifts.</p>
            {error && <div className="alert alert-danger">{error}</div>}
            <div className="schedule-edit-grid">
              {draft.days.map((day, index) => (
                <div className="schedule-edit-row" key={day.id}>
                  <strong>{WEEKDAYS[index][1]}</strong>
                  <div className="form-check">
                    <input id={`rest-${day.id}`} className="form-check-input" type="checkbox" checked={day.is_rest_day} onChange={(event) => updateDay(index, { is_rest_day: event.target.checked })} />
                    <label className="form-check-label" htmlFor={`rest-${day.id}`}>Day off</label>
                  </div>
                  <div>
                    <label className="form-label" htmlFor={`start-${day.id}`}>Start</label>
                    <input id={`start-${day.id}`} className="form-control" type="time" value={day.start_time || ""} disabled={day.is_rest_day} onChange={(event) => updateDay(index, { start_time: event.target.value })} />
                  </div>
                  <div>
                    <label className="form-label" htmlFor={`end-${day.id}`}>End</label>
                    <input id={`end-${day.id}`} className="form-control" type="time" value={day.end_time || ""} disabled={day.is_rest_day} onChange={(event) => updateDay(index, { end_time: event.target.value })} />
                  </div>
                </div>
              ))}
            </div>
          </form>
        )}
      </Modal>

      <Modal
        open={marketOpen}
        title="Publish open schedule exchange"
        onClose={() => setMarketOpen(false)}
        footer={(
          <>
            <button className="btn btn-link" type="button" onClick={() => setMarketOpen(false)}>Cancel</button>
            <button className="btn btn-primary" type="submit" form="marketplace-form" disabled={marketBusy}>
              {marketBusy ? "Publishing…" : "Publish (expires in 4 hours)"}
            </button>
          </>
        )}
      >
        <form id="marketplace-form" className="schedule-exchange-form" onSubmit={submitMarketplace}>
          <p className="schedule-exchange-banner mb-0">
            You do not choose a colleague. The system finds eligible matches across the company within your department only (same department ID). Team leaders do not need to match. Any authorized team leader can approve before schedules change.
          </p>
          <div className="row g-3">
            <div className="col-md-6">
              <label className="form-label" htmlFor="market-day">Day you want to exchange</label>
              <select
                id="market-day"
                className="form-select"
                value={marketForm.requester_weekday}
                onChange={(event) => setMarketForm((current) => ({ ...current, requester_weekday: event.target.value }))}
                required
              >
                {WEEKDAYS.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
              </select>
            </div>
            <div className="col-md-6">
              <label className="form-label" htmlFor="market-type">Exchange type</label>
              <select
                id="market-type"
                className="form-select"
                value={marketForm.request_type}
                onChange={(event) => setMarketForm((current) => ({ ...current, request_type: event.target.value }))}
              >
                <option value="swap_both">Days and off</option>
                <option value="swap_days">Working days</option>
                <option value="swap_off">Off days</option>
              </select>
            </div>
            <div className="col-md-6">
              <label className="form-label" htmlFor="market-desired-day">Preferred day from teammate (optional)</label>
              <select
                id="market-desired-day"
                className="form-select"
                value={marketForm.desired_weekday}
                onChange={(event) => setMarketForm((current) => ({ ...current, desired_weekday: event.target.value }))}
              >
                <option value="">Any eligible day</option>
                {WEEKDAYS.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
              </select>
            </div>
            <div className="col-md-6">
              <label className="form-label" htmlFor="market-desired-rest">Preferred day type (optional)</label>
              <select
                id="market-desired-rest"
                className="form-select"
                value={marketForm.desired_is_rest_day}
                onChange={(event) => setMarketForm((current) => ({ ...current, desired_is_rest_day: event.target.value }))}
              >
                <option value="">Any</option>
                <option value="true">Off day</option>
                <option value="false">Working day</option>
              </select>
            </div>
            <div className="col-12">
              <label className="form-label" htmlFor="market-message">Message (optional)</label>
              <textarea
                id="market-message"
                className="form-control"
                rows={2}
                value={marketForm.message}
                onChange={(event) => setMarketForm((current) => ({ ...current, message: event.target.value }))}
                placeholder="Why you need this exchange"
              />
            </div>
          </div>
        </form>
      </Modal>

      <Modal
        open={swapOpen}
        title={canEdit ? "Exchange agent schedules" : "Request a schedule exchange"}
        onClose={() => setSwapOpen(false)}
        size="modal-lg modal-dialog-scrollable"
        footer={(
          <>
            <button className="btn btn-link" type="button" onClick={() => setSwapOpen(false)}>Cancel</button>
            <button className="btn btn-primary" type="submit" form="schedule-exchange-form" disabled={swapBusy}>
              {swapBusy ? "Working…" : canEdit && swapForm.apply_immediately ? "Apply & confirm" : canEdit ? "Send for agent agreement" : "Send for approval"}
            </button>
          </>
        )}
      >
        <form id="schedule-exchange-form" className="schedule-exchange-form" onSubmit={submitSwap}>
          <ol className="schedule-exchange-steps">
            <li>Choose the two agents by name or HRID.</li>
            <li>Choose days only, off only, or both.</li>
            <li>Choose one day, selected days, or the full week.</li>
            <li>{canEdit ? "Apply and send confirmation to both agents, or ask the other agent to agree." : "A team leader or admin must approve before schedules change."}</li>
          </ol>

          <div className="row g-3">
            {canEdit && (
              <div className="col-md-6">
                <EmployeePicker
                  id="exchange-agent-a"
                  label="First agent"
                  value={swapForm.requester_employee_id}
                  options={teammates.filter((row) => row.employee_id !== swapForm.target_employee_id)}
                  onChange={(employeeId) => setSwapForm((current) => ({ ...current, requester_employee_id: employeeId }))}
                  required
                />
              </div>
            )}
            <div className={canEdit ? "col-md-6" : "col-12"}>
              <EmployeePicker
                id="exchange-agent-b"
                label={canEdit ? "Second agent" : "Swap with"}
                value={swapForm.target_employee_id}
                options={teammates.filter((row) => row.employee_id !== swapForm.requester_employee_id)}
                onChange={(employeeId) => setSwapForm((current) => ({ ...current, target_employee_id: employeeId }))}
                required
              />
            </div>

            <div className="col-md-4">
              <label className="form-label" htmlFor="exchange-type">What to exchange</label>
              <select
                id="exchange-type"
                className="form-select"
                value={swapForm.request_type}
                onChange={(event) => setSwapForm((current) => ({ ...current, request_type: event.target.value }))}
              >
                <option value="swap_days">Days only (working shifts)</option>
                <option value="swap_off">Off only</option>
                <option value="swap_both">Both (days and off)</option>
              </select>
            </div>

            <div className="col-md-4">
              <label className="form-label" htmlFor="exchange-scope">How many days</label>
              <select
                id="exchange-scope"
                className="form-select"
                value={swapForm.scope}
                onChange={(event) => {
                  const scope = event.target.value;
                  setSwapForm((current) => ({
                    ...current,
                    scope,
                    selected_weekdays: scope === "full_week" ? WEEKDAYS.map(([key]) => key) : current.selected_weekdays,
                  }));
                }}
              >
                <option value="single_day">One day</option>
                <option value="selected_days">Selected days</option>
                <option value="full_week">Full week</option>
              </select>
            </div>

            {canEdit && (
              <div className="col-md-4">
                <label className="form-label" htmlFor="exchange-apply">Confirmation</label>
                <select
                  id="exchange-apply"
                  className="form-select"
                  value={swapForm.apply_immediately ? "now" : "peer"}
                  onChange={(event) => setSwapForm((current) => ({ ...current, apply_immediately: event.target.value === "now" }))}
                >
                  <option value="now">Apply now & notify both agents</option>
                  <option value="peer">Ask second agent to agree first</option>
                </select>
              </div>
            )}

            {swapForm.scope === "single_day" && (
              <>
                <div className="col-md-6">
                  <label className="form-label" htmlFor="exchange-day-a">{canEdit ? "First agent day" : "My day"}</label>
                  <select
                    id="exchange-day-a"
                    className="form-select"
                    value={swapForm.requester_weekday}
                    onChange={(event) => setSwapForm((current) => ({ ...current, requester_weekday: event.target.value }))}
                  >
                    {WEEKDAYS.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
                  </select>
                </div>
                <div className="col-md-6">
                  <label className="form-label" htmlFor="exchange-day-b">{canEdit ? "Second agent day" : "Their day"}</label>
                  <select
                    id="exchange-day-b"
                    className="form-select"
                    value={swapForm.target_weekday}
                    onChange={(event) => setSwapForm((current) => ({ ...current, target_weekday: event.target.value }))}
                  >
                    {WEEKDAYS.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
                  </select>
                </div>
              </>
            )}

            {swapForm.scope === "selected_days" && (
              <div className="col-12">
                <span className="form-label d-block">Which days will be changed</span>
                <div className="schedule-day-checks">
                  {WEEKDAYS.map(([key, label]) => {
                    const checked = swapForm.selected_weekdays.includes(key);
                    return (
                      <label key={key} className={`schedule-day-check ${checked ? "is-on" : ""}`}>
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={(event) => {
                            setSwapForm((current) => {
                              const selected = event.target.checked
                                ? [...current.selected_weekdays, key]
                                : current.selected_weekdays.filter((day) => day !== key);
                              return { ...current, selected_weekdays: selected };
                            });
                          }}
                        />
                        {label}
                      </label>
                    );
                  })}
                </div>
                <p className="small text-secondary mb-0 mt-2">Each checked weekday is exchanged between the two agents (same weekday).</p>
              </div>
            )}

            {swapForm.scope === "full_week" && (
              <div className="col-12">
                <div className="schedule-exchange-banner">
                  The full Saturday–Friday week will be exchanged between the two agents.
                </div>
              </div>
            )}

            <div className="col-12">
              <label className="form-label" htmlFor="exchange-message">{canEdit ? "Confirmation note" : "Message to team leader / admin"}</label>
              <textarea
                id="exchange-message"
                className="form-control"
                rows={2}
                required
                minLength={3}
                value={swapForm.message}
                onChange={(event) => setSwapForm((current) => ({ ...current, message: event.target.value }))}
                placeholder={canEdit ? "Reason or confirmation note sent with the exchange" : "Why you need this exchange"}
              />
            </div>
          </div>

          {(agentA || agentB) && (
            <div className="schedule-exchange-preview mt-3">
              <strong>Preview</strong>
              <p className="mb-0">
                {canEdit ? (agentA?.name || "First agent") : "You"}
                {canEdit && agentA?.hrid ? ` (${agentA.hrid})` : ""}
                {" ↔ "}
                {agentB?.name || "Second agent"}
                {agentB?.hrid ? ` (${agentB.hrid})` : ""}
                {" · "}
                {typeLabel(swapForm.request_type)}
                {" · "}
                {swapForm.scope === "single_day"
                  && `${WEEKDAYS.find(([key]) => key === swapForm.requester_weekday)?.[1]} ↔ ${WEEKDAYS.find(([key]) => key === swapForm.target_weekday)?.[1]}`}
                {swapForm.scope === "selected_days"
                  && (swapForm.selected_weekdays.map((key) => WEEKDAYS.find(([day]) => day === key)?.[1]).filter(Boolean).join(", ") || "No days selected")}
                {swapForm.scope === "full_week" && "Full week"}
              </p>
            </div>
          )}
        </form>
      </Modal>
    </>
  );
}

function EmployeePicker({ id, label, value, options, onChange, required }) {
  const [search, setSearch] = useState("");
  const selected = options.find((row) => row.employee_id === value);
  const filtered = useMemo(() => {
    const needle = search.trim().toLowerCase();
    if (!needle) return options.slice(0, 12);
    return options
      .filter((row) => `${row.name} ${row.hrid}`.toLowerCase().includes(needle))
      .slice(0, 12);
  }, [options, search]);

  return (
    <div className="employee-picker">
      <label className="form-label" htmlFor={id}>{label}</label>
      <input
        id={id}
        className="form-control"
        value={selected && !search ? `${selected.name} (${selected.hrid})` : search}
        onChange={(event) => {
          setSearch(event.target.value);
          if (value) onChange("");
        }}
        onFocus={() => {
          if (selected) setSearch("");
        }}
        placeholder="Type name or HRID"
        autoComplete="off"
        required={required && !value}
      />
      {value && selected && (
        <button
          type="button"
          className="btn btn-sm btn-link employee-picker-clear"
          onClick={() => {
            onChange("");
            setSearch("");
          }}
        >
          Clear
        </button>
      )}
      {(!value || search) && (
        <div className="employee-picker-menu">
          {filtered.length === 0 ? (
            <div className="employee-picker-empty">No matching agent</div>
          ) : filtered.map((row) => (
            <button
              key={row.employee_id}
              type="button"
              className="employee-picker-option"
              onClick={() => {
                onChange(row.employee_id);
                setSearch("");
              }}
            >
              <strong>{row.name}</strong>
              <span>{row.hrid}</span>
            </button>
          ))}
        </div>
      )}
      <input type="hidden" value={value} required={required} readOnly />
    </div>
  );
}

function typeLabel(type) {
  return ({
    swap_days: "Days only",
    swap_off: "Off only",
    swap_both: "Days and off",
  })[type] || type;
}

function scopeLabel(scope) {
  return ({
    single_day: "One day",
    selected_days: "Selected days",
    full_week: "Full week",
  })[scope] || "One day";
}

function statusLabel(status) {
  return ({
    pending_tl: "Waiting for team leader / admin",
    awaiting_peer: "Waiting for other agent",
    completed: "Applied",
    rejected: "Rejected",
    cancelled: "Cancelled",
  })[status] || status;
}

function statusTone(status) {
  return ({
    pending_tl: "warning",
    awaiting_peer: "info",
    completed: "success",
    rejected: "danger",
    cancelled: "secondary",
  })[status] || "secondary";
}

function marketStatusLabel(status) {
  return ({
    open: "Open / matching",
    match_found: "Match found",
    awaiting_tl_approval: "Awaiting team leader",
    completed: "Approved",
    rejected: "Rejected",
    cancelled: "Cancelled",
    expired: "Expired",
  })[status] || status;
}

function marketStatusTone(status) {
  return ({
    open: "info",
    match_found: "warning",
    awaiting_tl_approval: "warning",
    completed: "success",
    rejected: "danger",
    cancelled: "secondary",
    expired: "secondary",
  })[status] || "secondary";
}

function weekdayTitle(number) {
  const map = {
    6: "Saturday",
    0: "Sunday",
    1: "Monday",
    2: "Tuesday",
    3: "Wednesday",
    4: "Thursday",
    5: "Friday",
  };
  return map[Number(number)] || String(number);
}

function Countdown({ remaining, expiresAt, nowTick }) {
  let label = remaining?.label;
  if (!label && expiresAt) {
    const ends = new Date(expiresAt).getTime();
    const seconds = Math.max(0, Math.floor((ends - nowTick) / 1000));
    if (seconds <= 0) label = "Expired";
    else {
      const hours = Math.floor(seconds / 3600);
      const minutes = Math.floor((seconds % 3600) / 60);
      label = hours ? `${hours}h ${minutes}m remaining` : `${Math.max(minutes, 1)}m remaining`;
    }
  }
  return <span className={`marketplace-countdown ${(label || "").startsWith("Expired") ? "is-expired" : ""}`}>{label || "—"}</span>;
}

function Stat({ label, value }) {
  return (
    <div className="schedule-stat">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}
