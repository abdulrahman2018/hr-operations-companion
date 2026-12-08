import { useEffect, useState } from "react";
import { Link, NavLink, Navigate, Route, Routes } from "react-router-dom";
import EmptyState from "../components/EmptyState";
import Field from "../components/Field";
import Modal from "../components/Modal";
import PageHeader from "../components/PageHeader";
import StatusBadge from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { api } from "../services/api";
import { formatDate, label } from "../services/format";

const NAV = [
  { to: "/workforce-calendar", end: true, label: "Company Overview" },
  { to: "/workforce-calendar/management", label: "Management Schedule", roles: ["super_admin"] },
  { to: "/workforce-calendar/departments", label: "Department Schedules" },
  { to: "/workforce-calendar/activities", label: "Meetings & Activities" },
  { to: "/workforce-calendar/mine", label: "My Schedule" },
  { to: "/workforce-calendar/requests", label: "Schedule Change Requests" },
  { to: "/workforce-calendar/reports", label: "Schedule Reports", roles: ["super_admin"] },
];

function todayIso() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

function weekRange(anchor = todayIso()) {
  const day = new Date(`${anchor}T12:00:00`);
  const weekday = day.getDay(); // 0 Sun
  const saturdayOffset = (weekday + 1) % 7;
  const start = new Date(day);
  start.setDate(day.getDate() - saturdayOffset);
  const end = new Date(start);
  end.setDate(start.getDate() + 6);
  const fmt = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  return { from: fmt(start), to: fmt(end) };
}

export default function WorkforceCalendar() {
  const { user } = useAuth();
  const isSuper = user?.role === "super_admin";
  const links = NAV.filter((item) => !item.roles || item.roles.includes(user?.role));

  return (
    <div className="workforce-calendar">
      <PageHeader
        title="Company Workforce Calendar"
        subtitle={
          isSuper
            ? "Only Super Admin can create, edit, publish, or approve schedules. Existing Weekly Schedules stay unchanged."
            : "View your published schedule and submit change requests. Schedule edits are Super Admin only."
        }
      />
      <nav className="workforce-subnav">
        {links.map((item) => (
          <NavLink key={item.to} to={item.to} end={Boolean(item.end)} className={({ isActive }) => `workforce-subnav-link ${isActive ? "active" : ""}`}>
            {item.label}
          </NavLink>
        ))}
      </nav>
      <Routes>
        <Route index element={isSuper ? <OverviewPage /> : <Navigate to="/workforce-calendar/mine" replace />} />
        <Route path="management" element={isSuper ? <ManagementPage /> : <Navigate to="/workforce-calendar/mine" replace />} />
        <Route path="departments" element={<DepartmentsPage isSuper={isSuper} />} />
        <Route path="activities" element={<ActivitiesPage isSuper={isSuper} />} />
        <Route path="mine" element={<MySchedulePage />} />
        <Route path="requests" element={<RequestsPage isSuper={isSuper} />} />
        <Route path="reports" element={isSuper ? <ReportsPage /> : <Navigate to="/workforce-calendar/mine" replace />} />
        <Route path="*" element={<Navigate to="/workforce-calendar" replace />} />
      </Routes>
    </div>
  );
}

