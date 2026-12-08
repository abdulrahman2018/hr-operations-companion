import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import BalanceCard from "../components/BalanceCard";
import EmptyState from "../components/EmptyState";
import Modal from "../components/Modal";
import PersonMark from "../components/PersonMark";
import PageHeader from "../components/PageHeader";
import StatusBadge from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import useRealtimeRefresh from "../hooks/useRealtimeRefresh";
import { api } from "../services/api";
import { formatDate, formatDateTime, formatHours, formatMoney, formatMinutes, label } from "../services/format";

const TODAY_LABELS = {
  working: "Working",
  working_late: "Working · late",
  late: "Late",
  absent: "Absent",
  on_leave: "On leave",
};

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

const LIVE_TABLES = ["dashboard_refresh_signals"];

function friendlyDashboardError(message) {
  const text = String(message || "").trim();
  if (!text || /^request failed\.?$/i.test(text)) {
    return "The dashboard could not refresh just now. Your last figures stay on screen.";
  }
  return text;
}

function formatPercent(value) {
  if (value === null || value === undefined) return "—";
  const text = Number(value).toFixed(1).replace(/\.0$/, "");
  return `${text}%`;
}

function buildStatSummaries(data, settings) {
  const currency = settings?.currency || "EGP";
  const overview = data.attendance_overview || [];
  const todayOverview = overview[overview.length - 1] || {};
  return {
    attendance_today: {
      title: "Attendance today",
      value: formatPercent(data.attendance_percentage),
      summary: data.attendance_expected
        ? `${data.attendance_attended} of ${data.attendance_expected} people due in have checked in so far.`
        : "No one is due in yet for today’s shifts, or shifts have not started.",
      where: "Open Attendance from the left menu to see who checked in, who is late, and who is still missing.",
      link: "/attendance",
      linkLabel: "Go to Attendance",
    },
    late_today: {
      title: "Late today",
      value: data.late_today,
      summary: data.late_today
        ? `${data.late_today} people arrived after their shift start today.`
        : "Nobody is marked late for today yet.",
      where: "Open Attendance and filter or scan today’s list for late punches.",
      link: "/attendance",
      linkLabel: "Go to Attendance",
    },
    working_now: {
      title: "Working now",
      value: data.working_now,
      summary: data.working_now
        ? `${data.working_now} people are currently checked in and have not checked out.`
        : "No open check-ins right now.",
      where: "Open Attendance for live punches, or stay on this dashboard for today’s compensation board.",
      link: "/attendance",
      linkLabel: "Go to Attendance",
    },
    compensation_due: {
      title: "Compensation due",
      value: formatMinutes(data.compensation_board?.total_compensation_minutes || 0),
      summary: `${data.compensation_board?.due_count || 0} people still owe compensation time from late arrivals or early leave.`,
      where: "Scroll down on this Dashboard to “Today · compensation by employee”, or open Attendance for the full day view.",
      link: "/attendance",
      linkLabel: "Go to Attendance",
    },
    absent_today: {
      title: "Absent today",
      value: data.absent_today,
      summary: data.absent_today
        ? `${data.absent_today} people were due in today and have not checked in (and are not on approved leave).`
        : "No absences flagged for today.",
      where: "Open Attendance to confirm missing punches and mark corrections if needed.",
      link: "/attendance",
      linkLabel: "Go to Attendance",
    },
    on_leave: {
      title: "On leave",
      value: data.on_leave_today,
      summary: data.on_leave_today
        ? `${data.on_leave_today} people are on approved leave today.`
        : "Nobody is on approved leave today.",
      where: "Open Leave to see the calendar and the full leave list.",
      link: "/leaves",
      linkLabel: "Go to Leave",
    },
    overtime_month: {
      title: "Overtime this month",
      value: formatHours(data.overtime_hours),
      summary: `Total overtime recorded in attendance for ${MONTHS[(Number(String(data.payroll_month || "").split("-")[1]) || todayMonth()) - 1]} so far.`,
      where: "Open Attendance for daily overtime minutes, and Payroll when overtime is paid in a payslip.",
      link: "/attendance",
      linkLabel: "Go to Attendance",
    },
    payroll_month: {
      title: "Payroll this month",
      value: formatMoney(data.monthly_payroll, currency),
      summary: `Combined net pay already calculated for ${data.payroll_month || "this month"} in Payroll.`,
      where: "Open Payroll from the left menu for each person’s payslip and approval status.",
      link: "/payroll",
      linkLabel: "Go to Payroll",
    },
    total_employees: {
      title: "Total employees",
      value: data.total_employees,
      summary: `${data.active_employees || 0} active and ${(data.inactive_employees ?? Math.max((data.total_employees || 0) - (data.active_employees || 0), 0))} inactive in the shared directory.`,
      where: "Open Employees from the left menu for the full directory, search, and profiles.",
      link: "/employees",
      linkLabel: "Go to Employees",
    },
    pending_leave: {
      title: "Pending leave",
      value: data.pending_leaves,
      summary: data.pending_leaves
        ? `${data.pending_leaves} leave request${data.pending_leaves === 1 ? "" : "s"} waiting for a decision.`
        : "No leave requests are waiting for review.",
      where: "Open Leave from the left menu and review the pending requests at the top of the list.",
      link: "/leaves",
      linkLabel: "Go to Leave",
    },
    payments_pending: {
      title: "Payments pending",
      value: data.pending_payments || 0,
      summary: data.pending_payments
        ? `${data.pending_payments} approved payroll row${data.pending_payments === 1 ? "" : "s"} still waiting for “Mark as paid”.`
        : "No payments are waiting for sign-off.",
      where: "Use Payment sign-off on this Dashboard, or open Payroll and mark each transfer as paid when it is done.",
      link: "/payroll",
      linkLabel: "Go to Payroll",
    },
    payments_paid: {
      title: "Payments paid",
      value: data.paid_payments || 0,
      summary: data.paid_payments
        ? `${data.paid_payments} payroll row${data.paid_payments === 1 ? "" : "s"} already marked paid. Employees see Paid on their own dashboard.`
        : "No payroll rows are marked paid yet.",
      where: "Open Payroll to print or download paid payslips.",
      link: "/payroll",
      linkLabel: "Go to Payroll",
    },
    attendance_overview: {
      title: "Attendance overview",
      value: "Last 7 days",
      summary: [
        `Today: ${todayOverview.present || 0} present, ${todayOverview.late || 0} late, ${todayOverview.half_day || 0} half day, ${todayOverview.on_leave || 0} on leave, ${todayOverview.absent || 0} absent.`,
        "The chart and table below update when people check in, take leave, or are marked absent.",
      ].join(" "),
      where: "Stay on this Dashboard for the 7-day overview, or open Attendance for day-by-day detail.",
      link: "/attendance",
      linkLabel: "Go to Attendance",
    },
  };
}

