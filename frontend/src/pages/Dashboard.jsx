import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import BalanceCard from "../components/BalanceCard";
import EmptyState from "../components/EmptyState";
import PersonMark from "../components/PersonMark";
import PageHeader from "../components/PageHeader";
import StatusBadge from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import { formatDate, formatDateTime, formatHours, formatMoney, formatMinutes, label } from "../services/format";

const TODAY_LABELS = {
  working: "Working",
  working_late: "Working · late",
  late: "Late",
  absent: "Absent",
  on_leave: "On leave",
};

function formatPercent(value) {
  if (value === null || value === undefined) return "—";
  const text = Number(value).toFixed(1).replace(/\.0$/, "");
  return `${text}%`;
}

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

export default function Dashboard() {
  const { user, settings } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [paymentBusy, setPaymentBusy] = useState("");

  function reload() {
    return api.get("/dashboard").then((result) => setData(result.data)).catch((err) => setError(err.message));
  }

  useEffect(() => {
    reload();
  }, []);

  useEffect(() => {
    if (!data || data.scope !== "personal" || !data.can_check_out) return undefined;
    const timer = setInterval(() => {
      reload().catch(() => {});
    }, 30000);
    return () => clearInterval(timer);
  }, [data?.scope, data?.can_check_out]);

  async function signPayment(item, paymentStatus) {
    setPaymentBusy(item.id);
    setError("");
    try {
      await api.post(`/payroll/${item.id}/payment-status`, { payment_status: paymentStatus });
      await reload();
    } catch (err) {
      setError(err.message);
    } finally {
      setPaymentBusy("");
    }
  }

  if (error) return <div className="alert alert-danger">{error}</div>;
  if (!data) return <div className="panel">Loading dashboard...</div>;
  if (data.scope === "personal") return <PersonalDashboard data={data} settings={settings} />;

  const maxAttendance = Math.max(
    ...data.attendance_overview.map((day) => day.present + day.late + day.half_day + day.absent),
    1,
  );
  const maxDepartment = Math.max(...data.department_distribution.map((item) => item.count), 1);
  const leaderRows = data.team_leader_distribution || [];
  const maxLeader = Math.max(...leaderRows.map((item) => item.count), 1);
  const paymentBoard = data.payment_board || [];

  return (
    <>
      <PageHeader
        title="Dashboard"
        subtitle={`Welcome back, ${user.username}. Figures come from the current database.`}
        actions={
          <>
            {(user.role === "super_admin" || user.role === "hr_admin") && (
              <Link className="btn btn-primary" to="/payroll">Payroll</Link>
            )}
            <Link className="btn btn-light" to="/employees/new">
              Add employee
            </Link>
            <Link className="btn btn-light" to="/leaves">
              Review leave
            </Link>
          </>
        }
      />
      <section className="stat-grid">
        <Stat
          icon="bi-percent"
          label="Attendance today"
          value={formatPercent(data.attendance_percentage)}
          hint={data.attendance_expected ? `${data.attendance_attended} of ${data.attendance_expected} due in` : "No shift has started"}
        />
        <Stat icon="bi-alarm" label="Late today" value={data.late_today} />
        <Stat icon="bi-person-workspace" label="Working now" value={data.working_now} />
        <Stat
          icon="bi-stopwatch"
          label="Compensation due"
          value={formatMinutes(data.compensation_board?.total_compensation_minutes || 0)}
          hint={`${data.compensation_board?.due_count || 0} people still owe time`}
        />
        <Stat icon="bi-calendar-x" label="Absent today" value={data.absent_today} />
        <Stat icon="bi-airplane" label="On leave" value={data.on_leave_today} />
        <Stat icon="bi-hourglass-bottom" label="Overtime this month" value={formatHours(data.overtime_hours)} />
        <Stat icon="bi-cash-stack" label="Payroll this month" value={formatMoney(data.monthly_payroll, settings.currency)} />
        <Stat icon="bi-people" label="Total employees" value={data.total_employees} />
        <Stat icon="bi-hourglass-split" label="Pending leave" value={data.pending_leaves} />
        <Stat icon="bi-wallet2" label="Payments pending" value={data.pending_payments || 0} hint="Mark as paid below when the transfer is done" />
        <Stat icon="bi-check2-circle" label="Payments paid" value={data.paid_payments || 0} hint="Shown as Paid on employee dashboards" />
      </section>

      <section className="panel">
        <div className="panel-heading">
          <h2>Payment sign-off</h2>
          <span>Mark payroll as paid when the transfer is done. Employees see Paid on their dashboard.</span>
        </div>
        {paymentBoard.length === 0 ? (
          <EmptyState icon="bi-wallet2" title="No approved payroll yet" message="After a payroll calculation is approved, mark it paid here when the payment is done." />
        ) : (
          <div className="table-responsive">
            <table className="table align-middle">
              <thead>
                <tr>
                  <th>Employee</th>
                  <th>Period</th>
                  <th>Net</th>
                  <th>Payroll status</th>
                  <th>Payment status</th>
                  <th>Admin sign-off</th>
                </tr>
              </thead>
              <tbody>
                {paymentBoard.map((item) => {
                  const isPaid = item.payment_status === "paid" || item.lifecycle_status === "paid";
                  const canMarkPaid = Boolean(item.can_mark_paid);
                  return (
                    <tr key={item.id}>
                      <td>
                        {item.employee_name}
                        <br /><small>{item.employee_code}</small>
                      </td>
                      <td>{MONTHS[(item.month || 1) - 1]} {item.year}</td>
                      <td>{formatMoney(item.net_salary, settings.currency)}</td>
                      <td><StatusBadge value={item.lifecycle_status} /></td>
                      <td>
                        <span className={`badge text-bg-${isPaid ? "success" : "warning"}`}>
                          {isPaid ? (item.payment_date ? `Paid · ${formatDate(item.payment_date)}` : "Paid") : "Pending"}
                        </span>
                        {!isPaid && item.blocked_reason ? (
                          <>
                            <br />
                            <small className="text-secondary">{item.blocked_reason}</small>
                          </>
                        ) : null}
                      </td>
                      <td className="text-nowrap">
                        <button
                          type="button"
                          className="btn btn-sm btn-outline-warning me-1"
                          disabled={paymentBusy === item.id || !isPaid}
                          title={isPaid ? "Return this payment to pending" : "Only a paid payroll can be returned to pending"}
                          onClick={() => signPayment(item, "pending")}
                        >
                          Mark pending
                        </button>
                        <button
                          type="button"
                          className="btn btn-sm btn-success"
                          disabled={paymentBusy === item.id || isPaid || !canMarkPaid}
                          title={isPaid ? "Already paid" : (canMarkPaid ? "Mark as paid" : (item.blocked_reason || "Not ready to mark paid"))}
                          onClick={() => signPayment(item, "paid")}
                        >
                          {paymentBusy === item.id ? "Saving…" : "Mark as paid"}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <section className="panel">
        <div className="panel-heading">
          <h2>Today · compensation by employee</h2>
          <Link to="/attendance">Attendance</Link>
        </div>
        <p className="form-text">Extra time after shift end pays compensation first. Leftover minutes become morning or night overtime.</p>
        {(() => {
          const rows = (data.compensation_board?.employees || data.today_roster || []).filter(
            (person) => person.checked_in || person.state || (person.compensation_minutes || person.balance?.remaining_compensation_minutes || 0) > 0,
          );
          if (rows.length === 0) {
            return <EmptyState icon="bi-check2-circle" title="Nothing to flag" message="Checked-in people and compensation balances appear here." />;
          }
          return (
            <div className="table-responsive">
              <table className="table align-middle">
                <thead>
                  <tr>
                    <th>Employee</th>
                    <th>Status</th>
                    <th>Compensation due</th>
                    <th>Covered by OT</th>
                    <th>Morning OT</th>
                    <th>Night OT</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((person) => {
                    const balance = person.balance || {};
                    return (
                      <tr key={person.employee_id}>
                        <td>
                          <Link to={`/employees/${person.employee_id}`}>{person.employee_name}</Link>
                          <br /><small>{person.employee_code}</small>
                        </td>
                        <td>{TODAY_LABELS[person.state] || label(person.state || person.status) || (person.checked_in ? "Checked in" : "—")}</td>
                        <td>{formatMinutes(person.compensation_minutes || balance.remaining_compensation_minutes || 0)}</td>
                        <td>{formatMinutes(balance.compensation_applied_minutes || 0)}</td>
                        <td>{formatMinutes(person.morning_overtime_minutes || balance.morning_overtime_minutes || 0)}</td>
                        <td>{formatMinutes(person.night_overtime_minutes || balance.night_overtime_minutes || 0)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          );
        })()}
      </section>
      <div className="split-grid">
        <section className="panel">
          <div className="panel-heading">
            <h2>Attendance overview</h2>
            <span>Last 7 days</span>
          </div>
          <div className="bar-chart">
            {data.attendance_overview.map((day) => {
              const attended = day.present + day.late + day.half_day;
              return (
                <div key={day.date} className="bar-column">
                  <div className="bar-track">
                    <span style={{ height: `${(attended / maxAttendance) * 100}%` }} title={`${attended} in`} />
                  </div>
                  <small>{formatDate(day.date).replace(/,.*/, "")}</small>
                </div>
              );
            })}
          </div>
          <div className="table-responsive">
            <table className="table align-middle">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Present</th>
                  <th>Late</th>
                  <th>Half day</th>
                  <th>On leave</th>
                  <th>Absent</th>
                </tr>
              </thead>
              <tbody>
                {data.attendance_overview.map((day) => (
                  <tr key={day.date}>
                    <td>{formatDate(day.date)}</td>
                    <td>{day.present}</td>
                    <td>{day.late}</td>
                    <td>{day.half_day}</td>
                    <td>{day.on_leave}</td>
                    <td>{day.absent}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
        <section className="panel">
          <div className="panel-heading">
            <h2>Employee distribution</h2>
          </div>
          {data.department_distribution.length === 0 ? (
            <EmptyState icon="bi-diagram-3" title="No departments yet" message="Create a department and assign employees to see the distribution." />
          ) : (
            data.department_distribution.map((item) => (
              <div key={item.department} className="dist-row">
                <div>
                  <strong>{item.department}</strong>
                  <span>{item.count}</span>
                </div>
                <div className="dist-track">
                  <span style={{ width: `${(item.count / maxDepartment) * 100}%` }} />
                </div>
              </div>
            ))
          )}
        </section>
        <section className="panel">
          <div className="panel-heading">
            <h2>Team leaders</h2>
          </div>
          {leaderRows.length === 0 ? (
            <EmptyState icon="bi-person-badge" title="No team leaders yet" message="Add a team leader and assign employees to see the counts." />
          ) : (
            leaderRows.map((item) => (
              <div key={item.team_leader} className="dist-row">
                <div>
                  <strong>{item.team_leader}</strong>
                  <span>{item.count}</span>
                </div>
                <div className="dist-track">
                  <span style={{ width: `${(item.count / maxLeader) * 100}%` }} />
                </div>
              </div>
            ))
          )}
        </section>
      </div>
      <div className="split-grid">
        <section className="panel">
          <div className="panel-heading">
            <h2>Recent employees</h2>
            <Link to="/employees">View all</Link>
          </div>
          {data.recent_employees.length === 0 ? (
            <EmptyState icon="bi-people" title="No employees yet" message="Add the first employee record to start the directory." />
          ) : (
            <div className="table-responsive">
              <table className="table align-middle">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Name</th>
                    <th>Title</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {data.recent_employees.map((employee) => (
                    <tr key={employee.id}>
                      <td>{employee.employee_code}</td>
                      <td>
                        <Link to={`/employees/${employee.id}`}>{employee.full_name}</Link>
                      </td>
                      <td>{employee.job_title}</td>
                      <td>
                        <StatusBadge value={employee.employment_status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
        <ActivityTable rows={data.recent_activities} />
      </div>
    </>
  );
}

function PersonalDashboard({ data, settings }) {
  const slip = data.latest_payslip;
  const period = slip ? `${MONTHS[(slip.month || 1) - 1]} ${slip.year}` : null;
  return (
    <>
      <PageHeader
        title="My dashboard"
        subtitle={data.linked && data.employee ? data.employee.full_name : "Your account is not linked to an employee record yet."}
        actions={
          <>
            <Link className="btn btn-primary" to="/payroll">
              My payslip
            </Link>
            <Link className="btn btn-light" to="/attendance">
              Attendance
            </Link>
            <Link className="btn btn-light" to="/leaves">
              Request leave
            </Link>
          </>
        }
      />
      {!data.linked && (
        <div className="alert alert-warning">Ask a Super Admin to link this account to your employee record.</div>
      )}
      <section className="stat-grid">
        <Stat icon="bi-clock" label="Today" value={data.today_attendance ? label(data.today_attendance.status) : data.on_leave_today ? "On leave" : "Not checked in"} />
        <Stat
          icon="bi-stopwatch"
          label="Compensation due"
          value={formatMinutes(data.compensation_minutes || data.balance?.remaining_compensation_minutes || 0)}
          hint={data.balance?.open ? "Live · overtime clears this first" : "After check-out"}
        />
        <Stat icon="bi-hourglass-split" label="Pending requests" value={data.pending_leaves} />
        <Stat icon="bi-calendar2-check" label="Approved leave days" value={data.approved_leave_days} />
        <Stat icon="bi-airplane" label="Upcoming leave" value={data.upcoming_leave ? formatDate(data.upcoming_leave.start_date) : "None"} />
        <Stat
          icon="bi-file-earmark-text"
          label="Payroll status"
          value={data.payroll_status ? label(data.payroll_status) : "None yet"}
          hint={period ? `${period} · read only` : "Visible after payroll is approved"}
        />
        <Stat
          icon="bi-wallet2"
          label="Payment status"
          value={
            data.payment_status === "paid" || data.payroll_status === "paid"
              ? (slip?.payment_date ? `Paid · ${formatDate(slip.payment_date)}` : "Paid")
              : data.payment_status === "pending"
                ? "Pending"
                : "None yet"
          }
          hint={
            slip
              ? (
                data.payment_status === "paid" || data.payroll_status === "paid"
                  ? `Net ${formatMoney(slip.net_salary, settings?.currency || "EGP")} · signed by HR`
                  : `Net ${formatMoney(slip.net_salary, settings?.currency || "EGP")} · awaiting HR Mark as paid`
              )
              : "HR marks payment after the transfer is done"
          }
        />
      </section>
      {data.linked && (
        <section className="panel">
          <div className="panel-heading">
            <h2>Today · compensation & overtime</h2>
          </div>
          <BalanceCard balance={data.balance} checkedIn={Boolean(data.today_attendance)} />
          <p className="form-text mt-2 mb-0">
            Extra time after the shift end pays compensation first. When that is finished, remaining minutes become morning or night overtime.
          </p>
        </section>
      )}
      <ActivityTable rows={data.recent_activities} />
    </>
  );
}

function Stat({ icon, label: caption, value, hint }) {
  return (
    <article className="stat-card">
      <div>
        <span className="stat-label">{caption}</span>
        <strong className="stat-value">{value}</strong>
        {hint && <small className="stat-hint">{hint}</small>}
      </div>
      <span className="stat-icon">
        <i className={`bi ${icon}`} aria-hidden="true" />
      </span>
    </article>
  );
}

function ActivityTable({ rows }) {
  return (
    <section className="panel">
      <div className="panel-heading">
        <h2>Recent activity</h2>
      </div>
      {rows.length === 0 ? (
        <EmptyState icon="bi-activity" title="No activity yet" message="Changes to employees, attendance, leave, and payroll will appear here." />
      ) : (
        <div className="table-responsive">
          <table className="table align-middle">
            <thead>
              <tr>
                <th>When</th>
                <th>User</th>
                <th>Details</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row) => (
                <tr key={row.id}>
                  <td>{formatDateTime(row.created_at)}</td>
                  <td><PersonMark name={row.user_name || "System"} photo={row.user_photo_path} updated={row.user_photo_updated_at} /></td>
                  <td>{row.details}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