function OverviewPage() {
  const { notify } = useToast();
  const [date, setDate] = useState(todayIso());
  const [data, setData] = useState(null);

  useEffect(() => {
    api
      .get(`/workforce-calendar/overview?date=${date}`)
      .then((result) => setData(result.data))
      .catch((error) => notify(error.message, "error"));
  }, [date]);

  if (!data) return <section className="panel">Loading overview...</section>;

  return (
    <>
      <section className="panel">
        <div className="filters">
          <input type="date" className="form-control" value={date} onChange={(event) => setDate(event.target.value)} aria-label="Overview date" />
        </div>
        <div className="stat-row">
          <Stat label="Scheduled" value={data.total_scheduled} />
          <Stat label="Working" value={data.currently_working} />
          <Stat label="Off today" value={data.off_today} />
          <Stat label="Drafts" value={data.draft_count} />
          <Stat label="Pending requests" value={data.pending_requests} />
          <Stat label="Conflicts" value={(data.conflicts || []).length} />
        </div>
      </section>
      <section className="panel">
        <div className="panel-heading"><h2>Upcoming meetings</h2></div>
        {(data.upcoming_activities || []).length === 0 ? (
          <EmptyState icon="bi-calendar-event" title="No meetings today" />
        ) : (
          <ActivityTable rows={data.upcoming_activities} />
        )}
      </section>
      <section className="panel">
        <div className="panel-heading"><h2>Published schedules</h2></div>
        <ScheduleTable rows={data.schedules || []} canEdit={false} />
      </section>
    </>
  );
}

function ManagementPage() {
  return <ScheduleEditor scope="management" />;
}

function DepartmentsPage({ isSuper }) {
  const { notify } = useToast();
  const [departments, setDepartments] = useState([]);
  const [departmentId, setDepartmentId] = useState("");
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState({ department_code: "", name: "" });

  useEffect(() => {
    api.get("/departments?source=shared").then((result) => setDepartments(result.data || [])).catch((error) => notify(error.message, "error"));
  }, []);

  async function createDepartment(event) {
    event.preventDefault();
    try {
      // Use the shared departments API so create works the same as the Departments page.
      const result = await api.post("/departments", {
        department_code: form.department_code,
        name: form.name,
        description: form.name,
        is_active: true,
      });
      setDepartments((current) => [...current, result.data]);
      setDepartmentId(String(result.data.id));
      setCreating(false);
      setForm({ department_code: "", name: "" });
      notify("Department created.", "success");
    } catch (error) {
      notify(error.message, "error");
    }
  }

  return (
    <>
      <section className="panel">
        <div className="filters">
          <select className="form-select" value={departmentId} onChange={(event) => setDepartmentId(event.target.value)} aria-label="Department">
            <option value="">All departments</option>
            {departments.map((department) => (
              <option key={department.id} value={department.id}>{department.name}</option>
            ))}
          </select>
          {isSuper && (
            <button type="button" className="btn btn-light" onClick={() => setCreating(true)}>Add department</button>
          )}
        </div>
        {!isSuper && <p className="form-text">Department schedules are read-only for your role.</p>}
      </section>
      <ScheduleEditor scope="department" departmentId={departmentId} canEdit={isSuper} />
      <Modal open={creating} title="Add department" onClose={() => setCreating(false)} footer={<><button type="button" className="btn btn-light" onClick={() => setCreating(false)}>Cancel</button><button form="dept-form" className="btn btn-primary">Save</button></>}>
        <form id="dept-form" onSubmit={createDepartment}>
          <Field label="Code" htmlFor="dept-code">
            <input id="dept-code" className="form-control" value={form.department_code} onChange={(event) => setForm({ ...form, department_code: event.target.value })} required />
          </Field>
          <Field label="Name" htmlFor="dept-name">
            <input id="dept-name" className="form-control" value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} required />
          </Field>
        </form>
      </Modal>
    </>
  );
}