function todayMonth() {
  return new Date().getMonth() + 1;
}

export default function Dashboard() {
  const { user, settings } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [paymentBusy, setPaymentBusy] = useState("");
  const [summary, setSummary] = useState(null);
  const [liveNote, setLiveNote] = useState("");

  const inflightRef = useRef(null);
  const debounceRef = useRef(null);

  const reload = useCallback((options = {}) => {
    const silent = Boolean(options.silent);
    if (inflightRef.current) {
      return inflightRef.current;
    }
    const request = api
      .get("/dashboard")
      .then((result) => {
        setData(result.data);
        setError("");
        setLiveNote(`Updated ${new Date().toLocaleTimeString()}`);
        return result.data;
      })
      .catch((err) => {
        // Background refresh must never flash errors for Super Admin / HR.
        if (!silent) setError(friendlyDashboardError(err.message));
        return null;
      })
      .finally(() => {
        inflightRef.current = null;
      });
    inflightRef.current = request;
    return request;
  }, []);

  const scheduleSilentReload = useCallback(() => {
    if (debounceRef.current) window.clearTimeout(debounceRef.current);
    debounceRef.current = window.setTimeout(() => {
      debounceRef.current = null;
      reload({ silent: true });
    }, 800);
  }, [reload]);

  useEffect(() => {
    reload({ silent: false });
    return () => {
      if (debounceRef.current) window.clearTimeout(debounceRef.current);
    };
  }, [reload]);

  useEffect(() => {
    if (!data || data.scope !== "personal" || !data.can_check_out) return undefined;
    const timer = setInterval(() => {
      reload({ silent: true });
    }, 30000);
    return () => clearInterval(timer);
  }, [data?.scope, data?.can_check_out, reload]);

  useRealtimeRefresh(
    LIVE_TABLES,
    () => {
      scheduleSilentReload();
    },
    { enabled: Boolean(data && data.scope === "organization"), pollSeconds: 30 },
  );

  async function signPayment(item, paymentStatus) {
    setPaymentBusy(item.id);
    setError("");
    try {
      await api.post(`/payroll/${item.id}/payment-status`, { payment_status: paymentStatus });
      await reload({ silent: false });
    } catch (err) {
      setError(err.message);
    } finally {
      setPaymentBusy("");
    }
  }

  if (!data && error) return <div className="alert alert-danger">{error}</div>;
  if (!data) return <div className="panel">Loading dashboard...</div>;
  if (data.scope === "personal") return <PersonalDashboard data={data} settings={settings} />;

  const maxAttendance = Math.max(
    ...data.attendance_overview.map((day) => day.present + day.late + day.half_day + day.absent + (day.on_leave || 0)),
    1,
  );
  const maxDepartment = Math.max(...data.department_distribution.map((item) => item.count), 1);
  const leaderRows = data.team_leader_distribution || [];
  const maxLeader = Math.max(...leaderRows.map((item) => item.count), 1);
  const paymentBoard = data.payment_board || [];
  const summaries = buildStatSummaries(data, settings);

  return (
    <>
      <PageHeader
        title="Dashboard"
        subtitle={`Welcome back, ${user.username}. Figures refresh when HR, admins, or employees make changes.${liveNote ? ` · ${liveNote}` : ""}`}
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
      {error && !data.live ? <div className="alert alert-warning">{error}</div> : null}
      <section className="stat-grid">
        <Stat icon="bi-percent" label="Attendance today" value={formatPercent(data.attendance_percentage)} hint={data.attendance_expected ? `${data.attendance_attended} of ${data.attendance_expected} due in` : "No shift has started"} onOpen={() => setSummary(summaries.attendance_today)} />
        <Stat icon="bi-alarm" label="Late today" value={data.late_today} onOpen={() => setSummary(summaries.late_today)} />
        <Stat icon="bi-person-workspace" label="Working now" value={data.working_now} onOpen={() => setSummary(summaries.working_now)} />
        <Stat icon="bi-stopwatch" label="Compensation due" value={formatMinutes(data.compensation_board?.total_compensation_minutes || 0)} hint={`${data.compensation_board?.due_count || 0} people still owe time`} onOpen={() => setSummary(summaries.compensation_due)} />
        <Stat icon="bi-calendar-x" label="Absent today" value={data.absent_today} onOpen={() => setSummary(summaries.absent_today)} />
        <Stat icon="bi-airplane" label="On leave" value={data.on_leave_today} onOpen={() => setSummary(summaries.on_leave)} />
        <Stat icon="bi-hourglass-bottom" label="Overtime this month" value={formatHours(data.overtime_hours)} onOpen={() => setSummary(summaries.overtime_month)} />
        <Stat icon="bi-cash-stack" label="Payroll this month" value={formatMoney(data.monthly_payroll, settings.currency)} onOpen={() => setSummary(summaries.payroll_month)} />
        <Stat icon="bi-people" label="Total employees" value={data.total_employees} onOpen={() => setSummary(summaries.total_employees)} />
        <Stat icon="bi-hourglass-split" label="Pending leave" value={data.pending_leaves} onOpen={() => setSummary(summaries.pending_leave)} />
        <Stat icon="bi-wallet2" label="Payments pending" value={data.pending_payments || 0} hint="Mark as paid below when the transfer is done" onOpen={() => setSummary(summaries.payments_pending)} />
        <Stat icon="bi-check2-circle" label="Payments paid" value={data.paid_payments || 0} hint="Shown as Paid on employee dashboards" onOpen={() => setSummary(summaries.payments_paid)} />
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
        <section className="panel panel-clickable" role="button" tabIndex={0} onClick={() => setSummary(summaries.attendance_overview)} onKeyDown={(event) => { if (event.key === "Enter" || event.key === " ") setSummary(summaries.attendance_overview); }}>
          <div className="panel-heading">
            <h2>Attendance overview</h2>
            <span>Last 7 days · tap for summary</span>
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
                    <td>{day.on_leave || 0}</td>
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
        <ActivityFeed rows={data.recent_activities || []} onOpen={setSummary} />
      </div>

      <Modal
        open={Boolean(summary)}
        title={summary?.title || "Summary"}
        onClose={() => setSummary(null)}
        footer={
          summary?.link ? (
            <>
              <button type="button" className="btn btn-light" onClick={() => setSummary(null)}>Close</button>
              <Link className="btn btn-primary" to={summary.link} onClick={() => setSummary(null)}>
                {summary.linkLabel || "Open page"}
              </Link>
            </>
          ) : (
            <button type="button" className="btn btn-primary" onClick={() => setSummary(null)}>Close</button>
          )
        }
      >
        {summary ? (
          <div className="dashboard-summary">
            <p className="dashboard-summary-value">{summary.value}</p>
            <p>{summary.summary}</p>
            <p className="dashboard-summary-where">
              <strong>Where to see the full info:</strong> {summary.where}
            </p>
          </div>
        ) : null}
      </Modal>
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
      <ActivityFeed rows={data.recent_activities || []} />
    </>
  );
}

