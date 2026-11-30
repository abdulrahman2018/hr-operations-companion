import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import EmptyState from "../components/EmptyState";
import Field from "../components/Field";
import PageHeader from "../components/PageHeader";
import { useToast } from "../context/ToastContext";
import { api } from "../services/api";

const SENIOR_LEVELS = ["director", "manager", "supervisor"];

function emptyDraft() {
  return { full_name: "", bp_id: "" };
}

function PersonCard({ person, highlight, onEdit, onClear, clearing }) {
  const title = person.job_title || person.level;
  const code = person.external_ref || person.employee_code;
  return (
    <div className={`org-person ${highlight ? "is-focus" : ""}`}>
      <div className="org-person-mark">{(person.full_name || "?").slice(0, 1).toUpperCase()}</div>
      <div>
        <strong>{person.full_name}</strong>
        <span>{title}</span>
        {code ? <span className="org-person-meta">BP / HR ID · {code}</span> : null}
        {person.department_name ? <span className="org-person-meta">{person.department_name}</span> : null}
      </div>
      <div className="org-person-actions">
        {onEdit ? (
          <button type="button" className="btn btn-sm btn-light" onClick={onEdit}>Edit</button>
        ) : null}
        {onClear ? (
          <button type="button" className="btn btn-sm btn-light" disabled={clearing} onClick={onClear}>Clear</button>
        ) : null}
        {person.id && !person.is_selected_leader && !onEdit ? (
          <Link className="btn btn-sm btn-light" to={`/employees/${person.id}`}>Open</Link>
        ) : null}
      </div>
    </div>
  );
}

function SeniorEditor({ label, draft, errors, saving, onChange, onSave, onCancel }) {
  return (
    <form
      className="org-inline-form"
      onSubmit={(event) => {
        event.preventDefault();
        onSave();
      }}
    >
      <Field label={`${label} name`} htmlFor={`inline-${label}-name`} error={errors.name}>
        <input
          id={`inline-${label}-name`}
          className="form-control"
          value={draft.full_name}
          onChange={(event) => onChange("full_name", event.target.value)}
          placeholder={`Enter ${label.toLowerCase()} name`}
          autoFocus
          required
        />
      </Field>
      <Field label="BP / HR ID (optional)" htmlFor={`inline-${label}-bp`} error={errors.bp}>
        <input
          id={`inline-${label}-bp`}
          className="form-control"
          value={draft.bp_id}
          onChange={(event) => onChange("bp_id", event.target.value)}
          placeholder="Optional employee BP ID"
        />
      </Field>
      <div className="org-inline-actions">
        <button type="button" className="btn btn-light" disabled={saving} onClick={onCancel}>Cancel</button>
        <button type="submit" className="btn btn-primary" disabled={saving}>
          {saving ? "Saving…" : `Save ${label.toLowerCase()}`}
        </button>
      </div>
    </form>
  );
}