function ScheduleEditor({ scope, departmentId = "", canEdit = true }) {
  const { notify } = useToast();
  const [range, setRange] = useState(weekRange());
  const [rows, setRows] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [jobTitles, setJobTitles] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(emptySchedule());
  const [saving, setSaving] = useState(false);

  function load() {
    const params = new URLSearchParams({ from: range.from, to: range.to });
    if (departmentId) params.set("department_id", departmentId);
    api.get(`/workforce-calendar/schedules?${params}`).then((result) => setRows(result.data.items || [])).catch((error) => notify(error.message, "error"));
  }

  useEffect(() => {
    load();
  }, [range.from, range.to, departmentId]);

  useEffect(() => {
    if (!canEdit) return;
    api.get("/employees/options").then((result) => setEmployees(result.data || [])).catch(() => setEmployees([]));
    api.get("/workforce-calendar/job-titles").then((result) => setJobTitles(result.data || [])).catch(() => setJobTitles([]));
    api.get("/departments?source=shared").then((result) => setDepartments(result.data || [])).catch(() => setDepartments([]));
  }, [canEdit]);

  function openCreate() {
    setEditing("new");
    setForm({ ...emptySchedule(), work_date: range.from, department_id: departmentId || "" });
  }

  function openEdit(row) {
    setEditing(row);
    setForm({
      employee_id: row.employee_id || "",
      department_id: row.department_id || "",
      job_title_id: row.job_title_id || "",
      job_title_text: row.job_title_text || "",
      work_date: String(row.work_date || "").slice(0, 10),
      start_time: String(row.start_time || "").slice(0, 5),
      end_time: String(row.end_time || "").slice(0, 5),
      break_minutes: String(row.break_minutes ?? 0),
      is_day_off: Boolean(row.is_day_off),
      schedule_type: row.schedule_type || "fixed",
      status: row.status || "draft",
      notes: row.notes || "",
      reason: "",
    });
  }

  async function save(event) {
    event.preventDefault();
    setSaving(true);
    const payload = {
      ...form,
      break_minutes: Number(form.break_minutes || 0),
      department_id: form.department_id || null,
      job_title_id: form.job_title_id || null,
    };
    try {
      if (editing === "new") await api.post("/workforce-calendar/schedules", payload);
      else await api.put(`/workforce-calendar/schedules/${editing.id}`, payload);
      notify("Schedule saved.", "success");
      setEditing(null);
      load();
    } catch (error) {
      notify(error.message, "error");
    } finally {
      setSaving(false);
    }
  }

  async function setStatus(row, action) {
    try {
      await api.post(`/workforce-calendar/schedules/${row.id}/${action}`, { reason: `${action} from workforce calendar` });
      notify(`Schedule ${action}ed.`, "success");
      load();
    } catch (error) {
      notify(error.message, "error");
    }
  }

  return (
    <>
      <section className="panel">
        <div className="filters">
          <input type="date" className="form-control" value={range.from} onChange={(event) => setRange(weekRange(event.target.value))} aria-label="Week start" />
          <span className="filter-note">{formatDate(range.from)} – {formatDate(range.to)}</span>
          {canEdit && <button type="button" className="btn btn-primary" onClick={openCreate}>Create schedule</button>}
        </div>
        <ScheduleTable
          rows={rows}
          canEdit={canEdit}
          onEdit={openEdit}
          onPublish={(row) => setStatus(row, "publish")}
          onUnpublish={(row) => setStatus(row, "unpublish")}
          onCancel={(row) => setStatus(row, "cancel")}
        />
      </section>
      <Modal
        open={Boolean(editing)}
        title={editing === "new" ? "Create schedule" : "Edit schedule"}
        onClose={() => setEditing(null)}
        footer={<><button type="button" className="btn btn-light" onClick={() => setEditing(null)}>Cancel</button><button form="schedule-form" className="btn btn-primary" disabled={saving}>{saving ? "Saving..." : "Save"}</button></>}
      >
        <form id="schedule-form" onSubmit={save}>
          <Field label="Employee" htmlFor="wc-employee">
            <select id="wc-employee" className="form-select" value={form.employee_id} onChange={(event) => setForm({ ...form, employee_id: event.target.value })} required>
              <option value="">Choose employee</option>
              {employees.map((employee) => <option key={employee.id} value={employee.id}>{employee.full_name} ({employee.employee_code})</option>)}
            </select>
          </Field>
          <Field label="Department" htmlFor="wc-department">
            <select id="wc-department" className="form-select" value={form.department_id} onChange={(event) => setForm({ ...form, department_id: event.target.value })}>
              <option value="">Unassigned</option>
              {departments.map((department) => <option key={department.id} value={department.id}>{department.name}</option>)}
            </select>
          </Field>
          <Field label="Job title" htmlFor="wc-title">
            <select id="wc-title" className="form-select" value={form.job_title_id} onChange={(event) => {
              const title = jobTitles.find((item) => item.id === event.target.value);
              setForm({ ...form, job_title_id: event.target.value, job_title_text: title?.name || form.job_title_text });
            }}>
              <option value="">Custom / none</option>
              {jobTitles.map((title) => <option key={title.id} value={title.id}>{title.name}</option>)}
            </select>
          </Field>
          <Field label="Date" htmlFor="wc-date">
            <input id="wc-date" type="date" className="form-control" value={form.work_date} onChange={(event) => setForm({ ...form, work_date: event.target.value })} required />
          </Field>
          <label className="form-check mb-3">
            <input className="form-check-input" type="checkbox" checked={form.is_day_off} onChange={(event) => setForm({ ...form, is_day_off: event.target.checked })} />
            <span className="form-check-label">Day off</span>
          </label>
          {!form.is_day_off && (
            <div className="row g-2">
              <div className="col-md-4">
                <Field label="Start" htmlFor="wc-start">
                  <input id="wc-start" type="time" className="form-control" value={form.start_time} onChange={(event) => setForm({ ...form, start_time: event.target.value })} required />
                </Field>
              </div>
              <div className="col-md-4">
                <Field label="End" htmlFor="wc-end">
                  <input id="wc-end" type="time" className="form-control" value={form.end_time} onChange={(event) => setForm({ ...form, end_time: event.target.value })} required />
                </Field>
              </div>
              <div className="col-md-4">
                <Field label="Break (min)" htmlFor="wc-break">
                  <input id="wc-break" type="number" min="0" className="form-control" value={form.break_minutes} onChange={(event) => setForm({ ...form, break_minutes: event.target.value })} />
                </Field>
              </div>
            </div>
          )}
          <Field label="Type" htmlFor="wc-type">
            <select id="wc-type" className="form-select" value={form.schedule_type} onChange={(event) => setForm({ ...form, schedule_type: event.target.value })}>
              {["fixed", "rotating", "morning", "evening", "night", "flexible", "rest", "other"].map((type) => <option key={type} value={type}>{label(type)}</option>)}
            </select>
          </Field>
          <Field label="Status" htmlFor="wc-status">
            <select id="wc-status" className="form-select" value={form.status} onChange={(event) => setForm({ ...form, status: event.target.value })}>
              <option value="draft">Draft</option>
              <option value="published">Published</option>
              <option value="cancelled">Cancelled</option>
            </select>
          </Field>
          <Field label="Notes" htmlFor="wc-notes">
            <textarea id="wc-notes" className="form-control" rows={2} value={form.notes} onChange={(event) => setForm({ ...form, notes: event.target.value })} />
          </Field>
          <Field label="Reason for change (audit)" htmlFor="wc-reason">
            <input id="wc-reason" className="form-control" value={form.reason} onChange={(event) => setForm({ ...form, reason: event.target.value })} />
          </Field>
        </form>
      </Modal>
    </>
  );
}

