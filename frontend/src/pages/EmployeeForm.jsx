import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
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
  salary: "",
  employment_status: "active",
  emergency_contact_name: "",
  emergency_contact_phone: "",
  emergency_contact_relationship: "",
};

export default function EmployeeForm() {
  const { id } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { notify } = useToast();
  const [form, setForm] = useState(EMPTY);
  const [departments, setDepartments] = useState([]);
  const [leaders, setLeaders] = useState([]);
  const [savedLeader, setSavedLeader] = useState("");
  const [errors, setErrors] = useState({});
  const [photo, setPhoto] = useState(null);
  const [preview, setPreview] = useState("");
  const [existingPhoto, setExistingPhoto] = useState("");
  const [removePhoto, setRemovePhoto] = useState(false);
  const [saving, setSaving] = useState(false);
  const editing = Boolean(id);
  const isTeamLeader = user?.role === "team_leader";
  const fromSchedules = searchParams.get("from") === "schedules";
  const cancelTo = fromSchedules ? "/schedules" : editing ? `/employees/${id}` : "/employees";

  useEffect(() => {
    api.get("/departments?source=shared").then((result) => setDepartments(result.data)).catch((error) => notify(error.message, "error"));
    api.get("/team-leaders").then((result) => {
      const rows = result.data || [];
      setLeaders(rows);
      if (!id && isTeamLeader) {
        const own = rows.find((leader) => leader.is_active !== false) || rows[0];
        if (own) {
          setForm((current) => ({
            ...current,
            team_leader_id: String(own.id),
            team_leader_reason: current.team_leader_reason || "Assigned to own team by team leader.",
            salary: "0",
          }));
        }
      }
    }).catch(() => setLeaders([]));
    if (!id) return;
    api
      .get(`/employees/${id}`)
      .then((result) => {
        const employee = result.data;
        setForm({
          ...EMPTY,
          ...Object.fromEntries(Object.keys(EMPTY).map((key) => [key, employee[key] ?? ""])),
          department_id: employee.department_id ? String(employee.department_id) : "",
          team_leader_id: employee.team_leader_id ? String(employee.team_leader_id) : "",
          team_leader_reason: "",
          salary: employee.salary ?? "",
        });
        setExistingPhoto(employee.photo_path || "");
        setSavedLeader(employee.team_leader_id ? String(employee.team_leader_id) : "");
      })
      .catch((error) => notify(error.message, "error"));
  }, [id]);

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
    const data = new FormData();
    Object.entries(form).forEach(([key, value]) => data.append(key, value ?? ""));
    if (photo) data.append("photo", photo);
    if (removePhoto) data.append("remove_photo", "true");
    try {
      if (!editing && isTeamLeader) {
        data.set("salary", "0");
        if (!String(data.get("team_leader_reason") || "").trim()) {
          data.set("team_leader_reason", "Assigned to own team by team leader.");
        }
      }
      const result = editing ? await api.form(`/employees/${id}`, "PUT", data) : await api.form("/employees", "POST", data);
      notify(editing ? "Employee updated." : "Employee created.", "success");
      navigate(fromSchedules ? "/schedules" : `/employees/${result.data.id}`);
    } catch (error) {
      setErrors(error.errors || {});
      notify(error.message, "error");
    } finally {
      setSaving(false);
    }
  }

  const leaderChanged = !editing || form.team_leader_id !== savedLeader;
  const leaderChoices = leaders.filter((leader) => leader.is_active !== false || String(leader.id) === String(savedLeader));
  const currentLeader = leaders.find((leader) => String(leader.id) === String(savedLeader));
  const nextLeader = leaders.find((leader) => String(leader.id) === String(form.team_leader_id));
  const showLeaderPicker = !isTeamLeader || editing;
  const showSalary = !isTeamLeader || editing;

  return (
    <>
      <PageHeader
        title={editing ? "Edit employee" : "Add employee"}
        subtitle={
          fromSchedules
            ? "Add an agent to the shared directory, then return to the weekly roster."
            : "Employee records, contact details and profile photos are saved to the shared Supabase directory."
        }
      />
      <form className="panel form-panel" onSubmit={onSubmit}>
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
          <div className="col-md-4">
            <Field label="Department" htmlFor="department_id" error={errors.department_id}>
              <select id="department_id" name="department_id" className="form-select" value={form.department_id} onChange={update}>
                <option value="">Unassigned</option>
                {departments.map((department) => (
                  <option key={department.id} value={department.id}>
                    {department.name}
                  </option>
                ))}
              </select>
            </Field>
          </div>
          {showLeaderPicker ? (
            <div className="col-md-4">
              <Field label="Team leader" htmlFor="team_leader_id" error={errors.team_leader_id}>
                <select id="team_leader_id" name="team_leader_id" className="form-select" value={form.team_leader_id} onChange={update} required>
                  <option value="">Choose a team leader</option>
                  {leaderChoices.map((leader) => (
                    <option key={leader.id} value={leader.id}>{leader.name}{leader.is_active === false ? " (inactive)" : ""}</option>
                  ))}
                </select>
              </Field>
              <p className="text-muted small">Choose an active team leader from the shared directory.</p>
            </div>
          ) : (
            <div className="col-md-4">
              <Field label="Team leader" htmlFor="team_leader_id" error={errors.team_leader_id}>
                <input
                  id="team_leader_id"
                  className="form-control"
                  value={nextLeader?.name || "Your team"}
                  disabled
                  readOnly
                />
                <input type="hidden" name="team_leader_id" value={form.team_leader_id} />
                <input type="hidden" name="team_leader_reason" value={form.team_leader_reason || "Assigned to own team by team leader."} />
              </Field>
              <p className="text-muted small">New agents are assigned to your team automatically.</p>
            </div>
          )}
          {showLeaderPicker && leaderChanged && (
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
          {showSalary ? (
            <div className="col-md-4">
              <Field label="Salary" htmlFor="salary" error={errors.salary}>
                <input id="salary" name="salary" type="number" min="0" step="0.01" className="form-control" value={form.salary} onChange={update} required />
              </Field>
            </div>
          ) : (
            <input type="hidden" name="salary" value="0" />
          )}
          <div className="col-md-4">
            <Field label="Status" htmlFor="employment_status" error={errors.employment_status}>
              <select id="employment_status" name="employment_status" className="form-select" value={form.employment_status} onChange={update}>
                <option value="active">Active</option>
                <option value="inactive">Inactive</option>
              </select>
            </Field>
          </div>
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
          <Link className="btn btn-light" to={cancelTo}>
            Cancel
          </Link>
          <button className="btn btn-primary" type="submit" disabled={saving}>
            {saving ? "Saving..." : "Save employee"}
          </button>
        </div>
      </form>
    </>
  );
}
