import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import EmptyState from "../components/EmptyState";
import Field from "../components/Field";
import PageHeader from "../components/PageHeader";
import { useToast } from "../context/ToastContext";
import { api } from "../services/api";
import { formatDate, label } from "../services/format";

const EMPTY_PREFS = {
  leave_alerts: true,
  attendance_alerts: true,
  document_expiry: true,
  lifecycle_alerts: true,
  payroll_alerts: true,
  schedule_alerts: true,
  email_enabled: false,
  email_payslip: true,
  email_schedule: true,
  reminder_days: 14,
};

function targetLink(notice) {
  if (notice.entity_type === "leave") return "/leaves";
  if (notice.entity_type === "attendance_correction") return "/attendance";
  if (notice.entity_type === "document") return "/documents";
  return null;
}

export default function Notifications() {
  const { notify } = useToast();
  const [items, setItems] = useState([]);
  const [unread, setUnread] = useState(0);
  const [prefs, setPrefs] = useState(EMPTY_PREFS);
  const [saving, setSaving] = useState(false);

  function load() {
    api.get("/notifications").then((result) => {
      setItems(result.data.items || []);
      setUnread(result.data.unread || 0);
    }).catch((error) => notify(error.message, "error"));
    api.get("/notifications/preferences").then((result) => {
      setPrefs({ ...EMPTY_PREFS, ...(result.data || {}) });
    }).catch(() => {});
  }

  useEffect(() => {
    load();
  }, []);

  async function markRead(notice) {
    if (!notice.read_at) {
      await api.post(`/notifications/${notice.id}/read`, {}).catch(() => {});
    }
    load();
  }

  async function markAll() {
    try {
      await api.post("/notifications/read-all", {});
      notify("All notifications marked as read.", "success");
      load();
    } catch (error) {
      notify(error.message, "error");
    }
  }

  async function savePrefs(event) {
    event.preventDefault();
    setSaving(true);
    try {
      const saved = await api.put("/notifications/preferences", prefs);
      setPrefs({ ...EMPTY_PREFS, ...(saved.data || {}) });
      notify("Notification preferences saved.", "success");
    } catch (error) {
      notify(error.message, "error");
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Notifications"
        subtitle="In-app alerts plus optional email for payslips and weekly schedules. Preferences apply to your account."
        actions={<button type="button" className="btn btn-light" onClick={markAll} disabled={!unread}>Mark all read</button>}
      />
      <section className="panel">
        <div className="d-flex justify-content-between align-items-center mb-3">
          <h2 className="h5 mb-0">Inbox {unread ? `(${unread} unread)` : ""}</h2>
        </div>
        {items.length === 0 ? (
          <EmptyState icon="bi-bell" title="No notifications" message="Approvals, corrections, and expiry reminders appear here." />
        ) : (
          <div className="table-responsive">
            <table className="table align-middle">
              <thead>
                <tr>
                  <th>When</th>
                  <th>Type</th>
                  <th>Title</th>
                  <th>Message</th>
                  <th>Status</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {items.map((notice) => {
                  const href = targetLink(notice);
                  return (
                    <tr key={notice.id} className={notice.read_at ? "" : "table-warning"}>
                      <td>{formatDate(notice.created_at)}</td>
                      <td>{label(notice.kind)}</td>
                      <td>{notice.title}</td>
                      <td>{notice.body}</td>
                      <td>{notice.read_at ? "Read" : "Unread"}</td>
                      <td className="text-end">
                        {!notice.read_at && (
                          <button type="button" className="btn btn-sm btn-light me-2" onClick={() => markRead(notice)}>Mark read</button>
                        )}
                        {href && <Link to={href} onClick={() => markRead(notice)}>Open</Link>}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <form className="panel" onSubmit={savePrefs}>
        <h2 className="h5">Preferences</h2>
        <p className="text-secondary">Choose which in-app alerts you want. Turn on email delivery to receive payslip and weekly schedule messages when SMTP is configured on the server.</p>
        {[
          ["leave_alerts", "Leave alerts"],
          ["attendance_alerts", "Attendance and correction alerts"],
          ["document_expiry", "Document and certification expiry"],
          ["lifecycle_alerts", "Lifecycle, probation, and contract alerts"],
          ["payroll_alerts", "Payroll alerts"],
          ["schedule_alerts", "Schedule alerts"],
          ["email_enabled", "Allow email delivery"],
          ["email_payslip", "Email payslips"],
          ["email_schedule", "Email weekly schedule updates"],
        ].map(([key, labelText]) => (
          <label key={key} className="form-check">
            <input
              className="form-check-input"
              type="checkbox"
              checked={Boolean(prefs[key])}
              onChange={(event) => setPrefs({ ...prefs, [key]: event.target.checked })}
            />
            {labelText}
          </label>
        ))}
        <div className="col-md-3 mt-3">
          <Field label="Reminder days before expiry" htmlFor="reminder_days">
            <input
              id="reminder_days"
              type="number"
              min="1"
              max="90"
              className="form-control"
              value={prefs.reminder_days}
              onChange={(event) => setPrefs({ ...prefs, reminder_days: Number(event.target.value) || 14 })}
            />
          </Field>
        </div>
        <button className="btn btn-primary" disabled={saving}>{saving ? "Saving..." : "Save preferences"}</button>
      </form>
    </>
  );
}