function Stat({ icon, label: caption, value, hint, onOpen }) {
  const clickable = typeof onOpen === "function";
  return (
    <article
      className={`stat-card${clickable ? " stat-card-clickable" : ""}`}
      role={clickable ? "button" : undefined}
      tabIndex={clickable ? 0 : undefined}
      onClick={clickable ? onOpen : undefined}
      onKeyDown={clickable ? (event) => {
        if (event.key === "Enter" || event.key === " ") {
          event.preventDefault();
          onOpen();
        }
      } : undefined}
    >
      <div>
        <span className="stat-label">{caption}</span>
        <strong className="stat-value">{value}</strong>
        {hint && <small className="stat-hint">{hint}</small>}
        {clickable ? <small className="stat-hint">Tap for summary</small> : null}
      </div>
      <span className="stat-icon">
        <i className={`bi ${icon}`} aria-hidden="true" />
      </span>
    </article>
  );
}

function activityAgeDays(row) {
  if (row?.age_days !== undefined && row?.age_days !== null && row?.age_days !== "") {
    const n = Number(row.age_days);
    if (!Number.isNaN(n)) return Math.max(0, Math.min(14, n));
  }
  const stamp = row?.created_at ? new Date(row.created_at) : null;
  if (!stamp || Number.isNaN(stamp.getTime())) return 0;
  const start = new Date();
  start.setHours(0, 0, 0, 0);
  const day = new Date(stamp);
  day.setHours(0, 0, 0, 0);
  return Math.max(0, Math.min(14, Math.round((start - day) / 86400000)));
}

