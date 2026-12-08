import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import Field from "../components/Field";
import PageHeader from "../components/PageHeader";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { api } from "../services/api";

const EMPTY = {
  full_name: "",
  email: "",
  external_ref: "",
  phone: "",
  address: "",
  gender: "",
  date_of_birth: "",
  nationality: "",
  department_id: "",
  team_leader_id: "",
  team_leader_reason: "",
  job_title: "",
  employment_type: "full_time",
  joining_date: "",
  probation_end: "",
  confirmation_date: "",
  contract_end: "",
  termination_date: "",
  site_id: "",
  salary: "",
  employment_status: "active",
  previous_service_years: "0",
  previous_service_verified: false,
  has_disability: false,
  short_stature: false,
  hazardous_work: false,
  emergency_contact_name: "",
  emergency_contact_phone: "",
  emergency_contact_relationship: "",
  row_version: "1",
  password: "",
};

function generatePassword() {
  const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789";
  const bytes = crypto.getRandomValues(new Uint32Array(12));
  return `A1${Array.from(bytes, (value) => alphabet[value % alphabet.length]).join("")}`;
}

export default function EmployeeForm() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { notify } = useToast();
  const [form, setForm] = useState(EMPTY);
  const [departments, setDepartments] = useState([]);
  const [leaders, setLeaders] = useState([]);
  const [sites, setSites] = useState([]);
  const [savedLeader, setSavedLeader] = useState("");
  const [errors, setErrors] = useState({});
  const [photo, setPhoto] = useState(null);
  const [preview, setPreview] = useState("");
  const [existingPhoto, setExistingPhoto] = useState("");
  const [removePhoto, setRemovePhoto] = useState(false);
  const [saving, setSaving] = useState(false);
  const [issuedPassword, setIssuedPassword] = useState("");
  const [createdId, setCreatedId] = useState("");
  const editing = Boolean(id);
  const isTeamLeader = user?.role === "team_leader";
  const isAdmin = user?.role === "super_admin" || user?.role === "hr_admin";

  useEffect(() => {
    api.get("/departments?source=shared").then((result) => setDepartments(result.data)).catch((error) => notify(error.message, "error"));
    api.get("/hr/sites").then((result) => setSites(result.data || [])).catch(() => setSites([]));
    api.get("/team-leaders").then((result) => {
      const rows = result.data || [];
      setLeaders(rows);
      if (isTeamLeader && !id && rows[0]?.id) {
        setForm((current) => ({
          ...current,
          team_leader_id: String(rows[0].id),
          team_leader_reason: current.team_leader_reason || "Assigned to own team by team leader.",
          salary: current.salary || "0",
        }));
        setSavedLeader(String(rows[0].id));
      }
    }).catch(() => setLeaders([]));
    if (!id) return;
    api
      .get(`/employees/${id}`)
      .then((result) => {
        const employee = result.data;
        setForm({
          ...EMPTY,
          ...Object.fromEntries(Object.keys(EMPTY).map((key) => [key, employee[key] ?? EMPTY[key]])),
          department_id: employee.department_id ? String(employee.department_id) : "",
          team_leader_id: employee.team_leader_id ? String(employee.team_leader_id) : "",
          team_leader_reason: "",
          salary: employee.salary ?? (isTeamLeader ? "0" : ""),
          previous_service_years: String(employee.previous_service_years ?? 0),
          previous_service_verified: Boolean(employee.previous_service_verified),
          has_disability: Boolean(employee.has_disability),
          short_stature: Boolean(employee.short_stature),
          hazardous_work: Boolean(employee.hazardous_work),
          row_version: String(employee.row_version ?? 1),
        });
        setExistingPhoto(employee.photo_path || "");
        setSavedLeader(employee.team_leader_id ? String(employee.team_leader_id) : "");
      })
      .catch((error) => notify(error.message, "error"));
  }, [id, isTeamLeader]);

  function update(event) {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }));
  }

  function onPhoto(event) {
    const file = event.target.files?.[0];
    setPhoto(file || null);
    setRemovePhoto(false);
    setPreview(file ? URL.createObjectURL(file) : "");
  }

  async function onSubmit(event) {
    event.preventDefault();
    setSaving(true);
    setErrors({});
    const payload = { ...form };
    if (isTeamLeader) {
      payload.team_leader_id = form.team_leader_id || (leaders[0] ? String(leaders[0].id) : "");
      payload.team_leader_reason = form.team_leader_reason || "Assigned to own team by team leader.";
      payload.salary = "0";
    }
    const data = new FormData();
    Object.entries(payload).forEach(([key, value]) => {
      if (key === "password" && (editing || !isAdmin || !String(value || "").trim())) return;
      data.append(key, value ?? "");
    });
    if (photo) data.append("photo", photo);
    if (removePhoto) data.append("remove_photo", "true");
    try {
      const result = editing ? await api.form(`/employees/${id}`, "PUT", data) : await api.form("/employees", "POST", data);
      const tempPassword = result.data?.issued_temporary_password || (!editing && form.password ? form.password : "");
      if (!editing && tempPassword) {
        setCreatedId(String(result.data.id));
        setIssuedPassword(tempPassword);
        notify("Employee created with login. Copy the temporary password now.", "success");
        return;
      }
      notify(editing ? "Employee updated." : "Employee created.", "success");
      navigate(`/employees/${result.data.id}`);
    } catch (error) {
      setErrors(error.errors || {});
      notify(error.message, "error");
    } finally {
      setSaving(false);
    }
  }

  async function copyIssuedPassword() {
    if (!issuedPassword) return;
    try {
      await navigator.clipboard.writeText(issuedPassword);
      notify("Temporary password copied.", "success");
    } catch {
      notify("Could not copy automatically. Select and copy the password manually.", "warning");
    }
  }

  const leaderChanged = !isTeamLeader && (!editing || form.team_leader_id !== savedLeader);
  const leaderChoices = leaders.filter((leader) => leader.is_active !== false || String(leader.id) === String(savedLeader));
  const currentLeader = leaders.find((leader) => String(leader.id) === String(savedLeader));
  const nextLeader = leaders.find((leader) => String(leader.id) === String(form.team_leader_id));

  return (
    <>
      <PageHeader
        title={editing ? "Edit employee" : "Add employee"}
        subtitle={
          isTeamLeader
            ? "New people are added to your team only. Salary stays with HR Admin."
            : "Employee records, contact details and profile photos are saved to the shared Supabase directory."
        }
      />
      {issuedPassword && (
        <section className="panel">
          <div className="alert alert-warning mb-0">
            <strong>Temporary password (shown once):</strong>
            <div className="d-flex flex-wrap gap-2 align-items-center mt-2">
              <code className="user-select-all">{issuedPassword}</code>
              <button type="button" className="btn btn-sm btn-outline-secondary" onClick={copyIssuedPassword}>Copy</button>
              <button
                type="button"
                className="btn btn-sm btn-primary"
                onClick={() => navigate(createdId ? `/employees/${createdId}` : "/employees")}
              >
                Open employee
              </button>
            </div>
            <p className="mb-0 mt-2 small">
              Share it securely. On first sign-in the employee must update the password before the dashboard opens.
            </p>
          </div>
        </section>
      )}
      {!issuedPassword && <form className="panel form-panel" onSubmit={onSubmit}>
        <div className="row g-3">
          <div className="col-md-6">
            <Field label="Full name" htmlFor="full_name" error={errors.full_name}>
              <input id="full_name" name="full_name" className="form-control" value={form.full_name} onChange={update} required />
            </Field>
          </div>
          <div className="col-md-6">
            <Field label="Email" htmlFor="email" error={errors.email}>
              <input id="email" name="email" type="email" className="form-control" value={form.email} onChange={update} required />
            </Field>
          </div>
          {!editing && isAdmin && (
            <div className="col-md-6">
              <Field label="Login password (optional)" htmlFor="password" error={errors.password}>
                <div className="input-group">
                  <input
                    id="password"
                    name="password"
                    className="form-control"
                    value={form.password}
                    onChange={update}
                    placeholder="Leave blank to create the employee without a login"
                  />
                  <button type="button" className="btn btn-light" onClick={() => setForm((current) => ({ ...current, password: generatePassword() }))}>
                    Generate
                  </button>
                </div>
                <div className="form-text">
                  If set, creates their login now. They must update this password on first sign-in before the dashboard opens.
                </div>
              </Field>
            </div>
          )}
          <div className="col-md-6">
            <Field label="BP ID" htmlFor="external_ref" error={errors.external_ref}>
              <input id="external_ref" name="external_ref" className="form-control" value={form.external_ref} onChange={update} placeholder="Optional badge or directory id" />
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="Phone" htmlFor="phone" error={errors.phone}>
              <input id="phone" name="phone" type="tel" className="form-control" value={form.phone} onChange={update} required />
            </Field>
          </div>
          {!isTeamLeader && (
            <>
          <div className="col-md-4">
            <Field label="Gender" htmlFor="gender" error={errors.gender}>
              <select id="gender" name="gender" className="form-select" value={form.gender} onChange={update}>
                <option value="">Not specified</option>
                <option value="female">Female</option>
                <option value="male">Male</option>
                <option value="other">Other</option>
                <option value="undisclosed">Prefer not to say</option>
              </select>
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="Date of birth" htmlFor="date_of_birth" error={errors.date_of_birth}>
              <input id="date_of_birth" name="date_of_birth" type="date" className="form-control" value={form.date_of_birth} onChange={update} />
            </Field>
          </div>
          <div className="col-md-6">
            <Field label="Nationality" htmlFor="nationality" error={errors.nationality}>
              <input id="nationality" name="nationality" className="form-control" value={form.nationality} onChange={update} />
            </Field>
          </div>
          <div className="col-12">
            <Field label="Address" htmlFor="address" error={errors.address}>
              <input id="address" name="address" className="form-control" value={form.address} onChange={update} />
            </Field>
          </div>
            </>
          )}
          <div className="col-md-4">
            <Field label="Department" htmlFor="department_id" error={errors.department_id}>
              <select
                id="department_id"
                name="department_id"
                className="form-select"
                value={form.department_id}
                onChange={update}
                disabled={isTeamLeader}
              >
                <option value="">Unassigned</option>
                {departments
                  .filter((department) => department.is_active !== false || String(department.id) === String(form.department_id))
                  .map((department) => (
                    <option key={department.id} value={department.id}>
                      {department.name}{department.department_code ? ` (${department.department_code})` : ""}
                    </option>
                  ))}
              </select>
            </Field>
            {isTeamLeader && <p className="text-muted small">Only HR Admin or Super Admin can change departments.</p>}
          </div>
          <div className="col-md-4">
            <Field label="Team leader" htmlFor="team_leader_id" error={errors.team_leader_id}>
              <select
                id="team_leader_id"
                name="team_leader_id"
                className="form-select"
                value={form.team_leader_id}
                onChange={update}
                required
                disabled={isTeamLeader}
              >
                <option value="">Choose a team leader</option>
                {leaderChoices.map((leader) => (
                  <option key={leader.id} value={leader.id}>{leader.name}{leader.is_active === false ? " (inactive)" : ""}</option>
                ))}
              </select>
            </Field>
            <p className="text-muted small">
              {isTeamLeader ? "New employees stay on your team." : "Choose an active team leader from the shared directory."}
            </p>
          </div>
          {leaderChanged && (
            <div className="col-md-4">
              <Field label="Reason for this team leader" htmlFor="team_leader_reason" error={errors.team_leader_reason}>
                <input id="team_leader_reason" name="team_leader_reason" className="form-control" value={form.team_leader_reason} onChange={update} required />
              </Field>
              {editing && (
                <p className="text-muted small">
                  Current: {currentLeader?.name || "None"}. New: {nextLeader?.name || "Choose a team leader"}.
                </p>
              )}
            </div>
          )}
          <div className="col-md-4">
            <Field label="Job title" htmlFor="job_title" error={errors.job_title}>
              <input id="job_title" name="job_title" className="form-control" value={form.job_title} onChange={update} required />
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="Employment type" htmlFor="employment_type" error={errors.employment_type}>
              <select id="employment_type" name="employment_type" className="form-select" value={form.employment_type} onChange={update}>
                <option value="full_time">Full time</option>
                <option value="part_time">Part time</option>
                <option value="contract">Contract</option>
                <option value="intern">Intern</option>
              </select>
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="Joining date" htmlFor="joining_date" error={errors.joining_date}>
              <input id="joining_date" name="joining_date" type="date" className="form-control" value={form.joining_date} onChange={update} required />
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="Probation end" htmlFor="probation_end" error={errors.probation_end}>
              <input id="probation_end" name="probation_end" type="date" className="form-control" value={form.probation_end} onChange={update} />
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="Confirmation date" htmlFor="confirmation_date" error={errors.confirmation_date}>
              <input id="confirmation_date" name="confirmation_date" type="date" className="form-control" value={form.confirmation_date} onChange={update} />
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="Contract end" htmlFor="contract_end" error={errors.contract_end}>
              <input id="contract_end" name="contract_end" type="date" className="form-control" value={form.contract_end} onChange={update} />
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="Termination date" htmlFor="termination_date" error={errors.termination_date}>
              <input id="termination_date" name="termination_date" type="date" className="form-control" value={form.termination_date} onChange={update} />
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="Work site" htmlFor="site_id" error={errors.site_id}>
              <select id="site_id" name="site_id" className="form-select" value={form.site_id} onChange={update}>
                <option value="">No site</option>
                {sites.map((site) => <option key={site.id} value={site.id}>{site.name}</option>)}
              </select>
            </Field>
          </div>
          {!isTeamLeader && (
          <div className="col-md-4">
            <Field label="Salary" htmlFor="salary" error={errors.salary}>
              <input id="salary" name="salary" type="number" min="0" step="0.01" className="form-control" value={form.salary} onChange={update} required />
            </Field>
          </div>
          )}
          <div className="col-md-4">
            <Field label="Status" htmlFor="employment_status" error={errors.employment_status}>
              <select id="employment_status" name="employment_status" className="form-select" value={form.employment_status} onChange={update}>
                <option value="active">Active</option>
                <option value="inactive">Inactive</option>
              </select>
            </Field>
          </div>
          {!isTeamLeader && (
            <>
              <div className="col-12"><hr className="my-1" /><strong>Leave entitlement factors</strong></div>
              <div className="col-md-4">
                <Field label="Previous service years" htmlFor="previous_service_years" error={errors.previous_service_years}>
                  <input id="previous_service_years" name="previous_service_years" type="number" min="0" max="60" className="form-control" value={form.previous_service_years} onChange={update} />
                </Field>
              </div>
              <div className="col-md-8 d-flex flex-wrap align-items-center gap-3 pt-4">
                <label className="form-check mb-0">
                  <input className="form-check-input" type="checkbox" checked={Boolean(form.previous_service_verified)} onChange={(event) => setForm((current) => ({ ...current, previous_service_verified: event.target.checked }))} />
                  Previous service verified
                </label>
                <label className="form-check mb-0">
                  <input className="form-check-input" type="checkbox" checked={Boolean(form.has_disability)} onChange={(event) => setForm((current) => ({ ...current, has_disability: event.target.checked }))} />
                  Disability
                </label>
                <label className="form-check mb-0">
                  <input className="form-check-input" type="checkbox" checked={Boolean(form.short_stature)} onChange={(event) => setForm((current) => ({ ...current, short_stature: event.target.checked }))} />
                  Short stature
                </label>
                <label className="form-check mb-0">
                  <input className="form-check-input" type="checkbox" checked={Boolean(form.hazardous_work)} onChange={(event) => setForm((current) => ({ ...current, hazardous_work: event.target.checked }))} />
                  Hazardous work
                </label>
              </div>
            </>
          )}
          <div className="col-md-4">
            <Field label="Emergency contact" htmlFor="emergency_contact_name" error={errors.emergency_contact_name}>
              <input id="emergency_contact_name" name="emergency_contact_name" className="form-control" value={form.emergency_contact_name} onChange={update} />
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="Emergency phone" htmlFor="emergency_contact_phone" error={errors.emergency_contact_phone}>
              <input id="emergency_contact_phone" name="emergency_contact_phone" className="form-control" value={form.emergency_contact_phone} onChange={update} />
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="Relationship" htmlFor="emergency_contact_relationship" error={errors.emergency_contact_relationship}>
              <input id="emergency_contact_relationship" name="emergency_contact_relationship" className="form-control" value={form.emergency_contact_relationship} onChange={update} />
            </Field>
          </div>
          <div className="col-md-6">
            <Field label="Profile photo" htmlFor="photo" error={errors.photo}>
              <input id="photo" name="photo" type="file" accept="image/png,image/jpeg,image/webp" className="form-control" onChange={onPhoto} required={!editing && !existingPhoto} />
            </Field>
            {(preview || (existingPhoto && !removePhoto)) && (
              <img className="photo-preview" src={preview || `/api/uploads/photos/${existingPhoto}`} alt="Profile preview" />
            )}
            {editing && existingPhoto && (
              <label className="form-check mt-2">
                <input className="form-check-input" type="checkbox" checked={removePhoto} onChange={(event) => setRemovePhoto(event.target.checked)} />
                <span className="form-check-label">Remove current photo</span>
              </label>
            )}
          </div>
        </div>
        {departments.length === 0 && <p className="text-muted">No departments yet. You can still save the employee, or <Link to="/departments">create a department</Link> first.</p>}
        <div className="form-actions">
          <Link className="btn btn-light" to={editing ? `/employees/${id}` : "/employees"}>
            Cancel
          </Link>
          <button className="btn btn-primary" type="submit" disabled={saving}>
            {saving ? "Saving..." : "Save employee"}
          </button>
        </div>
      </form>}
    </>
  );
}