export default function OrgChain() {
  const { notify } = useToast();
  const [leaders, setLeaders] = useState([]);
  const [leaderId, setLeaderId] = useState("");
  const [view, setView] = useState(null);
  const [loading, setLoading] = useState(false);
  const [editingLevel, setEditingLevel] = useState(null);
  const [draft, setDraft] = useState(emptyDraft());
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);

  function loadChain(id) {
    if (!id) {
      setView(null);
      setEditingLevel(null);
      return Promise.resolve();
    }
    setLoading(true);
    return api.get(`/team-leaders/${id}/org-chain`)
      .then((result) => {
        setView(result.data);
        setEditingLevel(null);
        setErrors({});
      })
      .catch((error) => {
        setView(null);
        notify(error.message, "error");
      })
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    api.get("/team-leaders")
      .then((result) => {
        const rows = result.data || [];
        setLeaders(rows);
        if (rows.length) setLeaderId(String(rows[0].id));
      })
      .catch((error) => notify(error.message, "error"));
  }, []);

  useEffect(() => {
    loadChain(leaderId);
  }, [leaderId]);

  function startAdd(level, label) {
    const current = view?.assignments?.[level];
    setEditingLevel(level);
    setDraft({
      full_name: current?.full_name || "",
      bp_id: current?.external_ref || current?.employee_code || "",
    });
    setErrors({});
  }

  async function saveLevel(level, label) {
    if (!leaderId) return;
    const name = draft.full_name.trim();
    const bp = draft.bp_id.trim();
    if (!name && !bp) {
      setErrors({ name: `Enter the ${label.toLowerCase()} name.` });
      return;
    }
    setSaving(true);
    setErrors({});
    try {
      const result = await api.put(`/team-leaders/${leaderId}/org-chain`, {
        [level]: { full_name: name, bp_id: bp },
      });
      setView(result.data);
      setEditingLevel(null);
      setDraft(emptyDraft());
      notify(`${label} saved.`, "success");
    } catch (error) {
      setErrors({
        name: error.errors?.[`${level}_name`] || error.errors?.[level],
        bp: error.errors?.[`${level}_bp_id`],
      });
      notify(error.message, "error");
    } finally {
      setSaving(false);
    }
  }

  async function clearLevel(level, label) {
    if (!leaderId) return;
    setSaving(true);
    setErrors({});
    try {
      const result = await api.put(`/team-leaders/${leaderId}/org-chain`, {
        [level]: { clear: true },
      });
      setView(result.data);
      if (editingLevel === level) {
        setEditingLevel(null);
        setDraft(emptyDraft());
      }
      notify(`${label} removed.`, "success");
    } catch (error) {
      notify(error.message, "error");
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <PageHeader
        title="Team structure"
        subtitle="As Super Admin, choose a team leader and add Director, Manager, and Supervisor on each level. Saved in Supabase."
      />

      <section className="panel">
        <Field label="Team leader" htmlFor="org-leader">
          <select
            id="org-leader"
            className="form-select"
            value={leaderId}
            onChange={(event) => setLeaderId(event.target.value)}
          >
            <option value="">Select a team leader</option>
            {leaders.map((leader) => (
              <option key={leader.id} value={leader.id}>
                {leader.name} ({leader.employee_count ?? leader.agent_count ?? 0})
              </option>
            ))}
          </select>
        </Field>
      </section>

      {!leaderId ? (
        <EmptyState title="Choose a team leader" message="Pick a team leader above to open their team and reporting chain." />
      ) : loading ? (
        <section className="panel"><p>Loading team structure…</p></section>
      ) : !view ? (
        <EmptyState title="No structure found" message="This team leader could not be loaded." />
      ) : (
        <div className="org-layout">
          <section className="panel org-chain-panel">
            <div className="panel-heading">
              <h2>Reporting chain</h2>
              <span>Add Director, Manager, Supervisor here</span>
            </div>
            <div className="org-chain">
              {view.chain.map((level, index) => {
                const editable = SENIOR_LEVELS.includes(level.level);
                const isEditing = editingLevel === level.level;
                return (
                  <div key={level.level} className="org-level">
                    {index > 0 ? <div className="org-connector" aria-hidden="true" /> : null}
                    <div className={`org-level-card level-${level.level}`}>
                      <div className="org-level-head">
                        <div className="org-level-label">{level.label}</div>
                        {editable && !isEditing ? (
                          <button
                            type="button"
                            className="btn btn-sm btn-primary"
                            onClick={() => startAdd(level.level, level.label)}
                          >
                            {level.people.length ? `Edit ${level.label.toLowerCase()}` : `Add ${level.label.toLowerCase()}`}
                          </button>
                        ) : null}
                      </div>

                      {isEditing ? (
                        <SeniorEditor
                          label={level.label}
                          draft={draft}
                          errors={errors}
                          saving={saving}
                          onChange={(field, value) => setDraft((current) => ({ ...current, [field]: value }))}
                          onSave={() => saveLevel(level.level, level.label)}
                          onCancel={() => {
                            setEditingLevel(null);
                            setDraft(emptyDraft());
                            setErrors({});
                          }}
                        />
                      ) : level.people.length === 0 ? (
                        <div className="org-empty-block">
                          <p className="org-empty">Not assigned in this chain</p>
                          {editable ? (
                            <button
                              type="button"
                              className="btn btn-primary"
                              onClick={() => startAdd(level.level, level.label)}
                            >
                              Add {level.label.toLowerCase()}
                            </button>
                          ) : null}
                        </div>
                      ) : (
                        <div className="org-people">
                          {level.people.map((person) => (
                            <PersonCard
                              key={`${level.level}-${person.id || person.full_name}`}
                              person={person}
                              highlight={Boolean(person.is_selected_leader)}
                              onEdit={editable ? () => startAdd(level.level, level.label) : null}
                              onClear={editable ? () => clearLevel(level.level, level.label) : null}
                              clearing={saving}
                            />
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </section>

          <section className="panel">
            <div className="panel-heading">
              <h2>{view.team_leader.name}'s team</h2>
              <span>{view.team.length} people</span>
            </div>
            {view.team.length === 0 ? (
              <EmptyState title="No team members" message="Nobody is assigned to this team leader yet." />
            ) : (
              <div className="table-responsive">
                <table className="table align-middle">
                  <thead>
                    <tr>
                      <th>Name</th>
                      <th>Job title</th>
                      <th>BP / HR ID</th>
                      <th>Department</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {view.team.map((person) => (
                      <tr key={person.id}>
                        <td>{person.full_name}</td>
                        <td>{person.job_title || "Agent"}</td>
                        <td>{person.external_ref || person.employee_code || "—"}</td>
                        <td>{person.department_name || "—"}</td>
                        <td className="text-end">
                          <Link className="btn btn-sm btn-light" to={`/employees/${person.id}`}>Open</Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </div>
      )}
    </>
  );
}
