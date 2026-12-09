import { useEffect, useState } from "react";
import PageHeader from "../components/PageHeader";
import Field from "../components/Field";
import { useAuth } from "../context/AuthContext";
import { useConfirm } from "../context/ConfirmContext";
import { useToast } from "../context/ToastContext";
import { api } from "../services/api";

export default function Settings() {
  const { refresh, user } = useAuth();
  const { notify } = useToast();
  const confirm = useConfirm();
  const [form, setForm] = useState(null);
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const [pilot, setPilot] = useState(null);
  const [pilotNote, setPilotNote] = useState("");
  const [pilotBusy, setPilotBusy] = useState(false);
  const isSuperAdmin = user?.role === "super_admin";

  useEffect(() => {
    api.get("/settings").then((result) => setForm(result.data)).catch((error) => notify(error.message, "error"));
    if (isSuperAdmin) {
      api.get("/payroll/pilot").then((result) => {
        setPilot(result.data);
        setPilotNote(result.data?.signoff_note || "");
      }).catch(() => setPilot(null));
    }
  }, [isSuperAdmin]);

  function update(event) {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }));
  }

  async function save(event) {
    event.preventDefault();
    setSaving(true);
    setErrors({});
    try {
      const result = await api.put("/settings", form);
      setForm(result.data);
      await refresh();
      notify("Settings saved.", "success");
    } catch (error) {
      setErrors(error.errors || {});
      notify(error.message, "error");
    } finally {
      setSaving(false);
    }
  }

  if (!form) return <div className="panel">Loading settings...</div>;

  return (
    <>
      <PageHeader title="Settings" subtitle="Company name, currency, attendance rules, and HR / IT contacts shown in Help." />
      <form className="panel form-panel" onSubmit={save}>
        <div className="row">
          <div className="col-md-6">
            <Field label="Company name" htmlFor="company_name" error={errors.company_name}>
              <input id="company_name" name="company_name" className="form-control" value={form.company_name || ""} onChange={update} required />
            </Field>
          </div>
          <div className="col-md-6">
            <Field label="Currency code" htmlFor="currency" error={errors.currency}>
              <input id="currency" name="currency" className="form-control" value={form.currency || ""} onChange={update} maxLength="3" required />
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="Work start" htmlFor="work_start" error={errors.work_start}>
              <input id="work_start" name="work_start" type="time" className="form-control" value={form.work_start || ""} onChange={update} required />
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="Late after" htmlFor="late_after" error={errors.late_after}>
              <input id="late_after" name="late_after" type="time" className="form-control" value={form.late_after || ""} onChange={update} required />
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="Half-day threshold (hours)" htmlFor="half_day_hours" error={errors.half_day_hours}>
              <input id="half_day_hours" name="half_day_hours" type="number" min="1" max="12" step="0.5" className="form-control" value={form.half_day_hours || ""} onChange={update} required />
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="Late grace (minutes)" htmlFor="late_grace_minutes" error={errors.late_grace_minutes}>
              <input id="late_grace_minutes" name="late_grace_minutes" type="number" min="0" max="180" step="1" className="form-control" value={form.late_grace_minutes ?? "10"} onChange={update} required />
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="Early departure grace (minutes)" htmlFor="early_grace_minutes" error={errors.early_grace_minutes}>
              <input id="early_grace_minutes" name="early_grace_minutes" type="number" min="0" max="180" step="1" className="form-control" value={form.early_grace_minutes ?? "10"} onChange={update} required />
            </Field>
          </div>
        </div>
        <h2 className="h6 mt-3">HR &amp; IT contacts</h2>
        <p className="form-text">These appear on Help &amp; policies for everyone.</p>
        <div className="row">
          <div className="col-md-6">
            <Field label="HR email" htmlFor="hr_email" error={errors.hr_email}>
              <input id="hr_email" name="hr_email" type="email" className="form-control" value={form.hr_email || ""} onChange={update} />
            </Field>
          </div>
          <div className="col-md-6">
            <Field label="HR phone" htmlFor="hr_phone" error={errors.hr_phone}>
              <input id="hr_phone" name="hr_phone" className="form-control" value={form.hr_phone || ""} onChange={update} />
            </Field>
          </div>
          <div className="col-md-6">
            <Field label="IT email" htmlFor="it_email" error={errors.it_email}>
              <input id="it_email" name="it_email" type="email" className="form-control" value={form.it_email || ""} onChange={update} />
            </Field>
          </div>
          <div className="col-md-6">
            <Field label="IT phone" htmlFor="it_phone" error={errors.it_phone}>
              <input id="it_phone" name="it_phone" className="form-control" value={form.it_phone || ""} onChange={update} />
            </Field>
          </div>
          <div className="col-md-12">
            <Field label="Support hours" htmlFor="support_hours" error={errors.support_hours}>
              <input id="support_hours" name="support_hours" className="form-control" value={form.support_hours || ""} onChange={update} />
            </Field>
          </div>
        </div>
        <p className="form-text">Grace applies to each employee’s own shift. Late after is used only when that person has no weekly schedule.</p>
        <button className="btn btn-primary" disabled={saving}>{saving ? "Saving..." : "Save settings"}</button>
      </form>
      {isSuperAdmin && pilot && (
        <section className="panel form-panel mt-4">
          <h2 className="h5">Finance pilot controls</h2>
          <p className="text-secondary">
            Live bank payment stays off until a qualified Egyptian payroll specialist completes the checklist in
            {" "}docs/EGYPT_PAYROLL_SPECIALIST_VALIDATION.md. Designated pilot period: <strong>{pilot.pilot_period_label}</strong>.
          </p>
          <div className="row g-3">
            <div className="col-md-4">
              <label className="form-check">
                <input
                  className="form-check-input"
                  type="checkbox"
                  checked={Boolean(pilot.pilot_mode)}
                  onChange={(event) => setPilot((current) => ({ ...current, pilot_mode: event.target.checked }))}
                />
                Pilot mode on (lock/pay only for pilot period)
              </label>
            </div>
            <div className="col-md-4">
              <label className="form-check">
                <input
                  className="form-check-input"
                  type="checkbox"
                  checked={Boolean(pilot.checklist_complete)}
                  onChange={(event) => setPilot((current) => ({ ...current, checklist_complete: event.target.checked }))}
                />
                Specialist checklist complete
              </label>
            </div>
            <div className="col-md-4">
              <label className="form-check">
                <input
                  className="form-check-input"
                  type="checkbox"
                  checked={Boolean(pilot.bank_transfers_enabled)}
                  onChange={(event) => setPilot((current) => ({ ...current, bank_transfers_enabled: event.target.checked }))}
                />
                Enable live bank transfers
              </label>
            </div>
            <div className="col-12">
              <Field label="Sign-off note" htmlFor="pilot-signoff">
                <textarea
                  id="pilot-signoff"
                  className="form-control"
                  rows="3"
                  value={pilotNote}
                  onChange={(event) => setPilotNote(event.target.value)}
                  placeholder="Specialist name, firm, date, and what was reviewed"
                />
              </Field>
            </div>
          </div>
          <button
            type="button"
            className="btn btn-outline-danger mt-3"
            disabled={pilotBusy}
            onClick={async () => {
              if (pilot.bank_transfers_enabled && !pilot.checklist_complete) {
                notify("Mark the specialist checklist complete before enabling bank transfers.", "error");
                return;
              }
              const accepted = await confirm({
                title: "Update finance pilot controls",
                message: pilot.bank_transfers_enabled
                  ? "This can enable live bank transfers. Confirm specialist sign-off is documented."
                  : "Save the finance pilot flags?",
                confirmLabel: "Save pilot controls",
                danger: Boolean(pilot.bank_transfers_enabled),
              });
              if (!accepted) return;
              setPilotBusy(true);
              try {
                const result = await api.put("/payroll/pilot", {
                  pilot_mode: pilot.pilot_mode,
                  checklist_complete: pilot.checklist_complete,
                  bank_transfers_enabled: pilot.bank_transfers_enabled,
                  signoff_note: pilotNote,
                });
                setPilot(result.data);
                setPilotNote(result.data?.signoff_note || pilotNote);
                notify("Finance pilot controls saved.", "success");
              } catch (error) {
                notify(error.message, "error");
              } finally {
                setPilotBusy(false);
              }
            }}
          >
            {pilotBusy ? "Saving…" : "Save pilot controls"}
          </button>
        </section>
      )}
    </>
  );
}
