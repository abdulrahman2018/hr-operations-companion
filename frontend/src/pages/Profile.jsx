import { useEffect, useState } from "react";
import Field from "../components/Field";
import PasswordInput from "../components/PasswordInput";
import PageHeader from "../components/PageHeader";
import StatusBadge from "../components/StatusBadge";
import { Link } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { useToast } from "../context/ToastContext";
import { api } from "../services/api";
import { formatDate, formatDateTime, formatMoney, label } from "../services/format";
import { Avatar } from "./Employees";

export default function Profile() {
  const { user, settings, refresh } = useAuth();
  const { preference, setPreference } = useTheme();
  const { notify } = useToast();
  const [employee, setEmployee] = useState(undefined);
  const [contact, setContact] = useState({ phone: "", address: "", emergency_contact_name: "", emergency_contact_phone: "", emergency_contact_relationship: "" });
  const [errors, setErrors] = useState({});
  const [photo, setPhoto] = useState(null);
  const [preview, setPreview] = useState("");
  const [passwords, setPasswords] = useState({ current_password: "", new_password: "", confirm_password: "" });
  const [passwordErrors, setPasswordErrors] = useState({});
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api
      .get("/employees/me")
      .then((result) => {
        setEmployee(result.data);
        setContact({
          phone: result.data.phone || "",
          address: result.data.address || "",
          emergency_contact_name: result.data.emergency_contact_name || "",
          emergency_contact_phone: result.data.emergency_contact_phone || "",
          emergency_contact_relationship: result.data.emergency_contact_relationship || "",
        });
      })
      .catch((error) => {
        if (error.status === 404) setEmployee(null);
        else notify(error.message, "error");
      });
  }, []);

  async function saveContact(event) {
    event.preventDefault();
    setSaving(true);
    setErrors({});
    const data = new FormData();
    Object.entries(contact).forEach(([key, value]) => data.append(key, value));
    if (photo) data.append("photo", photo);
    try {
      const result = await api.form("/employees/me", "PUT", data);
      setEmployee(result.data);
      setPhoto(null);
      setPreview((current) => {
        if (current) URL.revokeObjectURL(current);
        return "";
      });
      await refresh();
      notify("Profile updated.", "success");
    } catch (error) {
      setErrors(error.errors || {});
      notify(error.message, "error");
    } finally {
      setSaving(false);
    }
  }

  async function changePassword(event) {
    event.preventDefault();
    setPasswordErrors({});
    if (passwords.new_password !== passwords.confirm_password) {
      setPasswordErrors({ confirm_password: "Password confirmation does not match." });
      return;
    }
    try {
      await api.post("/auth/change-password", passwords);
      setPasswords({ current_password: "", new_password: "", confirm_password: "" });
      notify("Password updated.", "success");
    } catch (error) {
      setPasswordErrors(error.errors || {});
      notify(error.message, "error");
    }
  }

  return (
    <>
      <PageHeader
        title="My profile"
        subtitle="Your account, contact details, appearance, and password. Policies and support contacts are on Help."
        actions={<Link className="btn btn-light" to="/help">Help &amp; policies</Link>}
      />
      <section className="panel detail-panel">
        <h2 className="h5">Your info</h2>
        <dl className="detail-grid">
          <div><dt>Username</dt><dd>{user.username}</dd></div>
          <div><dt>Email</dt><dd>{user.email || "—"}</dd></div>
          <div><dt>Role</dt><dd>{label(user.role)}</dd></div>
          <div><dt>Last sign-in</dt><dd>{formatDateTime(user.last_login)}</dd></div>
        </dl>
      </section>
      <section className="panel">
        <h2 className="h5">Appearance</h2>
        <p className="text-secondary">Choose light, dark, or follow the device system setting.</p>
        <div className="d-flex gap-2 flex-wrap">
          {[
            ["system", "System"],
            ["light", "Light"],
            ["dark", "Dark"],
          ].map(([value, text]) => (
            <button
              key={value}
              type="button"
              className={`btn ${preference === value ? "btn-primary" : "btn-light"}`}
              onClick={() => setPreference(value)}
            >
              {text}
            </button>
          ))}
        </div>
      </section>
      {employee && (
        <form className="panel" onSubmit={saveContact}>
          <div className="d-flex align-items-center gap-3">
            {preview ? (
              <img className="avatar-photo" style={{ width: 84, height: 84 }} src={preview} alt="" />
            ) : (
              <Avatar employee={employee} size={84} />
            )}
            <div>
              <h2 className="h5 mb-1">{employee.full_name}</h2>
              <p className="text-muted mb-0">HRID {employee.employee_code} · {employee.job_title} · {employee.department_name || "Unassigned"} · Team leader: {employee.team_leader_name || "Unassigned"}</p>
            </div>
          </div>
          <StatusBadge value={employee.employment_status} />
          <dl className="detail-grid mt-3">
            <div><dt>Joining date</dt><dd>{formatDate(employee.joining_date)}</dd></div>
            <div><dt>Salary</dt><dd>{formatMoney(employee.salary, settings.currency)}</dd></div>
            <div><dt>Type</dt><dd>{label(employee.employment_type)}</dd></div>
          </dl>
          <div className="row mt-3">
            <div className="col-md-6">
              <Field label="Phone" htmlFor="profile-phone" error={errors.phone}>
                <input id="profile-phone" className="form-control" value={contact.phone} onChange={(event) => setContact({ ...contact, phone: event.target.value })} />
              </Field>
            </div>
            <div className="col-md-6">
              <Field label="Address" htmlFor="profile-address" error={errors.address}>
                <input id="profile-address" className="form-control" value={contact.address} onChange={(event) => setContact({ ...contact, address: event.target.value })} />
              </Field>
            </div>
            <div className="col-md-4">
              <Field label="Emergency contact" htmlFor="profile-emergency" error={errors.emergency_contact_name}>
                <input id="profile-emergency" className="form-control" value={contact.emergency_contact_name} onChange={(event) => setContact({ ...contact, emergency_contact_name: event.target.value })} />
              </Field>
            </div>
            <div className="col-md-4">
              <Field label="Emergency phone" htmlFor="profile-emergency-phone" error={errors.emergency_contact_phone}>
                <input id="profile-emergency-phone" className="form-control" value={contact.emergency_contact_phone} onChange={(event) => setContact({ ...contact, emergency_contact_phone: event.target.value })} />
              </Field>
            </div>
            <div className="col-md-4">
              <Field label="Relationship" htmlFor="profile-relationship" error={errors.emergency_contact_relationship}>
                <input id="profile-relationship" className="form-control" value={contact.emergency_contact_relationship} onChange={(event) => setContact({ ...contact, emergency_contact_relationship: event.target.value })} />
              </Field>
            </div>
            <div className="col-md-6">
              <Field label="Profile photo" htmlFor="profile-photo" error={errors.photo}>
                <input id="profile-photo" type="file" accept="image/png,image/jpeg,image/webp" className="form-control" onChange={(event) => {
                  const file = event.target.files?.[0] || null;
                  setPhoto(file);
                  setPreview((current) => {
                    if (current) URL.revokeObjectURL(current);
                    return file ? URL.createObjectURL(file) : "";
                  });
                }} />
              </Field>
            </div>
          </div>
          <button className="btn btn-primary" disabled={saving}>{saving ? "Saving..." : "Save contact details"}</button>
        </form>
      )}
      <form className="panel" onSubmit={changePassword}>
        <h2 className="h5">Change password</h2>
        <div className="row">
          <div className="col-md-6">
            <Field label="Current password" htmlFor="current-password" error={passwordErrors.current_password}>
              <PasswordInput id="current-password" autoComplete="current-password" value={passwords.current_password} onChange={(event) => setPasswords({ ...passwords, current_password: event.target.value })} required />
            </Field>
          </div>
          <div className="col-md-6">
            <Field label="New password" htmlFor="new-password" error={passwordErrors.new_password}>
              <PasswordInput id="new-password" autoComplete="new-password" minLength={12} value={passwords.new_password} onChange={(event) => setPasswords({ ...passwords, new_password: event.target.value })} required />
            </Field>
          </div>
          <div className="col-md-6">
            <Field label="Confirm new password" htmlFor="confirm-password" error={passwordErrors.confirm_password}>
              <PasswordInput id="confirm-password" autoComplete="new-password" minLength={12} value={passwords.confirm_password} onChange={(event) => setPasswords({ ...passwords, confirm_password: event.target.value })} required />
            </Field>
          </div>
        </div>
        <p className="text-secondary small">Use at least 12 characters. Avoid common or compromised passwords.</p>
        <button className="btn btn-primary">Update password</button>
      </form>
    </>
  );
}
