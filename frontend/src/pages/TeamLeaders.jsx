import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import EmptyState from "../components/EmptyState";
import Field from "../components/Field";
import Modal from "../components/Modal";
import PageHeader from "../components/PageHeader";
import { useConfirm } from "../context/ConfirmContext";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { api } from "../services/api";

export default function TeamLeaders() {
  const { notify } = useToast();
  const confirm = useConfirm();
  const { user } = useAuth();
  const canManage = user?.role === "super_admin";
  const canReassign = user?.role === "super_admin" || user?.role === "hr_admin";
  const [leaders, setLeaders] = useState([]);
  const [editing, setEditing] = useState(null);
  const [name, setName] = useState("");
  const [active, setActive] = useState(true);
  const [phone, setPhone] = useState("");
  const [photo, setPhoto] = useState(null);
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const [move, setMove] = useState({ bp_id: "", team_leader_id: "", team_leader_reason: "" });
  const [moveErrors, setMoveErrors] = useState({});
  const [moving, setMoving] = useState(false);
  const [lastMove, setLastMove] = useState(null);

  function load() {
    api.get("/team-leaders").then((result) => setLeaders(result.data)).catch((error) => notify(error.message, "error"));
  }

  useEffect(() => {
    load();
  }, []);

  function openCreate() {
    setEditing("new");
    setName("");
    setActive(true);
    setPhone("");
    setPhoto(null);
    setErrors({});
  }

  function openEdit(leader) {
    setEditing(leader);
    setName(leader.name);
    setActive(leader.is_active !== false);
    setPhone(leader.phone || "");
    setPhoto(null);
    setErrors({});
  }

  async function save(event) {
    event.preventDefault();
    setSaving(true);
    setErrors({});
    try {
      const data = new FormData();
      data.append("name", name);
      data.append("is_active", String(active));
      data.append("phone", phone);
      if (photo) data.append("photo", photo);
      if (editing === "new") await api.form("/team-leaders", "POST", data);
      else await api.form(`/team-leaders/${editing.id}`, "PUT", data);
      notify(editing === "new" ? "Team leader added." : "Team leader updated.", "success");
      setEditing(null);
      load();
    } catch (error) {
      setErrors(error.errors || {});
      notify(error.message, "error");
    } finally {
      setSaving(false);
    }
  }

  async function remove(leader) {
    const accepted = await confirm({
      title: "Delete team leader",
      message: `Delete ${leader.name}? This is only allowed when nobody is assigned and the leader has no assignment history.`,
      confirmLabel: "Delete",
      danger: true,
    });
    if (!accepted) return;
    try {
      await api.delete(`/team-leaders/${leader.id}`);
      notify("Team leader deleted.", "success");
      load();
    } catch (error) {
      notify(error.message, "error");
    }
  }

  async function changeLeader(event) {
    event.preventDefault();
    setMoving(true);
    setMoveErrors({});
    setLastMove(null);
    try {
      const result = await api.post("/team-leaders/reassign", {
        bp_id: move.bp_id.trim(),
        team_leader_id: move.team_leader_id,
        team_leader_reason: move.team_leader_reason,
      });
      const employee = result.data;
      setLastMove(employee);
      notify(
        employee.reassigned === false
          ? `${employee.full_name} is already on that team.`
          : `${employee.full_name}'s team leader was changed and saved to Supabase.`,
        "success",
      );
      setMove({ bp_id: "", team_leader_id: "", team_leader_reason: "" });
      load();
    } catch (error) {
      setMoveErrors(error.errors || {});
      notify(error.message, "error");
    } finally {
      setMoving(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Team Leaders"
        subtitle="A team leader is not a department. Every employee needs an active team leader, and changing one requires a reason."
        actions={canManage ? <button type="button" className="btn btn-primary" onClick={openCreate}>Add team leader</button> : null}
      />
      <section className="panel">
        {leaders.length === 0 ? (
          <EmptyState icon="bi-person-badge" title="No team leaders yet" message="Add a team leader before assigning agents." action={<button type="button" className="btn btn-primary" onClick={openCreate}>Add team leader</button>} />
        ) : (
          <div className="table-responsive">
            <table className="table align-middle">
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Phone</th>
                  <th>Status</th>
                  <th>Employees</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {leaders.map((leader) => (
                  <tr key={leader.id}>
                    <td>
                      <div className="d-flex align-items-center gap-2">
                        {leader.photo_path ? <img className="avatar-photo" style={{ width: 36, height: 36 }} src={`/api/uploads/photos/${leader.photo_path}`} alt="" /> : null}
                        <span>{leader.name}</span>
                      </div>
                    </td>
                    <td>{leader.phone || "—"}</td>
                    <td>{leader.is_active === false ? "Inactive" : "Active"}</td>
                    <td>
                      <Link to={`/employees?team_leader_id=${leader.id}`}>{leader.employee_count ?? leader.agent_count}</Link>
                    </td>
                    <td className="text-end action-cell">
                      {canManage && <button type="button" className="btn btn-sm btn-light" onClick={() => openEdit(leader)}>Rename</button>}
                      {canManage && <button type="button" className="btn btn-sm btn-outline-danger" disabled={(leader.employee_count ?? leader.agent_count) > 0 || leader.history_count > 0} onClick={() => remove(leader)}>Delete</button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {canReassign && <section className="panel">
        <h2>Change an employee's team leader</h2>
        <p className="text-muted">Enter the employee BP ID (or HR ID). The new team leader and reason are saved to Supabase, including assignment history.</p>
        <form className="row align-items-end" onSubmit={changeLeader}>
          <div className="col-md-3">
            <Field label="BP ID" htmlFor="move-bp" error={moveErrors.bp_id}>
              <input
                id="move-bp"
                className="form-control"
                value={move.bp_id}
                onChange={(event) => setMove({ ...move, bp_id: event.target.value })}
                placeholder="e.g. 100054169"
                required
              />
            </Field>
          </div>
          <div className="col-md-3">
            <Field label="New team leader" htmlFor="move-leader" error={moveErrors.team_leader_id}>
              <select id="move-leader" className="form-select" value={move.team_leader_id} onChange={(event) => setMove({ ...move, team_leader_id: event.target.value })} required>
                <option value="">Select a team leader</option>
                {leaders.filter((leader) => leader.is_active !== false).map((leader) => <option key={leader.id} value={leader.id}>{leader.name}</option>)}
              </select>
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="Reason" htmlFor="move-reason" error={moveErrors.team_leader_reason}>
              <input id="move-reason" className="form-control" value={move.team_leader_reason} onChange={(event) => setMove({ ...move, team_leader_reason: event.target.value })} required />
            </Field>
          </div>
          <div className="col-md-2">
            <button className="btn btn-primary mb-3" disabled={moving}>{moving ? "Saving..." : "Change"}</button>
          </div>
        </form>
        {lastMove && (
          <p className="mb-0 mt-2">
            Saved: <strong>{lastMove.full_name}</strong>
            {lastMove.employee_code ? ` · ${lastMove.employee_code}` : ""}
            {lastMove.bp_id ? ` · BP ${lastMove.bp_id}` : ""}
            {" · "}
            {lastMove.team_leader_name || "Unassigned"}
          </p>
        )}
      </section>}
      <Modal open={Boolean(editing)} title={editing === "new" ? "Add team leader" : "Rename team leader"} onClose={() => setEditing(null)} footer={<><button type="button" className="btn btn-light" onClick={() => setEditing(null)}>Cancel</button><button form="leader-form" className="btn btn-primary" disabled={saving}>{saving ? "Saving..." : "Save"}</button></>}>
        <form id="leader-form" onSubmit={save}>
          <Field label="Name" htmlFor="leader-name" error={errors.name}>
            <input id="leader-name" className="form-control" value={name} onChange={(event) => setName(event.target.value)} required />
          </Field>
          <Field label="Phone number" htmlFor="leader-phone" error={errors.phone}>
            <input id="leader-phone" type="tel" className="form-control" value={phone} onChange={(event) => setPhone(event.target.value)} placeholder="+20..." required />
          </Field>
          <Field label="Profile photo" htmlFor="leader-photo" error={errors.photo}>
            <input id="leader-photo" type="file" accept="image/png,image/jpeg,image/webp" className="form-control" onChange={(event) => setPhoto(event.target.files?.[0] || null)} required={editing === "new"} />
          </Field>
          <div className="form-check mt-3">
            <input id="leader-active" className="form-check-input" type="checkbox" checked={active} onChange={(event) => setActive(event.target.checked)} />
            <label className="form-check-label" htmlFor="leader-active">Active and available for new assignments</label>
          </div>
        </form>
      </Modal>
    </>
  );
}