function emptySchedule() {
  return {
    employee_id: "",
    department_id: "",
    job_title_id: "",
    job_title_text: "",
    work_date: todayIso(),
    start_time: "09:00",
    end_time: "17:00",
    break_minutes: "60",
    is_day_off: false,
    schedule_type: "fixed",
    status: "draft",
    notes: "",
    reason: "",
  };
}

function ScheduleTable({ rows, canEdit, onEdit, onPublish, onUnpublish, onCancel }) {
  if (!rows.length) return <EmptyState icon="bi-calendar-week" title="No schedules in this range" message="Super Admin can create draft schedules and publish them." />;
  return (
    <div className="table-responsive">
      <table className="table align-middle">
        <thead>
          <tr>
            <th>Date</th>
            <th>Employee</th>
            <th>Hours</th>
            <th>Type</th>
            <th>Status</th>
            {canEdit && <th />}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              <td>{formatDate(row.work_date)}</td>
              <td><code>{String(row.employee_id || "").slice(0, 8)}</code>{row.job_title_text ? <><br /><small>{row.job_title_text}</small></> : null}</td>
              <td>{row.is_day_off ? "Day off" : `${String(row.start_time || "").slice(0, 5)} – ${String(row.end_time || "").slice(0, 5)}`}</td>
              <td>{label(row.schedule_type)}</td>
              <td><StatusBadge value={row.status} /></td>
              {canEdit && (
                <td className="text-end action-cell">
                  <button type="button" className="btn btn-sm btn-light" onClick={() => onEdit?.(row)}>Edit</button>
                  {row.status !== "published" && <button type="button" className="btn btn-sm btn-primary" onClick={() => onPublish?.(row)}>Publish</button>}
                  {row.status === "published" && <button type="button" className="btn btn-sm btn-light" onClick={() => onUnpublish?.(row)}>Unpublish</button>}
                  {row.status !== "cancelled" && <button type="button" className="btn btn-sm btn-outline-danger" onClick={() => onCancel?.(row)}>Cancel</button>}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ActivitiesPage({ isSuper }) {
  const { notify } = useToast();
  const [range, setRange] = useState(weekRange());
  const [rows, setRows] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(emptyActivity());

  function load() {
    api.get(`/workforce-calendar/activities?from=${range.from}&to=${range.to}`).then((result) => setRows(result.data.items || [])).catch((error) => notify(error.message, "error"));
  }

  useEffect(() => { load(); }, [range.from, range.to]);
  useEffect(() => {
    if (!isSuper) return;
    api.get("/employees/options").then((result) => setEmployees(result.data || [])).catch(() => setEmployees([]));
  }, [isSuper]);

  async function save(event) {
    event.preventDefault();
    try {
      const payload = { ...form, participant_ids: form.participant_ids };
      if (editing === "new") await api.post("/workforce-calendar/activities", payload);
      else await api.put(`/workforce-calendar/activities/${editing.id}`, payload);
      notify("Activity saved.", "success");
      setEditing(null);
      load();
    } catch (error) {
      notify(error.message, "error");
    }
  }

  return (
    <section className="panel">
      <div className="filters">
        <input type="date" className="form-control" value={range.from} onChange={(event) => setRange(weekRange(event.target.value))} />
        {isSuper && <button type="button" className="btn btn-primary" onClick={() => { setEditing("new"); setForm(emptyActivity()); }}>Create activity</button>}
      </div>
      {!isSuper && <p className="form-text">You can view activities assigned to you. Only Super Admin can create or edit them.</p>}
      <ActivityTable rows={rows} />
      <Modal open={Boolean(editing)} title="Meeting / activity" onClose={() => setEditing(null)} footer={<><button type="button" className="btn btn-light" onClick={() => setEditing(null)}>Cancel</button><button form="activity-form" className="btn btn-primary">Save</button></>}>
        <form id="activity-form" onSubmit={save}>
          <Field label="Title" htmlFor="act-title"><input id="act-title" className="form-control" value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} required /></Field>
          <Field label="Date" htmlFor="act-date"><input id="act-date" type="date" className="form-control" value={form.activity_date} onChange={(event) => setForm({ ...form, activity_date: event.target.value })} required /></Field>
          <div className="row g-2">
            <div className="col-md-6"><Field label="Start" htmlFor="act-start"><input id="act-start" type="time" className="form-control" value={form.start_time} onChange={(event) => setForm({ ...form, start_time: event.target.value })} required /></Field></div>
            <div className="col-md-6"><Field label="End" htmlFor="act-end"><input id="act-end" type="time" className="form-control" value={form.end_time} onChange={(event) => setForm({ ...form, end_time: event.target.value })} required /></Field></div>
          </div>
          <Field label="Type" htmlFor="act-type">
            <select id="act-type" className="form-select" value={form.activity_type} onChange={(event) => setForm({ ...form, activity_type: event.target.value })}>
              {["meeting", "one_to_one", "coaching", "training", "client_meeting", "performance_review", "management_meeting", "other"].map((type) => <option key={type} value={type}>{label(type)}</option>)}
            </select>
          </Field>
          <Field label="Location / link" htmlFor="act-location"><input id="act-location" className="form-control" value={form.location} onChange={(event) => setForm({ ...form, location: event.target.value })} /></Field>
          <Field label="Participants" htmlFor="act-people">
            <select id="act-people" className="form-select" multiple value={form.participant_ids} onChange={(event) => setForm({ ...form, participant_ids: Array.from(event.target.selectedOptions, (option) => option.value) })}>
              {employees.map((employee) => <option key={employee.id} value={employee.id}>{employee.full_name}</option>)}
            </select>
          </Field>
          <Field label="Description" htmlFor="act-desc"><textarea id="act-desc" className="form-control" rows={3} value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} /></Field>
        </form>
      </Modal>
    </section>
  );
}

function emptyActivity() {
  return {
    title: "",
    activity_date: todayIso(),
    start_time: "10:00",
    end_time: "11:00",
    activity_type: "meeting",
    location: "",
    description: "",
    participant_ids: [],
  };
}

function ActivityTable({ rows }) {
  if (!rows.length) return <EmptyState icon="bi-people" title="No activities" />;
  return (
    <div className="table-responsive">
      <table className="table align-middle">
        <thead>
          <tr>
            <th>Date</th>
            <th>Title</th>
            <th>Time</th>
            <th>Type</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id}>
              <td>{formatDate(row.activity_date)}</td>
              <td>{row.title}<br /><small>{row.location || row.meeting_link || "—"}</small></td>
              <td>{String(row.start_time || "").slice(0, 5)} – {String(row.end_time || "").slice(0, 5)}</td>
              <td>{label(row.activity_type)}</td>
              <td><StatusBadge value={row.status} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function MySchedulePage() {
  const { notify } = useToast();
  const [data, setData] = useState(null);
  const [range, setRange] = useState(weekRange());
  const [week, setWeek] = useState([]);

  useEffect(() => {
    api.get("/workforce-calendar/mine").then((result) => setData(result.data)).catch((error) => notify(error.message, "error"));
    api.get(`/workforce-calendar/schedules?from=${range.from}&to=${range.to}`).then((result) => setWeek(result.data.items || [])).catch(() => setWeek([]));
  }, [range.from, range.to]);

  return (
    <>
      <section className="panel">
        <div className="panel-heading"><h2>Today</h2></div>
        {!data ? <p>Loading...</p> : data.schedule ? (
          <p>
            <StatusBadge value={data.schedule.status} />{" "}
            {data.schedule.is_day_off ? "Day off" : `${String(data.schedule.start_time || "").slice(0, 5)} – ${String(data.schedule.end_time || "").slice(0, 5)}`}
          </p>
        ) : (
          <EmptyState icon="bi-calendar" title="No published schedule for today" message="Ask Super Admin to publish your company schedule entry." />
        )}
      </section>
      <section className="panel">
        <div className="filters">
          <input type="date" className="form-control" value={range.from} onChange={(event) => setRange(weekRange(event.target.value))} />
          <Link className="btn btn-light" to="/workforce-calendar/requests">Request a change</Link>
        </div>
        <ScheduleTable rows={week} canEdit={false} />
      </section>
      <section className="panel">
        <div className="panel-heading"><h2>My activities</h2></div>
        <ActivityTable rows={data?.activities || []} />
      </section>
    </>
  );
}

function RequestsPage({ isSuper }) {
  const { notify } = useToast();
  const [items, setItems] = useState([]);
  const [form, setForm] = useState({ request_type: "change_hours", reason: "", proposed_work_date: todayIso(), proposed_start_time: "09:00", proposed_end_time: "17:00", proposed_is_day_off: false });
  const [deciding, setDeciding] = useState(null);
  const [decision, setDecision] = useState({ decision: "approved", apply_change: false, review_note: "" });

  function load() {
    api.get("/workforce-calendar/requests").then((result) => setItems(result.data.items || [])).catch((error) => notify(error.message, "error"));
  }

  useEffect(() => { load(); }, []);

  async function submit(event) {
    event.preventDefault();
    try {
      await api.post("/workforce-calendar/requests", form);
      notify("Request submitted.", "success");
      setForm({ ...form, reason: "" });
      load();
    } catch (error) {
      notify(error.message, "error");
    }
  }

  async function decide(event) {
    event.preventDefault();
    try {
      await api.post(`/workforce-calendar/requests/${deciding.id}/decision`, decision);
      notify("Decision saved.", "success");
      setDeciding(null);
      load();
    } catch (error) {
      notify(error.message, "error");
    }
  }

  return (
    <>
      {!isSuper && (
        <section className="panel">
          <div className="panel-heading"><h2>Submit a change request</h2></div>
          <form className="row g-2" onSubmit={submit}>
            <div className="col-md-3">
              <Field label="Type" htmlFor="req-type">
                <select id="req-type" className="form-select" value={form.request_type} onChange={(event) => setForm({ ...form, request_type: event.target.value })}>
                  {["change_hours", "change_day_off", "shift_change", "schedule_correction", "meeting_conflict", "other"].map((type) => <option key={type} value={type}>{label(type)}</option>)}
                </select>
              </Field>
            </div>
            <div className="col-md-2"><Field label="Date" htmlFor="req-date"><input id="req-date" type="date" className="form-control" value={form.proposed_work_date} onChange={(event) => setForm({ ...form, proposed_work_date: event.target.value })} /></Field></div>
            <div className="col-md-2"><Field label="Start" htmlFor="req-start"><input id="req-start" type="time" className="form-control" value={form.proposed_start_time} onChange={(event) => setForm({ ...form, proposed_start_time: event.target.value })} /></Field></div>
            <div className="col-md-2"><Field label="End" htmlFor="req-end"><input id="req-end" type="time" className="form-control" value={form.proposed_end_time} onChange={(event) => setForm({ ...form, proposed_end_time: event.target.value })} /></Field></div>
            <div className="col-md-3"><Field label="Reason" htmlFor="req-reason"><input id="req-reason" className="form-control" value={form.reason} onChange={(event) => setForm({ ...form, reason: event.target.value })} required /></Field></div>
            <div className="col-12"><button className="btn btn-primary" type="submit">Submit request</button></div>
          </form>
        </section>
      )}
      <section className="panel">
        <div className="panel-heading"><h2>{isSuper ? "All requests" : "My requests"}</h2></div>
        {items.length === 0 ? <EmptyState icon="bi-inbox" title="No requests" /> : (
          <div className="table-responsive">
            <table className="table align-middle">
              <thead>
                <tr>
                  <th>Type</th>
                  <th>Reason</th>
                  <th>Proposed</th>
                  <th>Status</th>
                  {isSuper && <th />}
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id}>
                    <td>{label(item.request_type)}</td>
                    <td>{item.reason}</td>
                    <td>
                      {item.proposed_work_date ? formatDate(item.proposed_work_date) : "—"}
                      {item.proposed_is_day_off ? " · day off" : item.proposed_start_time ? ` · ${String(item.proposed_start_time).slice(0, 5)}–${String(item.proposed_end_time || "").slice(0, 5)}` : ""}
                    </td>
                    <td><StatusBadge value={item.status} /></td>
                    {isSuper && (
                      <td className="text-end">
                        {item.status === "pending" && (
                          <button type="button" className="btn btn-sm btn-primary" onClick={() => { setDeciding(item); setDecision({ decision: "approved", apply_change: false, review_note: "" }); }}>Decide</button>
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
      <Modal open={Boolean(deciding)} title="Decide request" onClose={() => setDeciding(null)} footer={<><button type="button" className="btn btn-light" onClick={() => setDeciding(null)}>Cancel</button><button form="decide-form" className="btn btn-primary">Save decision</button></>}>
        <form id="decide-form" onSubmit={decide}>
          <Field label="Decision" htmlFor="dec-decision">
            <select id="dec-decision" className="form-select" value={decision.decision} onChange={(event) => setDecision({ ...decision, decision: event.target.value })}>
              <option value="approved">Approve</option>
              <option value="rejected">Reject</option>
            </select>
          </Field>
          <label className="form-check mb-3">
            <input className="form-check-input" type="checkbox" checked={decision.apply_change} onChange={(event) => setDecision({ ...decision, apply_change: event.target.checked })} disabled={decision.decision !== "approved"} />
            <span className="form-check-label">Also apply the proposed schedule change now</span>
          </label>
          <p className="form-text">Approval alone does not change the schedule unless you tick apply.</p>
          <Field label="Review note" htmlFor="dec-note">
            <textarea id="dec-note" className="form-control" rows={3} value={decision.review_note} onChange={(event) => setDecision({ ...decision, review_note: event.target.value })} />
          </Field>
        </form>
      </Modal>
    </>
  );
}

function ReportsPage() {
  const { notify } = useToast();
  const [range, setRange] = useState(weekRange());
  const [data, setData] = useState(null);
  const [audit, setAudit] = useState([]);

  useEffect(() => {
    api.get(`/workforce-calendar/reports?from=${range.from}&to=${range.to}`).then((result) => setData(result.data)).catch((error) => notify(error.message, "error"));
    api.get("/workforce-calendar/audit?limit=50").then((result) => setAudit(result.data.items || [])).catch(() => setAudit([]));
  }, [range.from, range.to]);

  return (
    <>
      <section className="panel">
        <div className="filters">
          <input type="date" className="form-control" value={range.from} onChange={(event) => setRange(weekRange(event.target.value))} />
        </div>
        {!data ? <p>Loading...</p> : (
          <div className="stat-row">
            <Stat label="Entries" value={data.total_entries} />
            <Stat label="Pending requests" value={data.pending_requests} />
            <Stat label="Conflicts" value={(data.conflicts || []).length} />
            {Object.entries(data.by_status || {}).map(([status, count]) => (
              <Stat key={status} label={label(status)} value={count} />
            ))}
          </div>
        )}
      </section>
      <section className="panel">
        <div className="panel-heading"><h2>Audit history</h2></div>
        {audit.length === 0 ? <EmptyState icon="bi-journal-text" title="No audit rows yet" /> : (
          <div className="table-responsive">
            <table className="table align-middle">
              <thead>
                <tr>
                  <th>When</th>
                  <th>Action</th>
                  <th>Entity</th>
                  <th>Reason</th>
                </tr>
              </thead>
              <tbody>
                {audit.map((row) => (
                  <tr key={row.id}>
                    <td>{row.created_at}</td>
                    <td>{row.action}</td>
                    <td>{row.entity_type}<br /><small>{String(row.entity_id || "").slice(0, 8)}</small></td>
                    <td>{row.reason || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  );
}

function Stat({ label: caption, value }) {
  return (
    <div className="schedule-stat">
      <span>{caption}</span>
      <strong>{value}</strong>
    </div>
  );
}