function activityAgeTone(ageDays) {
  if (ageDays <= 0) return "today";
  if (ageDays <= 3) return "fresh";
  if (ageDays <= 7) return "mid";
  return "old";
}

function activityAgeLabel(ageDays) {
  if (ageDays <= 0) return "Today";
  if (ageDays === 1) return "1 day ago";
  return `${ageDays} days ago`;
}

function ActivityFeed({ rows, onOpen }) {
  const items = (rows || [])
    .map((row) => ({ ...row, age_days: activityAgeDays(row) }))
    .filter((row) => row.age_days <= 14)
    .sort((a, b) => String(b.created_at || "").localeCompare(String(a.created_at || "")));

  return (
    <section className="panel">
      <div className="panel-heading">
        <h2>Recent activity</h2>
        <span>Last 14 days · scroll</span>
      </div>
      {items.length === 0 ? (
        <EmptyState icon="bi-activity" title="No activity yet" message="Changes from the last 14 days appear here. Older items are removed automatically." />
      ) : (
        <div className="activity-scroll" aria-label="Recent activity list">
          <div className="activity-card-list">
            {items.map((row) => {
              const important = Boolean(row.important);
              const tone = activityAgeTone(row.age_days);
              return (
                <article
                  key={row.id}
                  className={`activity-card activity-card-${tone}${important ? " activity-card-important" : ""}`}
                  role={onOpen ? "button" : undefined}
                  tabIndex={onOpen ? 0 : undefined}
                  onClick={onOpen ? () => onOpen({
                    title: important ? "Important activity" : "Activity",
                    value: row.details,
                    summary: `${row.user_name || "System"} · ${activityAgeLabel(row.age_days)} · ${formatDateTime(row.created_at)}`,
                    where: row.where_to_look || "Open the matching page from the left menu for the full record.",
                    link: activityLink(row.entity_type),
                    linkLabel: "Open related page",
                  }) : undefined}
                >
                  <div className="activity-card-top">
                    <PersonMark name={row.user_name || "System"} photo={row.user_photo_path} updated={row.user_photo_updated_at} />
                    <span className={`activity-age-badge activity-age-${tone}`}>{activityAgeLabel(row.age_days)}</span>
                  </div>
                  <p className="activity-card-details">{row.details}</p>
                  <small className="text-secondary">{formatDateTime(row.created_at)}</small>
                  {important ? <span className="activity-important-badge">Important</span> : null}
                  {row.where_to_look ? <small className="activity-card-where">{row.where_to_look}</small> : null}
                </article>
              );
            })}
          </div>
        </div>
      )}
    </section>
  );
}

function activityLink(entityType) {
  const entity = String(entityType || "").toLowerCase();
  if (entity.includes("leave")) return "/leaves";
  if (entity.includes("payroll")) return "/payroll";
  if (entity.includes("attendance")) return "/attendance";
  if (entity.includes("schedule")) return "/schedules";
  if (entity.includes("team_leader")) return "/team-leaders";
  if (entity.includes("employee")) return "/employees";
  return "/";
}
