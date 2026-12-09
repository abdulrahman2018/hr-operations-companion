import { useEffect, useState } from "react";
import useRealtimeRefresh from "../hooks/useRealtimeRefresh";
import EmptyState from "../components/EmptyState";
import Field from "../components/Field";
import Modal from "../components/Modal";
import PageHeader from "../components/PageHeader";
import Pagination from "../components/Pagination";
import StatusBadge from "../components/StatusBadge";
import { useAuth } from "../context/AuthContext";
import { useConfirm } from "../context/ConfirmContext";
import { useToast } from "../context/ToastContext";
import { api, downloadCsv } from "../services/api";
import { formatMoney } from "../services/format";
import { downloadPayslipPdf } from "../services/payslipPdf";

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const FROZEN = new Set(["approved", "locked", "paid"]);

const FALLBACK_CATALOG = {
  increases: [
    ["housing", "Housing allowance", "Allowances"],
    ["transport", "Transportation allowance", "Allowances"],
    ["meal", "Meal allowance", "Allowances"],
    ["phone", "Phone allowance", "Allowances"],
    ["cost_of_living", "Cost of living allowance", "Allowances"],
    ["nature_of_work", "Nature of work allowance", "Allowances"],
    ["representation", "Representation allowance", "Allowances"],
    ["clothing", "Clothing allowance", "Allowances"],
    ["car", "Car allowance", "Allowances"],
    ["fuel", "Fuel allowance", "Allowances"],
    ["internet", "Internet allowance", "Allowances"],
    ["education", "Education allowance", "Allowances"],
    ["family", "Family allowance", "Allowances"],
    ["hazard", "Hazard allowance", "Allowances"],
    ["acting", "Acting allowance", "Allowances"],
    ["language", "Language premium", "Allowances"],
    ["technical", "Technical allowance", "Allowances"],
    ["overtime", "Overtime", "Time and shifts"],
    ["in_lieu", "In lieu of double pay", "Time and shifts"],
    ["weekend", "Weekend work", "Time and shifts"],
    ["holiday", "Public holiday pay", "Time and shifts"],
    ["rest_day", "Rest day pay", "Time and shifts"],
    ["shift", "Shift allowance", "Time and shifts"],
    ["night", "Night shift allowance", "Time and shifts"],
    ["on_call", "On-call allowance", "Time and shifts"],
    ["bonus", "Bonus", "Variable pay"],
    ["annual_bonus", "Annual bonus", "Variable pay"],
    ["attendance_bonus", "Attendance bonus", "Variable pay"],
    ["performance", "Performance bonus", "Variable pay"],
    ["incentive", "Incentive", "Variable pay"],
    ["kpi_incentive", "Base incentive (KPIs)", "Variable pay"],
    ["commission", "Commission", "Variable pay"],
    ["sales_bonus", "Sales bonus", "Variable pay"],
    ["referral", "Referral bonus", "Variable pay"],
    ["welcome", "Welcome bonus / SOR", "Variable pay"],
    ["legacy", "Legacy bonus", "Variable pay"],
    ["competition", "Competition incentive", "Variable pay"],
    ["raise", "Salary increase", "Adjustments"],
    ["retroactive", "Retroactive pay", "Adjustments"],
    ["leave_encashment", "Leave encashment", "Adjustments"],
    ["relocation", "Relocation allowance", "Adjustments"],
    ["refund_working", "Refund of working days", "Adjustments"],
    ["out_of_cycle_earning", "Cash in advance - out of cycle", "Adjustments"],
    ["other", "Other increase", "Adjustments"],
  ].map(([category, label, group]) => ({ category, label, group, taxable: true, insurable: true })),
  deductions: [
    ["absence", "Absence", "Attendance"],
    ["lateness", "Lateness", "Attendance"],
    ["early_leave", "Early leave", "Attendance"],
    ["unpaid_leave", "Unpaid leave", "Attendance"],
    ["half_day", "Half day", "Attendance"],
    ["advance", "Salary advance", "Recoveries"],
    ["loan", "Loan installment", "Recoveries"],
    ["penalty", "Penalty", "Recoveries"],
    ["disciplinary", "Disciplinary actions", "Recoveries"],
    ["damage", "Damage or loss", "Recoveries"],
    ["medical", "Medical insurance", "Benefits and funds"],
    ["medical_extra", "Medical insurance extra", "Benefits and funds"],
    ["dependent", "Dependent deduction", "Benefits and funds"],
    ["life_insurance", "Life insurance", "Benefits and funds"],
    ["union", "Staff fund", "Benefits and funds"],
    ["syndicate", "Syndicate subscription", "Benefits and funds"],
    ["savings", "Savings fund", "Benefits and funds"],
    ["court", "Court order", "Other"],
    ["alimony", "Alimony", "Other"],
    ["uniform", "Uniform", "Other"],
    ["canteen", "Canteen", "Other"],
    ["phone_overage", "Phone overage", "Other"],
    ["parking", "Parking", "Other"],
    ["charity", "Charity", "Other"],
    ["out_of_cycle", "Deduction - out of cycle", "Other"],
    ["other", "Other deduction", "Other"],
  ].map(([category, label, group]) => ({
    category,
    label,
    group,
    quantity_unit: { absence: "days", unpaid_leave: "days", penalty: "days", half_day: "half_days", lateness: "minutes", early_leave: "minutes" }[category] || null,
    max_quantity: category === "penalty" ? 5 : null,
    reduces_wage: ["absence", "unpaid_leave", "half_day", "lateness", "early_leave"].includes(category),
  })),
};

function optionGroups(items) {
  const groups = [];
  items.forEach((item) => {
    const name = item.group || "Other";
    const existing = groups.find((group) => group.name === name);
    if (existing) existing.items.push(item);
    else groups.push({ name, items: [item] });
  });
  return groups;
}

function blankForm() {
  const now = new Date();
  return {
    employee_id: "",
    year: String(now.getFullYear()),
    month: String(now.getMonth() + 1),
    basic_salary: "",
    payment_status: "pending",
    payment_date: "",
    notes: "",
    lob_id: "",
    kpi_score: "",
    kpi_amount: "",
    deduct_old_age: true,
    deduct_end_of_service: true,
    deduct_sickness: true,
    deduct_martyr: true,
    deduct_income_tax: true,
    increases: [],
    deduction_lines: [],
  };
}

function blankIncrease(catalog) {
  const first = catalog.increases[0];
  return {
    category: first?.category || "other",
    amount: "",
    quantity: "",
    reason: "",
    worked: "",
    work_date: "",
    start_time: "",
    end_time: "",
    compensation_mode: "cash",
    taxable: true,
    insurable: true,
  };
}

function blankDeduction(catalog) {
  const first = catalog.deductions[0];
  return { category: first?.category || "other", amount: "", quantity: "", reason: "" };
}

function deductionRule(catalog, category) {
  return (catalog.deductions || []).find((item) => item.category === category) || null;
}

function increaseRule(catalog, category) {
  return (catalog.increases || []).find((item) => item.category === category) || null;
}

const UNIT_LABELS = { days: "Days", half_days: "Half days", minutes: "Minutes", hours: "Hours" };

function completeLine(line, catalog) {
  const reasonOk = line.category && (line.reason || "").trim().length >= 3;
  const rule = increaseRule(catalog, line.category);
  if (rule?.quantity_unit) return reasonOk && line.quantity !== "" && Number(line.quantity) > 0;
  return reasonOk && line.amount !== "" && Number(line.amount) > 0;
}

function completeDeduction(line, catalog) {
  const reasonOk = line.category && (line.reason || "").trim().length >= 3;
  const rule = deductionRule(catalog, line.category);
  if (rule?.quantity_unit) return reasonOk && line.quantity !== "" && Number(line.quantity) > 0;
  return reasonOk && line.amount !== "" && Number(line.amount) > 0;
}

function requestBody(form, lines, catalog = FALLBACK_CATALOG) {
  const increases = (lines.increases || []).map((line) => {
    const rule = increaseRule(catalog, line.category);
    const payload = {
      category: line.category,
      reason: line.reason,
      worked: line.worked || "",
      work_date: line.work_date || undefined,
      start_time: line.start_time || undefined,
      end_time: line.end_time || undefined,
      compensation_mode: line.compensation_mode || undefined,
      taxable: line.taxable !== false,
      insurable: line.insurable !== false,
    };
    if (rule?.quantity_unit) {
      payload.quantity = line.quantity;
    } else {
      payload.amount = line.amount;
    }
    return payload;
  });
  return {
    employee_id: form.employee_id,
    year: form.year,
    month: form.month,
    basic_salary: form.basic_salary,
    allowances: "0",
    deductions: "0",
    payment_status: "pending",
    payment_date: form.payment_date,
    notes: form.notes,
    lob_id: form.lob_id,
    kpi_score: form.kpi_score,
    kpi_amount: form.kpi_amount,
    deduct_old_age: form.deduct_old_age,
    deduct_end_of_service: form.deduct_end_of_service,
    deduct_sickness: form.deduct_sickness,
    deduct_martyr: form.deduct_martyr,
    deduct_income_tax: form.deduct_income_tax,
    increases,
    deduction_lines: lines.deduction_lines,
  };
}

const DEDUCT_FLAGS = [
  ["deduct_old_age", "Old age, disability and death"],
  ["deduct_end_of_service", "End-of-service reward"],
  ["deduct_sickness", "Sickness insurance"],
  ["deduct_martyr", "Martyr contribution"],
  ["deduct_income_tax", "Salary tax"],
];

function formFromRecord(record, lobs = []) {
  const increases = (record.lines || [])
    .filter((line) => line.direction === "increase" && line.category !== "kpi_incentive")
    .map((line) => ({
      category: line.category,
      amount: String(line.amount ?? ""),
      quantity: line.quantity == null ? "" : String(line.quantity),
      reason: line.reason,
      worked: line.worked || "",
      work_date: line.work_date || "",
      start_time: line.start_time || "",
      end_time: line.end_time || "",
      compensation_mode: line.compensation_mode || "cash",
      taxable: Boolean(line.taxable),
      insurable: Boolean(line.insurable),
    }));
  const deductionLines = (record.lines || [])
    .filter((line) => line.direction === "deduction")
    .map((line) => ({
      category: line.category,
      amount: String(line.amount),
      reason: line.reason,
      quantity: line.quantity == null ? "" : String(line.quantity),
    }));
  const listedIncrease = increases.reduce((sum, line) => sum + Number(line.amount || 0), 0);
  const allowanceSnapshot = (record.allowance_lines || []).reduce((sum, line) => sum + Number(line.amount || 0), 0);
  const leftoverIncrease = Number(record.allowances || 0) - listedIncrease - allowanceSnapshot;
  if (leftoverIncrease > 0.009) {
    increases.push({
      category: "other",
      amount: leftoverIncrease.toFixed(2),
      reason: "Recorded allowance",
      taxable: true,
      insurable: true,
    });
  }
  (record.allowance_lines || []).forEach((line) => {
    increases.push({
      category: "other",
      amount: String(line.amount),
      reason: line.name || "Allowance",
      taxable: Boolean(line.taxable),
      insurable: Boolean(line.insurable),
    });
  });
  const listedDeduction = deductionLines.reduce((sum, line) => sum + Number(line.amount || 0), 0);
  const leftoverDeduction = Number(record.deductions || 0) - listedDeduction;
  if (leftoverDeduction > 0.009) {
    deductionLines.push({
      category: "other",
      amount: leftoverDeduction.toFixed(2),
      reason: "Recorded deduction",
    });
  }
  return {
    employee_id: String(record.employee_id),
    year: String(record.year),
    month: String(record.month),
    basic_salary: record.basic_salary,
    payment_status: record.payment_status,
    payment_date: record.payment_date || "",
    notes: record.notes || "",
    lob_id: String((lobs || []).find((item) => item.name === record.lob_name)?.id || ""),
    kpi_score: record.kpi_score ?? "",
    kpi_amount: record.kpi_amount ?? "",
    deduct_old_age: record.deduct_old_age !== false,
    deduct_end_of_service: record.deduct_end_of_service !== false,
    deduct_sickness: record.deduct_sickness !== false,
    deduct_martyr: record.deduct_martyr !== false,
    deduct_income_tax: record.deduct_income_tax !== false,
    increases,
    deduction_lines: deductionLines,
  };
}

function ordinalDate(value) {
  if (!value) return "";
  const date = new Date(`${value}T00:00:00`);
  if (Number.isNaN(date.getTime())) return value;
  const day = date.getDate();
  const teens = day % 100;
  const suffix = teens >= 11 && teens <= 13 ? "th" : { 1: "st", 2: "nd", 3: "rd" }[day % 10] || "th";
  return `${day}${suffix} of ${MONTHS[date.getMonth()]} ${date.getFullYear()}`;
}

function kpiPayText(amount, score, currency) {
  const percent = Number(score);
  const full = Number(amount);
  if (score === "" || amount === "" || Number.isNaN(percent) || Number.isNaN(full)) return "100% pays the full KPI amount. A lower percentage pays less.";
  const paid = (full * percent) / 100;
  if (percent < 100) return `${formatMoney(paid, currency)} is paid. That is less than ${formatMoney(full, currency)} because the score is under 100%.`;
  return `${formatMoney(paid, currency)} is paid, the full KPI amount.`;
}

function detailValue(value) {
  if (value === null || value === undefined || value === "") return "—";
  return value;
}

function Payslip({ payslip, currency, company, employee, period, details, paymentStatus, lifecycleStatus }) {
  if (!payslip) return null;
  const profile = details || {};
  const payment = paymentStatus || payslip.payment_status || "pending";
  const lifecycle = lifecycleStatus || payslip.lifecycle_status || "";
  return (
    <div className="payslip-sheet">
      <header className="payslip-brand">
        <div>
          <strong>{company || "Payroll"}</strong>
          <div className="payslip-kicker">{period} payslip</div>
          <div className="payslip-status-row">
            <span className={`badge text-bg-${payment === "paid" ? "success" : "warning"}`}>
              Payment: {payment === "paid" ? "Paid" : "Pending"}
            </span>
            {lifecycle ? <span className="badge text-bg-secondary">Payroll: {lifecycle}</span> : null}
          </div>
        </div>
        <div className="payslip-kicker">{ordinalDate(profile.payment_date)}</div>
      </header>
      <h3>Employee details</h3>
      <dl className="payslip-details">
        <div><dt>Employee name</dt><dd>{employee}</dd></div>
        <div><dt>Employee ID</dt><dd>{detailValue(profile.employee_code)}</dd></div>
        <div><dt>LOB</dt><dd>{detailValue(profile.department)}</dd></div>
        <div><dt>Job</dt><dd>{detailValue(profile.job)}</dd></div>
        <div><dt>Email</dt><dd>{detailValue(profile.email)}</dd></div>
        <div><dt>KPIs score</dt><dd>{profile.kpi == null ? "—" : `${profile.kpi}%`}</dd></div>
        <div><dt>KPI amount at 100%</dt><dd>{profile.kpiAmount == null ? "—" : formatMoney(profile.kpiAmount, currency)}</dd></div>
        <div><dt>KPI pay</dt><dd>{profile.kpiPay == null ? "—" : formatMoney(profile.kpiPay, currency)}</dd></div>
        <div><dt>Annual leave balance</dt><dd>{detailValue(profile.leave)}</dd></div>
      </dl>
      <table className="table align-middle">
        <thead>
          <tr><th>Earnings</th><th>Days worked</th><th>Reason</th><th className="text-end">Amount</th></tr>
        </thead>
        <tbody>
          <tr>
            <td>Basic salary</td>
            <td>{payslip.days_worked || "—"}</td>
            <td className="payslip-reason">Monthly basic salary for this payroll.</td>
            <td className="text-end">{formatMoney(payslip.basic_salary, currency)}</td>
          </tr>
          {payslip.increases.map((line, index) => (
            <tr key={`${line.category}-${index}`}>
              <td>{line.label}</td>
              <td>{line.worked || (line.quantity != null ? `${line.quantity} ${UNIT_LABELS[line.unit] || ""}` : "—")}</td>
              <td className="payslip-reason">
                {line.reason}
                {line.statutory_detail ? <div>{line.statutory_detail}</div> : null}
                {line.legal_basis ? <div>{line.legal_basis}</div> : null}
                {line.taxable ? "" : " · not taxed"}
                {line.insurable ? "" : " · not insured"}
              </td>
              <td className="text-end">{formatMoney(line.amount, currency)}</td>
            </tr>
          ))}
          {payslip.increases.length > 0 && (
            <tr>
              <td colSpan="3">Total increases</td>
              <td className="text-end">{formatMoney(payslip.increase_total, currency)}</td>
            </tr>
          )}
          <tr>
            <td colSpan="3"><strong>Gross salary</strong></td>
            <td className="text-end"><strong>{formatMoney(payslip.gross_salary, currency)}</strong></td>
          </tr>
        </tbody>
      </table>
      <table className="table align-middle">
        <thead>
          <tr><th>Deductions</th><th>Days</th><th>Reason</th><th className="text-end">Amount</th></tr>
        </thead>
        <tbody>
          {payslip.deductions.map((line, index) => (
            <tr key={`${line.category}-${index}`}>
              <td>{line.label}</td>
              <td>{line.quantity ? `${line.quantity} ${UNIT_LABELS[line.unit] || ""}` : "—"}</td>
              <td className="payslip-reason">
                {line.reason}
                {line.legal_basis ? <div>{line.legal_basis}</div> : null}
                {line.reduces_wage ? <div>Taken off before social insurance and salary tax.</div> : null}
              </td>
              <td className="text-end">{formatMoney(line.amount, currency)}</td>
            </tr>
          ))}
          {payslip.deductions.length > 0 && (
            <tr>
              <td colSpan="3">Total other deductions</td>
              <td className="text-end">{formatMoney(payslip.deduction_total, currency)}</td>
            </tr>
          )}
          {(payslip.statutory || []).map((line) => (
            <tr key={line.code}>
              <td>{line.label}</td>
              <td>—</td>
              <td className="payslip-reason">{line.reason}</td>
              <td className="text-end">{formatMoney(line.amount, currency)}</td>
            </tr>
          ))}
          {payslip.si_exclusion && (
            <tr>
              <td colSpan="3" className="payslip-reason">
                Social insurance allowances — included {formatMoney(payslip.si_exclusion.insurable_allowances, currency)},
                excluded {formatMoney(payslip.si_exclusion.excluded_allowances, currency)}
                (max {Math.round(Number(payslip.si_exclusion.exclusion_rate || 0.3) * 100)}% of {formatMoney(payslip.si_exclusion.reference_wage, currency)} = {formatMoney(payslip.si_exclusion.max_exclusion, currency)}; Law 148 / Decree 2437 Art. 53)
              </td>
              <td />
            </tr>
          )}
          <tr>
            <td colSpan="3"><strong>Net payment</strong></td>
            <td className="text-end"><strong>{formatMoney(payslip.net_salary, currency)}</strong></td>
          </tr>
        </tbody>
      </table>
      <p className="payslip-thanks">We are grateful for your exceptional work!</p>
      {payslip.employer_insurance && (
        <p className="form-text mb-0">
          {payslip.employer_insurance.label}: {formatMoney(payslip.employer_insurance.amount, currency)}. {payslip.employer_insurance.reason}
        </p>
      )}
    </div>
  );
}

function recordDetails(record) {
  const profile = record.payslip?.profile || {};
  return {
    employee_code: profile.employee_code || record.employee_code,
    department: profile.department_name || record.department_name,
    job: profile.job_title || record.job_title,
    email: profile.email,
    kpi: profile.kpi_score,
    kpiAmount: profile.kpi_amount,
    kpiPay: profile.kpi_pay,
    leave: profile.annual_leave_balance,
    payment_date: record.payment_date,
  };
}

function payslipText({ company, employee, period, payslip, currency, details }) {
  const profile = details || {};
  const lines = [
    company || "Payroll",
    `${period} payslip`,
    ordinalDate(profile.payment_date),
    "",
    "EMPLOYEE DETAILS",
    `Employee name: ${employee}`,
    `Employee ID: ${detailValue(profile.employee_code)}`,
    `LOB: ${detailValue(profile.department)}`,
    `Job: ${detailValue(profile.job)}`,
    `Email: ${detailValue(profile.email)}`,
    `KPIs score: ${profile.kpi == null ? "-" : `${profile.kpi}%`}`,
    `KPI amount at 100%: ${profile.kpiAmount == null ? "-" : formatMoney(profile.kpiAmount, currency)}`,
    `KPI pay: ${profile.kpiPay == null ? "-" : formatMoney(profile.kpiPay, currency)}`,
    `Annual leave balance: ${detailValue(profile.leave)}`,
    "",
    "EARNINGS",
    `Basic salary | ${payslip.days_worked || "-"} | ${formatMoney(payslip.basic_salary, currency)}`,
  ];
  (payslip.increases || []).forEach((line) => {
    lines.push(`${line.label} | ${line.worked || "-"} | ${line.reason} | ${formatMoney(line.amount, currency)}`);
  });
  lines.push(`Gross salary: ${formatMoney(payslip.gross_salary, currency)}`, "", "DEDUCTIONS");
  (payslip.deductions || []).forEach((line) => {
    const days = line.quantity ? `${line.quantity} ${UNIT_LABELS[line.unit] || ""}` : "-";
    lines.push(`${line.label} | ${days} | ${line.reason} | ${formatMoney(line.amount, currency)}`);
  });
  (payslip.statutory || []).forEach((line) => {
    lines.push(`${line.label} | ${formatMoney(line.amount, currency)}`);
  });
  lines.push(`Net payment: ${formatMoney(payslip.net_salary, currency)}`, "", "We are grateful for your exceptional work!");
  if (payslip.employer_insurance) {
    lines.push(`${payslip.employer_insurance.label}: ${formatMoney(payslip.employer_insurance.amount, currency)}`);
  }
  return lines;
}

function AgentPayslip() {
  const { settings, user } = useAuth();
  const today = new Date();
  const [month, setMonth] = useState(String(today.getMonth() + 1));
  const [year, setYear] = useState(String(today.getFullYear()));
  const [bpId, setBpId] = useState(user?.employee_code || "");
  const [record, setRecord] = useState(null);
  const [available, setAvailable] = useState(null);
  const [fieldErrors, setFieldErrors] = useState({});
  const [loading, setLoading] = useState(false);
  const { notify } = useToast();

  useEffect(() => {
    if (user?.employee_code && !bpId) setBpId(user.employee_code);
  }, [user?.employee_code]);

  useEffect(() => {
    api.get("/payroll/my-payslips")
      .then((result) => setAvailable(result.data?.items || []))
      .catch(() => setAvailable([]));
  }, []);

  async function openSlip(event) {
    event?.preventDefault?.();
    setLoading(true);
    setFieldErrors({});
    try {
      const result = await api.post("/payroll/payslip", { year: Number(year), month: Number(month), bp_id: bpId.trim() });
      setRecord(result.data);
    } catch (error) {
      setRecord(null);
      setFieldErrors(error.errors || {});
      notify(error.message, "error");
    } finally {
      setLoading(false);
    }
  }

  async function openListed(item) {
    setMonth(String(item.month));
    setYear(String(item.year));
    setLoading(true);
    setFieldErrors({});
    try {
      const identity = bpId.trim() || user?.employee_code || item.employee_code || "";
      const result = await api.post("/payroll/payslip", {
        year: Number(item.year),
        month: Number(item.month),
        bp_id: identity,
      });
      setRecord(result.data);
      if (!bpId && identity) setBpId(identity);
    } catch (error) {
      setRecord(null);
      setFieldErrors(error.errors || {});
      notify(error.message, "error");
    } finally {
      setLoading(false);
    }
  }

  function printPayslip() {
    document.body.classList.add("printing-payslip");
    window.print();
    window.setTimeout(() => document.body.classList.remove("printing-payslip"), 500);
  }

  function downloadRecordPdf(slip) {
    const period = `${MONTHS[slip.month - 1]} ${slip.year}`;
    downloadPayslipPdf(
      payslipText({
        company: settings.company_name,
        employee: slip.employee_name,
        period,
        payslip: slip.payslip,
        currency: settings.currency,
        details: recordDetails(slip),
      }),
      `payslip-${slip.employee_code || slip.id}-${slip.year}-${String(slip.month).padStart(2, "0")}.pdf`,
    );
  }

  return (
    <>
      <PageHeader
        title="Payslip"
        subtitle="Approved payroll is visible here even when payment is still pending. Enter your BP ID or HRID to open a month."
      />

      <section className="panel">
        <div className="panel-heading">
          <h2>Your published payslips</h2>
          <span>Approved, locked, or paid</span>
        </div>
        {!available ? (
          <p className="text-secondary mb-0">Loading payslips…</p>
        ) : available.length === 0 ? (
          <EmptyState icon="bi-receipt" title="No published payslips yet" message="When payroll for your account is approved, it will appear here. Payment may still show as pending." />
        ) : (
          <div className="table-responsive">
            <table className="table align-middle">
              <thead>
                <tr>
                  <th>Period</th>
                  <th>Gross</th>
                  <th>Net</th>
                  <th>Payroll status</th>
                  <th>Payment status</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {available.map((item) => (
                  <tr key={item.id}>
                    <td>{MONTHS[(item.month || 1) - 1]} {item.year}</td>
                    <td>{formatMoney(item.gross_salary, settings.currency)}</td>
                    <td>{formatMoney(item.net_salary, settings.currency)}</td>
                    <td><span className="badge text-bg-secondary">{item.lifecycle_status}</span></td>
                    <td>
                      <span className={`badge text-bg-${item.payment_status === "paid" || item.lifecycle_status === "paid" ? "success" : "warning"}`}>
                        {item.payment_status === "paid" || item.lifecycle_status === "paid"
                          ? (item.payment_date ? `Paid · ${item.payment_date}` : "Paid")
                          : "Pending · awaiting HR"}
                      </span>
                      <div className="small text-secondary">Read only · HR marks paid when done</div>
                    </td>
                    <td>
                      <button type="button" className="btn btn-sm btn-outline-primary" disabled={loading} onClick={() => openListed(item)}>
                        Open
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <form className="panel" onSubmit={openSlip}>
        <div className="row">
          <div className="col-md-4">
            <Field label="Month" htmlFor="agent-month" error={fieldErrors.month}>
              <select id="agent-month" className="form-select" value={month} onChange={(event) => setMonth(event.target.value)}>
                {MONTHS.map((name, index) => <option key={name} value={index + 1}>{name}</option>)}
              </select>
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="Year" htmlFor="agent-year">
              <input id="agent-year" type="number" className="form-control" value={year} onChange={(event) => setYear(event.target.value)} required />
            </Field>
          </div>
          <div className="col-md-4">
            <Field label="BP ID or HRID" htmlFor="agent-bp" error={fieldErrors.bp_id}>
              <input id="agent-bp" className="form-control" value={bpId} onChange={(event) => setBpId(event.target.value)} autoComplete="off" required />
            </Field>
          </div>
        </div>
        <button className="btn btn-primary" type="submit" disabled={loading}>{loading ? "Opening..." : "Open payslip"}</button>
      </form>
      {record && (
        <section className="panel">
          <div className="d-flex justify-content-between align-items-center gap-2 flex-wrap mb-3">
            <div className="d-flex gap-2">
              <span className={`badge text-bg-${record.payment_status === "paid" || record.lifecycle_status === "paid" ? "success" : "warning"}`}>
                Payment: {record.payment_status === "paid" || record.lifecycle_status === "paid"
                  ? (record.payment_date ? `Paid · ${record.payment_date}` : "Paid")
                  : "Pending · awaiting HR"}
              </span>
              <span className="badge text-bg-secondary">Payroll: {record.lifecycle_status}</span>
            </div>
            <div className="d-flex gap-2">
              <button type="button" className="btn btn-light" onClick={printPayslip}>Print</button>
              <button
                type="button"
                className="btn btn-light"
                onClick={async () => {
                  try {
                    const result = await api.post(`/payroll/${record.id}/email`, {});
                    notify(result.data?.message || `Payslip emailed to ${result.data?.to_email || "your email"}.`, "success");
                  } catch (error) {
                    notify(error.message, "error");
                  }
                }}
              >
                Email payslip
              </button>
              {(record.payment_status === "paid" || record.lifecycle_status === "paid") && (
                <button type="button" className="btn btn-primary" onClick={() => downloadRecordPdf(record)}>Download PDF</button>
              )}
            </div>
          </div>
          <Payslip
            payslip={record.payslip}
            currency={settings.currency}
            company={settings.company_name}
            employee={record.employee_name}
            period={`${MONTHS[record.month - 1]} ${record.year}`}
            details={recordDetails(record)}
            paymentStatus={record.payment_status}
            lifecycleStatus={record.lifecycle_status}
          />
        </section>
      )}
    </>
  );
}

function PayrollDesk() {
  const { settings, user } = useAuth();
  const isSuperAdmin = user?.role === "super_admin";
  const [rows, setRows] = useState(null);
  const [employees, setEmployees] = useState([]);
  const [catalog, setCatalog] = useState(FALLBACK_CATALOG);
  const [lobs, setLobs] = useState([]);
  const [filters, setFilters] = useState({ year: "", month: "", employee_id: "", status: "", page: 1 });
  const [editing, setEditing] = useState(null);
  const [payslipRecord, setPayslipRecord] = useState(null);
  const [reopenRecord, setReopenRecord] = useState(null);
  const [reopenReason, setReopenReason] = useState("");
  const [accountantRecord, setAccountantRecord] = useState(null);
  const [accountantNote, setAccountantNote] = useState("");
  const [accountantReview, setAccountantReview] = useState(null);
  const [pilot, setPilot] = useState(null);
  const [recon, setRecon] = useState(null);
  const [form, setForm] = useState(blankForm);
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);
  const confirm = useConfirm();
  const { notify } = useToast();
  const [preview, setPreview] = useState(null);
  const [batchBusy, setBatchBusy] = useState(false);
  const increaseKey = JSON.stringify(form.increases);
  const deductionKey = JSON.stringify(form.deduction_lines);

  function load() {
    const params = new URLSearchParams();
    Object.entries(filters).forEach(([key, value]) => {
      if (value) params.set(key, value);
    });
    api.get(`/payroll?${params.toString()}`).then((result) => setRows(result.data)).catch((error) => notify(error.message, "error"));
  }

  useRealtimeRefresh(
    ["payroll_records", "employees"],
    () => {
      // Realtime is a hint only — refresh authoritative list from the API.
      load();
    },
    { enabled: Boolean(user) },
  );

  useEffect(() => {
    load();
  }, [filters.page, filters.year, filters.month, filters.employee_id, filters.status]);

  useEffect(() => {
    api.get("/employees/options").then((result) => setEmployees(result.data)).catch((error) => notify(error.message, "error"));
    api.get("/payroll/catalog").then((result) => setCatalog(result.data)).catch(() => setCatalog(FALLBACK_CATALOG));
    api.get("/payroll/lines-of-business").then((result) => setLobs(result.data)).catch(() => setLobs([]));
    api.get("/payroll/pilot").then((result) => setPilot(result.data)).catch(() => setPilot(null));
  }, []);

  async function openAccountant(record) {
    setAccountantRecord(record);
    setAccountantNote("");
    setAccountantReview(null);
    try {
      const result = await api.get(`/payroll/${record.id}/accountant-review`);
      setAccountantReview(result.data);
    } catch (error) {
      notify(error.message, "error");
    }
  }

  async function loadFinanceRecon() {
    const year = filters.year || (pilot?.pilot_year ? String(pilot.pilot_year) : "");
    const month = filters.month || (pilot?.pilot_month ? String(pilot.pilot_month) : "");
    if (!year || !month) {
      notify("Choose year and month (or use the pilot period) for the finance reconciliation report.", "error");
      return;
    }
    try {
      const result = await api.get(`/payroll/finance-reconciliation?year=${year}&month=${month}`);
      setRecon(result.data);
    } catch (error) {
      notify(error.message, "error");
    }
  }

  useEffect(() => {
    if (!editing || !form.employee_id || !form.year || !form.basic_salary) {
      setPreview(null);
      return undefined;
    }
    const increases = form.increases.filter((line) => completeLine(line, catalog));
    const deductionLines = form.deduction_lines.filter((line) => completeDeduction(line, catalog));
    const timer = setTimeout(() => {
      api.post("/payroll/calculate", requestBody(form, { increases, deduction_lines: deductionLines }, catalog))
        .then((result) => setPreview(result.data))
        .catch(() => setPreview(null));
    }, 250);
    return () => clearTimeout(timer);
  }, [editing, form.employee_id, form.year, form.month, form.basic_salary, form.lob_id, form.kpi_score, form.kpi_amount, form.deduct_old_age, form.deduct_end_of_service, form.deduct_sickness, form.deduct_martyr, form.deduct_income_tax, increaseKey, deductionKey]);

  async function chooseEmployee(employeeId) {
    setForm((current) => ({ ...current, employee_id: employeeId }));
    if (!employeeId) return;
    try {
      const result = await api.get(`/employees/${employeeId}`);
      setForm((current) => ({
        ...current,
        employee_id: employeeId,
        basic_salary: result.data.salary ?? "",
        lob_id: result.data.lob_id ? String(result.data.lob_id) : "",
        kpi_score: result.data.kpi_score ?? "",
        kpi_amount: result.data.kpi_amount ?? "",
      }));
    } catch (error) {
      notify(error.message, "error");
    }
  }

  function updateLine(kind, index, patch) {
    setForm((current) => {
      const key = kind === "increase" ? "increases" : "deduction_lines";
      const next = current[key].map((line, lineIndex) => {
        if (lineIndex !== index) return line;
        const updated = { ...line, ...patch };
        if (kind === "increase" && patch.category) {
          const meta = catalog.increases.find((item) => item.category === patch.category);
          if (meta) {
            updated.taxable = meta.taxable;
            updated.insurable = meta.insurable;
          }
        }
        return updated;
      });
      return { ...current, [key]: next };
    });
  }

  function addLine(kind) {
    setForm((current) => {
      if (kind === "increase") return { ...current, increases: [...current.increases, blankIncrease(catalog)] };
      return { ...current, deduction_lines: [...current.deduction_lines, blankDeduction(catalog)] };
    });
  }

  function removeLine(kind, index) {
    setForm((current) => {
      const key = kind === "increase" ? "increases" : "deduction_lines";
      return { ...current, [key]: current[key].filter((_, lineIndex) => lineIndex !== index) };
    });
  }

  function openCreate() {
    setEditing("new");
    setForm(blankForm());
    setErrors({});
    setPreview(null);
  }

  function openEdit(record) {
    setEditing(record);
    setForm(formFromRecord(record, lobs));
    setErrors({});
  }

  async function save(event) {
    event.preventDefault();
    setSaving(true);
    try {
      const body = requestBody(
        form,
        {
          increases: form.increases.filter((line) => completeLine(line, catalog)),
          deduction_lines: form.deduction_lines.filter((line) => completeDeduction(line, catalog)),
        },
        catalog,
      );
      if (editing === "new") await api.post("/payroll", body);
      else await api.put(`/payroll/${editing.id}`, body);
      notify("Payroll saved.", "success");
      setEditing(null);
      load();
    } catch (error) {
      setErrors(error.errors || {});
      notify(error.message, "error");
    } finally {
      setSaving(false);
    }
  }

  async function step(record, action) {
    try {
      await api.post(`/payroll/${record.id}/transition`, { action });
      notify("Payroll updated.", "success");
      load();
    } catch (error) {
      notify(error.message, "error");
    }
  }

  async function signPayment(record, paymentStatus) {
    try {
      await api.post(`/payroll/${record.id}/payment-status`, { payment_status: paymentStatus });
      notify(paymentStatus === "paid" ? "Marked as paid. Employees will see Paid on their dashboard." : "Payment marked pending.", "success");
      load();
    } catch (error) {
      notify(error.message, "error");
    }
  }

  async function submitReopen(event) {
    event.preventDefault();
    try {
      await api.post(`/payroll/${reopenRecord.id}/transition`, { action: "reopen", reason: reopenReason });
      notify("Payroll reopened.", "success");
      setReopenRecord(null);
      setReopenReason("");
      load();
    } catch (error) {
      notify(error.message, "error");
    }
  }

  async function submitAccountantApproval(event) {
    event.preventDefault();
    try {
      await api.post(`/payroll/${accountantRecord.id}/transition`, {
        action: "accountant_approve",
        accountant_note: accountantNote,
      });
      notify("Accountant approval recorded.", "success");
      setAccountantRecord(null);
      setAccountantNote("");
      load();
    } catch (error) {
      notify(error.message, "error");
    }
  }

  async function remove(record) {
    const accepted = await confirm({
      title: "Delete payroll",
      message: `Delete ${record.employee_name}'s payroll for ${MONTHS[record.month - 1]} ${record.year}?`,
      confirmLabel: "Delete",
      danger: true,
    });
    if (!accepted) return;
    try {
      await api.delete(`/payroll/${record.id}`);
      notify("Payroll record deleted.", "success");
      load();
    } catch (error) {
      notify(error.message, "error");
    }
  }

  function printPayslip() {
    document.body.classList.add("printing-payslip");
    window.print();
    window.setTimeout(() => document.body.classList.remove("printing-payslip"), 500);
  }

  function downloadRecordPdf(record) {
    const period = `${MONTHS[record.month - 1]} ${record.year}`;
    const details = recordDetails(record);
    downloadPayslipPdf(
      payslipText({
        company: settings.company_name,
        employee: record.employee_name,
        period,
        payslip: record.payslip,
        currency: settings.currency,
        details,
      }),
      `payslip-${record.employee_code || record.id}-${record.year}-${String(record.month).padStart(2, "0")}.pdf`,
    );
  }

  const previewSlip = preview && {
    basic_salary: form.basic_salary,
    increases: preview.increases || [],
    increase_total: (preview.increases || []).reduce((sum, line) => sum + Number(line.amount || 0), 0),
    gross_salary: preview.gross_salary,
    deductions: preview.deduction_lines || [],
    deduction_total: (preview.deduction_lines || []).reduce((sum, line) => sum + Number(line.amount || 0), 0),
    days_worked: preview.days_worked,
    statutory: preview.statutory || [],
    si_exclusion: preview.si_exclusion || null,
    employer_insurance: {
      label: "Employer social insurance",
      amount: preview.employer_insurance,
      reason: catalog.statutory?.find((item) => item.code === "employer_insurance")?.reason || "",
    },
    net_salary: preview.net_salary,
  };

  return (
    <>
      <PageHeader
        title="Payroll"
        subtitle="Build the month from basic salary, each increase, and each deduction. Every increase and deduction keeps its reason. Social insurance and salary tax are calculated and shown with the law that sets them."
        actions={
          <>
            <button type="button" className="btn btn-light" onClick={() => downloadCsv("/payroll/export", "payroll.csv").catch((error) => notify(error.message, "error"))}>Export CSV</button>
            <button type="button" className="btn btn-light" onClick={loadFinanceRecon}>Finance recon report</button>
            <button
              type="button"
              className="btn btn-light"
              onClick={() => {
                const year = filters.year || (pilot?.pilot_year ? String(pilot.pilot_year) : "");
                const month = filters.month || (pilot?.pilot_month ? String(pilot.pilot_month) : "");
                if (!year || !month) {
                  notify("Choose year and month (or the pilot period) for the payroll register export.", "error");
                  return;
                }
                downloadCsv(`/payroll/finance-reconciliation?year=${year}&month=${month}&export=csv`, `payroll-register-${year}-${String(month).padStart(2, "0")}.csv`)
                  .catch((error) => notify(error.message, "error"));
              }}
            >
              Export period register
            </button>
            <button
              type="button"
              className="btn btn-light"
              disabled={batchBusy}
              onClick={async () => {
                const year = filters.year || (pilot?.pilot_year ? String(pilot.pilot_year) : "");
                const month = filters.month || (pilot?.pilot_month ? String(pilot.pilot_month) : "");
                if (!year || !month) {
                  notify("Choose year and month (or the pilot period) before generating the month.", "error");
                  return;
                }
                const accepted = await confirm({
                  title: "Generate month payroll",
                  message: `Create draft payroll for all active employees for ${year}-${String(month).padStart(2, "0")}? Existing rows are skipped.`,
                  confirmLabel: "Generate drafts",
                });
                if (!accepted) return;
                setBatchBusy(true);
                try {
                  const result = await api.post("/payroll/batch", { year: Number(year), month: Number(month) });
                  notify(
                    `Created ${result.data.created_count} drafts` +
                      (result.data.skipped_count ? `, skipped ${result.data.skipped_count} existing` : "") +
                      (result.data.error_count ? `, ${result.data.error_count} errors` : "") +
                      ".",
                    "success",
                  );
                  load();
                } catch (error) {
                  notify(error.message, "error");
                } finally {
                  setBatchBusy(false);
                }
              }}
            >
              {batchBusy ? "Generating…" : "Generate month"}
            </button>
            <button type="button" className="btn btn-primary" onClick={openCreate}>Add payroll</button>
          </>
        }
      />
      {pilot?.pilot_mode && (
        <section className="panel" style={{ borderLeft: "4px solid #b45309", marginBottom: "1rem" }}>
          <p style={{ margin: 0 }}>
            <strong>Finance pilot:</strong> designated period {pilot.pilot_period_label}. Records for that period are tagged as pilot.
            {" "}{pilot.bank_transfer_message}
            {" "}Lock/pay outside the pilot period is blocked while pilot mode is on.
          </p>
        </section>
      )}
      <section className="panel">
        <div className="filters">
          <input className="form-control" type="number" placeholder="Year" aria-label="Year" value={filters.year} onChange={(event) => setFilters({ ...filters, year: event.target.value, page: 1 })} />
          <select className="form-select" aria-label="Month" value={filters.month} onChange={(event) => setFilters({ ...filters, month: event.target.value, page: 1 })}>
            <option value="">All months</option>
            {MONTHS.map((month, index) => <option key={month} value={index + 1}>{month}</option>)}
          </select>
          <select className="form-select" aria-label="Employee" value={filters.employee_id} onChange={(event) => setFilters({ ...filters, employee_id: event.target.value, page: 1 })}>
            <option value="">All employees</option>
            {employees.map((employee) => <option key={employee.id} value={employee.id}>{employee.full_name}</option>)}
          </select>
          <select className="form-select" aria-label="Payment status" value={filters.status} onChange={(event) => setFilters({ ...filters, status: event.target.value, page: 1 })}>
            <option value="">All statuses</option>
            <option value="pending">Pending</option>
            <option value="paid">Paid</option>
          </select>
        </div>
        {!rows ? <p>Loading payroll...</p> : rows.items.length === 0 ? (
          <EmptyState icon="bi-wallet2" title="No payroll records" message="Create a monthly payroll with each increase and deduction." action={<button type="button" className="btn btn-primary" onClick={openCreate}>Add payroll</button>} />
        ) : (
          <div className="table-responsive">
            <table className="table align-middle">
              <thead>
                <tr>
                  <th>Employee</th>
                  <th>Period</th>
                  <th>Gross</th>
                  <th>Insurance</th>
                  <th>Tax</th>
                  <th>Deductions</th>
                  <th>Net</th>
                  <th>Payroll status</th>
                  <th>Payment status</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {rows.items.map((record) => {
                  const frozen = FROZEN.has(record.lifecycle_status);
                  const canSignPayment = ["approved", "locked", "paid"].includes(record.lifecycle_status);
                  return (
                    <tr key={record.id}>
                      <td>
                        {record.employee_name}<br /><small>{record.employee_code}</small>
                        {record.is_pilot && <><br /><small className="text-warning">FINANCE PILOT</small></>}
                      </td>
                      <td>{MONTHS[record.month - 1]} {record.year}</td>
                      <td>{formatMoney(record.gross_salary, settings.currency)}</td>
                      <td>{formatMoney(record.employee_insurance, settings.currency)}</td>
                      <td>{formatMoney(record.income_tax, settings.currency)}</td>
                      <td>{formatMoney(record.deductions, settings.currency)}</td>
                      <td>{formatMoney(record.net_salary, settings.currency)}</td>
                      <td><StatusBadge value={record.lifecycle_status || "draft"} /></td>
                      <td>
                        <div className="d-flex flex-column gap-1">
                          <span className={`badge text-bg-${record.payment_status === "paid" || record.lifecycle_status === "paid" ? "success" : "warning"} align-self-start`}>
                            {record.payment_status === "paid" || record.lifecycle_status === "paid"
                              ? (record.payment_date ? `Paid · ${record.payment_date}` : "Paid")
                              : "Pending"}
                          </span>
                          {canSignPayment && (
                            <div className="btn-group btn-group-sm">
                              <button
                                type="button"
                                className="btn btn-outline-warning"
                                disabled={record.payment_status === "pending" || record.lifecycle_status !== "paid"}
                                onClick={() => signPayment(record, "pending")}
                              >
                                Pending
                              </button>
                              <button
                                type="button"
                                className="btn btn-outline-success"
                                disabled={
                                  record.payment_status === "paid"
                                  || record.lifecycle_status === "paid"
                                  || !(
                                    record.lifecycle_status === "locked"
                                    || (isSuperAdmin && ["approved", "locked"].includes(record.lifecycle_status))
                                  )
                                }
                                title={
                                  record.payment_status === "paid" || record.lifecycle_status === "paid"
                                    ? "Already paid"
                                    : isSuperAdmin
                                      ? "Mark as paid (completes accountant / lock steps if needed)"
                                      : record.lifecycle_status !== "locked" || !record.accountant_approved
                                        ? "Complete accountant approval and Lock first"
                                        : "Mark as paid"
                                }
                                onClick={() => signPayment(record, "paid")}
                              >
                                Mark as paid
                              </button>
                            </div>
                          )}
                        </div>
                      </td>
                      <td className="text-end action-cell">
                        <button type="button" className="btn btn-sm btn-light" onClick={() => setPayslipRecord(record)}>Payslip</button>
                        {record.lifecycle_status === "draft" && <button type="button" className="btn btn-sm btn-light" onClick={() => step(record, "submit")}>Submit</button>}
                        {record.lifecycle_status === "draft" && isSuperAdmin && <button type="button" className="btn btn-sm btn-light" onClick={() => step(record, "approve")}>Approve payroll</button>}
                        {record.lifecycle_status === "submitted" && <button type="button" className="btn btn-sm btn-light" onClick={() => step(record, "approve")}>Approve payroll</button>}
                        {record.lifecycle_status === "approved" && !record.accountant_approved && (
                          <button type="button" className="btn btn-sm btn-light" onClick={() => openAccountant(record)}>Accountant review</button>
                        )}
                        {record.lifecycle_status === "approved" && record.accountant_approved && (
                          <button type="button" className="btn btn-sm btn-light" onClick={() => step(record, "lock")}>Lock</button>
                        )}
                        {record.lifecycle_status === "locked" && (
                          <button type="button" className="btn btn-sm btn-success" onClick={() => signPayment(record, "paid")}>
                            Mark as paid
                          </button>
                        )}
                        {record.lifecycle_status === "approved" && isSuperAdmin && (
                          <button type="button" className="btn btn-sm btn-success" onClick={() => signPayment(record, "paid")} title="Finalize accountant, lock, and mark paid">
                            Mark as paid
                          </button>
                        )}
                        {["approved", "locked", "paid"].includes(record.lifecycle_status) && <button type="button" className="btn btn-sm btn-light" onClick={() => { setReopenRecord(record); setReopenReason(""); }}>Reopen</button>}
                        {!frozen && <button type="button" className="btn btn-sm btn-light" onClick={() => openEdit(record)}>Edit</button>}
                        {!frozen && <button type="button" className="btn btn-sm btn-outline-danger" onClick={() => remove(record)}>Delete</button>}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
        {rows && <Pagination page={rows.page} pages={rows.pages} total={rows.total} onPage={(page) => setFilters({ ...filters, page })} />}
      </section>

      <Modal
        open={Boolean(reopenRecord)}
        title="Reopen payroll"
        onClose={() => setReopenRecord(null)}
        footer={<><button type="button" className="btn btn-light" onClick={() => setReopenRecord(null)}>Cancel</button><button form="reopen-form" className="btn btn-primary">Reopen</button></>}
      >
        <form id="reopen-form" onSubmit={submitReopen}>
          <p>The person who prepared a batch cannot approve it, and the approver cannot mark it paid. Lock and Mark paid also require recorded accountant approval. Reopening needs a reason, and it must be done by someone other than the person who performed the step being undone.</p>
          <Field label="Reason" htmlFor="reopen-reason">
            <textarea id="reopen-reason" className="form-control" value={reopenReason} onChange={(event) => setReopenReason(event.target.value)} required minLength={3} />
          </Field>
        </form>
      </Modal>

      <Modal
        open={Boolean(accountantRecord)}
        title="Accountant review & approval"
        onClose={() => { setAccountantRecord(null); setAccountantReview(null); }}
        size="modal-xl modal-dialog-scrollable"
        footer={<><button type="button" className="btn btn-light" onClick={() => { setAccountantRecord(null); setAccountantReview(null); }}>Cancel</button><button form="accountant-form" className="btn btn-primary">Record approval</button></>}
      >
        <form id="accountant-form" onSubmit={submitAccountantApproval}>
          <p>Review the figures below, then record approval. Lock and payment authorization stay blocked until this step. The HR approver cannot record accountant approval. Bank transfers stay off during the finance pilot.</p>
          {accountantReview && (
            <div className="table-responsive mb-3">
              <table className="table table-sm">
                <tbody>
                  <tr><th>Employee</th><td>{accountantReview.employee_name} ({accountantReview.employee_code})</td></tr>
                  <tr><th>Period</th><td>{accountantReview.period?.label}{accountantReview.is_pilot ? " · FINANCE PILOT" : ""}</td></tr>
                  <tr><th>Basic salary</th><td>{formatMoney(accountantReview.basic_salary, settings.currency)}</td></tr>
                  <tr><th>Variable wages</th><td>{formatMoney(accountantReview.variable_wages?.total, settings.currency)}</td></tr>
                  <tr><th>Day OT</th><td>{accountantReview.overtime?.day_hours || 0} h · {formatMoney(accountantReview.overtime?.day_amount, settings.currency)}</td></tr>
                  <tr><th>Night OT</th><td>{accountantReview.overtime?.night_hours || 0} h · {formatMoney(accountantReview.overtime?.night_amount, settings.currency)}</td></tr>
                  <tr><th>Gross</th><td>{formatMoney(accountantReview.gross_salary, settings.currency)}</td></tr>
                  <tr><th>Social insurance</th><td>Employee {formatMoney(accountantReview.social_insurance?.employee, settings.currency)} · Employer {formatMoney(accountantReview.social_insurance?.employer, settings.currency)} · Insurable {formatMoney(accountantReview.social_insurance?.insurable_wage, settings.currency)}</td></tr>
                  <tr><th>Income tax</th><td>{formatMoney(accountantReview.income_tax, settings.currency)}</td></tr>
                  <tr><th>Deductions</th><td>{formatMoney(accountantReview.deductions?.total, settings.currency)}</td></tr>
                  <tr><th>Compensatory leave</th><td>{accountantReview.compensatory_leave?.pending_count || 0} pending · {(accountantReview.compensatory_leave?.credits || []).length} total</td></tr>
                  <tr><th>Net salary</th><td><strong>{formatMoney(accountantReview.net_salary, settings.currency)}</strong></td></tr>
                  <tr><th>Bank transfer</th><td>{accountantReview.bank_transfer_allowed ? "Allowed" : "Blocked (pilot / checklist incomplete)"}</td></tr>
                </tbody>
              </table>
            </div>
          )}
          <Field label="Accountant approval note" htmlFor="accountant-note">
            <textarea
              id="accountant-note"
              className="form-control"
              value={accountantNote}
              onChange={(event) => setAccountantNote(event.target.value)}
              required
              minLength={3}
              placeholder="What was reviewed and approved (reference, email, or sign-off note)"
            />
          </Field>
        </form>
      </Modal>

      <Modal
        open={Boolean(recon)}
        title={`Finance reconciliation — ${recon?.period?.label || ""}`}
        onClose={() => setRecon(null)}
        size="modal-xl modal-dialog-scrollable"
        footer={<button type="button" className="btn btn-primary" onClick={() => setRecon(null)}>Close</button>}
      >
        {recon && (
          <>
            <p>
              {recon.is_designated_pilot_period ? "Designated finance pilot period. " : ""}
              Bank transfers: {recon.bank_transfers_enabled ? "enabled" : "disabled"}.
              {(recon.outstanding_conditions || []).length > 0 && (
                <> Outstanding: {(recon.outstanding_conditions || []).join("; ")}.</>
              )}
            </p>
            <p>
              Totals — count {recon.totals?.count || 0}, gross {formatMoney(recon.totals?.gross_salary, settings.currency)},
              SI {formatMoney(recon.totals?.employee_insurance, settings.currency)},
              tax {formatMoney(recon.totals?.income_tax, settings.currency)},
              net {formatMoney(recon.totals?.net_salary, settings.currency)}.
            </p>
            <div className="table-responsive">
              <table className="table table-sm">
                <thead>
                  <tr>
                    <th>Employee</th>
                    <th>Status</th>
                    <th>Gross</th>
                    <th>SI</th>
                    <th>Tax</th>
                    <th>Net</th>
                    <th>Accountant</th>
                  </tr>
                </thead>
                <tbody>
                  {(recon.items || []).map((item) => (
                    <tr key={item.payroll_id}>
                      <td>{item.employee_name}{item.is_pilot ? " · PILOT" : ""}</td>
                      <td>{item.lifecycle_status}</td>
                      <td>{formatMoney(item.gross_salary, settings.currency)}</td>
                      <td>{formatMoney(item.employee_insurance, settings.currency)}</td>
                      <td>{formatMoney(item.income_tax, settings.currency)}</td>
                      <td>{formatMoney(item.net_salary, settings.currency)}</td>
                      <td>{item.accountant_approved ? `${item.accountant_approved_by_name || "yes"} @ ${item.accountant_approved_at || ""}` : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </Modal>

      <Modal
        open={Boolean(editing)}
        title={editing === "new" ? "Add payroll" : "Edit payroll"}
        onClose={() => setEditing(null)}
        size="modal-xl modal-dialog-scrollable"
        footer={<><button type="button" className="btn btn-light" onClick={() => setEditing(null)}>Cancel</button><button form="payroll-form" className="btn btn-primary" disabled={saving}>{saving ? "Saving..." : "Save"}</button></>}
      >
        <form id="payroll-form" onSubmit={save}>
          <Field label="Employee" htmlFor="payroll-employee" error={errors.employee_id}>
            <select id="payroll-employee" className="form-select" value={form.employee_id} onChange={(event) => chooseEmployee(event.target.value)} required>
              <option value="">Select an employee</option>
              {employees.map((employee) => <option key={employee.id} value={employee.id}>{employee.full_name}</option>)}
            </select>
          </Field>
          <div className="row">
            <div className="col-6">
              <Field label="Month" htmlFor="payroll-month" error={errors.month}>
                <select id="payroll-month" className="form-select" value={form.month} onChange={(event) => setForm({ ...form, month: event.target.value })}>
                  {MONTHS.map((month, index) => <option key={month} value={index + 1}>{month}</option>)}
                </select>
              </Field>
            </div>
            <div className="col-6">
              <Field label="Year" htmlFor="payroll-year" error={errors.year}>
                <input id="payroll-year" type="number" className="form-control" value={form.year} onChange={(event) => setForm({ ...form, year: event.target.value })} required />
              </Field>
            </div>
          </div>
          <Field label="Basic salary" htmlFor="basic-salary" error={errors.basic_salary}>
            <input id="basic-salary" type="number" min="0" step="0.01" className="form-control" value={form.basic_salary} onChange={(event) => setForm({ ...form, basic_salary: event.target.value })} required />
          </Field>
          <div className="row">
            <div className="col-md-6">
              <Field label="LOB" htmlFor="payroll-lob" error={errors.lob_id}>
                <select id="payroll-lob" className="form-select" value={form.lob_id} onChange={(event) => {
                  const lob = lobs.find((item) => String(item.id) === event.target.value);
                  setForm({ ...form, lob_id: event.target.value, kpi_score: lob ? lob.kpi_score : "", kpi_amount: lob ? lob.kpi_amount : "" });
                }}>
                  <option value="">No line of business</option>
                  {lobs.map((lob) => <option key={lob.id} value={lob.id}>{lob.name}</option>)}
                </select>
              </Field>
            </div>
            <div className="col-md-3">
              <Field label="KPI score (%)" htmlFor="payroll-kpi" error={errors.kpi_score}>
                <input id="payroll-kpi" type="number" min="0" max="100" step="0.01" className="form-control" value={form.kpi_score} onChange={(event) => setForm({ ...form, kpi_score: event.target.value })} placeholder="100" />
              </Field>
            </div>
            <div className="col-md-3">
              <Field label="KPI amount" htmlFor="payroll-kpi-amount" error={errors.kpi_amount}>
                <input id="payroll-kpi-amount" type="number" min="0" step="0.01" className="form-control" value={form.kpi_amount} onChange={(event) => setForm({ ...form, kpi_amount: event.target.value })} />
                <span className="form-text">{kpiPayText(form.kpi_amount, form.kpi_score, settings.currency)}</span>
              </Field>
            </div>
          </div>
          <section className="pay-section">
            <h3>Egyptian deductions for this employee</h3>
            <p className="form-text">Leave a box checked to deduct it. Old age, the end-of-service reward, and sickness are the employee shares of social insurance. The martyr contribution is 0.05% of gross salary. Salary tax uses the Egyptian tax brackets.</p>
            <div className="pay-line-flags">
              {DEDUCT_FLAGS.map(([key, label]) => (
                <label className="form-check" key={key}>
                  <input type="checkbox" className="form-check-input" checked={form[key] !== false} onChange={(event) => setForm({ ...form, [key]: event.target.checked })} />
                  <span className="form-check-label">{label}</span>
                </label>
              ))}
            </div>
          </section>

          <section className="pay-section">
            <div className="pay-section-head">
              <h3>Increases</h3>
              <button type="button" className="btn btn-sm btn-light" onClick={() => addLine("increase")}>Add increase</button>
            </div>
            <p className="form-text">OT/rest/holiday are priced on Art. 1 wage (basic + allowances), not basic alone. Enter OT start/end times to auto-split day (+35%) vs night (+70%) using Cairo sunset/sunrise. Rest-day work opens a compensatory day-off credit that must be approved before lock. Holiday can be cash (×2) or compensatory day off. SI exclusions: transport/meal/housing/car/fuel/clothing within the 30% Law 148 cap.</p>
            {errors.increases && <div className="invalid-feedback d-block">{errors.increases}</div>}
            <div className="pay-lines">
              {form.increases.map((line, index) => {
                const rule = increaseRule(catalog, line.category);
                const priced = (preview?.increases || []).find((item) => item.category === line.category && item.reason?.startsWith?.((line.reason || "").trim().slice(0, 12)));
                const previewLine = (preview?.increases || []).find((item, itemIndex) => itemIndex === index) || priced;
                return (
                <div className="pay-line" key={`increase-${index}`}>
                  <select aria-label="Increase type" className="form-select" value={line.category} onChange={(event) => updateLine("increase", index, { category: event.target.value, quantity: "", amount: "" })}>
                    {optionGroups(catalog.increases).map((group) => (
                      <optgroup key={group.name} label={group.name}>
                        {group.items.map((item) => <option key={item.category} value={item.category}>{item.label}</option>)}
                      </optgroup>
                    ))}
                  </select>
                  {rule?.quantity_unit ? (
                    <input aria-label={UNIT_LABELS[rule.quantity_unit]} type="number" min="0.01" max={rule.max_quantity || undefined} step={rule.quantity_unit === "hours" ? "0.25" : "0.5"} className="form-control" placeholder={UNIT_LABELS[rule.quantity_unit]} value={line.quantity} onChange={(event) => updateLine("increase", index, { quantity: event.target.value })} />
                  ) : (
                    <input aria-label="Increase amount" type="number" min="0.01" step="0.01" className="form-control" value={line.amount} onChange={(event) => updateLine("increase", index, { amount: event.target.value })} />
                  )}
                  <input aria-label="Increase reason" className="form-control" placeholder="Reason" value={line.reason} onChange={(event) => updateLine("increase", index, { reason: event.target.value })} />
                  <button type="button" className="btn btn-sm btn-outline-danger" onClick={() => removeLine("increase", index)}>Remove</button>
                  <div className="pay-line-flags">
                    {rule?.quantity_unit ? (
                      <input aria-label="Work date" type="date" className="form-control" value={line.work_date || ""} onChange={(event) => updateLine("increase", index, { work_date: event.target.value })} />
                    ) : (
                      <input aria-label="Days or hours" className="form-control" placeholder="30/30 Days or 7 Hours" value={line.worked || ""} onChange={(event) => updateLine("increase", index, { worked: event.target.value })} />
                    )}
                    {rule?.quantity_unit === "hours" && (
                      <>
                        <input aria-label="OT start time" type="time" className="form-control" value={line.start_time || ""} onChange={(event) => updateLine("increase", index, { start_time: event.target.value })} />
                        <input aria-label="OT end time" type="time" className="form-control" value={line.end_time || ""} onChange={(event) => updateLine("increase", index, { end_time: event.target.value })} />
                      </>
                    )}
                    {line.category === "holiday" && (
                      <select aria-label="Holiday compensation" className="form-select" value={line.compensation_mode || "cash"} onChange={(event) => updateLine("increase", index, { compensation_mode: event.target.value })}>
                        <option value="cash">Cash premium (Art. 129)</option>
                        <option value="compensatory_day">Alternative day off</option>
                      </select>
                    )}
                    <label className="form-check">
                      <input type="checkbox" className="form-check-input" checked={line.taxable} onChange={(event) => updateLine("increase", index, { taxable: event.target.checked })} />
                      <span className="form-check-label">Taxed</span>
                    </label>
                    <label className="form-check">
                      <input type="checkbox" className="form-check-input" checked={line.insurable} onChange={(event) => updateLine("increase", index, { insurable: event.target.checked })} disabled={rule?.quantity_unit && !catalog.si_excludable_categories?.includes?.(line.category) && !increaseRule(catalog, line.category)?.si_excludable} />
                      <span className="form-check-label">Insured</span>
                    </label>
                    {rule?.quantity_unit && <span className="payslip-reason">{previewLine?.amount != null ? formatMoney(previewLine.amount, settings.currency) : "Calculated from Art. 1 wage (Art. 121/129)"}</span>}
                    {preview?.statutory_reference_wage != null && rule?.quantity_unit && index === 0 && (
                      <span className="payslip-reason">OT/rest/holiday reference wage {formatMoney(preview.statutory_reference_wage, settings.currency)}</span>
                    )}
                    {rule?.legal_basis && <span className="payslip-reason">{rule.legal_basis}</span>}
                    {previewLine?.statutory_detail && <span className="payslip-reason">{previewLine.statutory_detail}</span>}
                    {(errors[`increases.${index}.amount`] || errors[`increases.${index}.quantity`] || errors[`increases.${index}.reason`] || errors[`increases.${index}.worked`] || errors[`increases.${index}.category`]) && (
                      <span className="invalid-feedback d-block">{errors[`increases.${index}.amount`] || errors[`increases.${index}.quantity`] || errors[`increases.${index}.reason`] || errors[`increases.${index}.worked`] || errors[`increases.${index}.category`]}</span>
                    )}
                  </div>
                </div>
                );
              })}
            </div>
            {preview?.si_exclusion && (
              <p className="form-text">
                SI exclusions: included {formatMoney(preview.si_exclusion.insurable_allowances, settings.currency)} · excluded {formatMoney(preview.si_exclusion.excluded_allowances, settings.currency)} · max {Math.round(Number(preview.si_exclusion.exclusion_rate || catalog.si_exclusion_rate || 0.3) * 100)}% of {formatMoney(preview.si_exclusion.reference_wage, settings.currency)} = {formatMoney(preview.si_exclusion.max_exclusion, settings.currency)}
              </p>
            )}
          </section>

          <section className="pay-section">
            <div className="pay-section-head">
              <h3>Deductions</h3>
              <button type="button" className="btn btn-sm btn-light" onClick={() => addLine("deduction")}>Add deduction</button>
            </div>
            <p className="form-text">Absence, unpaid leave, half days, lateness, and early leave are calculated from the basic salary and come off before social insurance and salary tax. A penalty is a number of days of basic wage, and the month cannot exceed five days. Social insurance is 11% of the insurable wage. Salary tax uses the annual brackets. Every line needs a reason.</p>
            {errors.deduction_lines && <div className="invalid-feedback d-block">{errors.deduction_lines}</div>}
            <div className="pay-lines">
              {form.deduction_lines.map((line, index) => {
                const rule = deductionRule(catalog, line.category);
                const priced = (preview?.deduction_lines || []).find((item) => item.category === line.category && item.reason === line.reason.trim());
                return (
                <div className="pay-line" key={`deduction-${index}`}>
                  <select aria-label="Deduction type" className="form-select" value={line.category} onChange={(event) => updateLine("deduction", index, { category: event.target.value })}>
                    {optionGroups(catalog.deductions).map((group) => (
                      <optgroup key={group.name} label={group.name}>
                        {group.items.map((item) => <option key={item.category} value={item.category}>{item.label}</option>)}
                      </optgroup>
                    ))}
                  </select>
                  {rule?.quantity_unit ? (
                    <input aria-label={UNIT_LABELS[rule.quantity_unit]} type="number" min="0.01" max={rule.max_quantity || undefined} step={rule.quantity_unit === "minutes" ? "1" : "0.5"} className="form-control" placeholder={UNIT_LABELS[rule.quantity_unit]} value={line.quantity} onChange={(event) => updateLine("deduction", index, { quantity: event.target.value })} />
                  ) : (
                    <input aria-label="Deduction amount" type="number" min="0.01" step="0.01" className="form-control" value={line.amount} onChange={(event) => updateLine("deduction", index, { amount: event.target.value })} />
                  )}
                  <input aria-label="Deduction reason" className="form-control" placeholder="Reason" value={line.reason} onChange={(event) => updateLine("deduction", index, { reason: event.target.value })} />
                  <button type="button" className="btn btn-sm btn-outline-danger" onClick={() => removeLine("deduction", index)}>Remove</button>
                  <div className="pay-line-flags">
                    {rule?.quantity_unit && <span className="payslip-reason">{priced ? formatMoney(priced.amount, settings.currency) : "Calculated from the basic salary"}{rule.reduces_wage ? " · before insurance and tax" : ""}</span>}
                    {rule?.legal_basis && <span className="payslip-reason">{rule.legal_basis}</span>}
                    {(errors[`deduction_lines.${index}.amount`] || errors[`deduction_lines.${index}.quantity`] || errors[`deduction_lines.${index}.reason`] || errors[`deduction_lines.${index}.category`]) && (
                      <span className="invalid-feedback d-block">{errors[`deduction_lines.${index}.amount`] || errors[`deduction_lines.${index}.quantity`] || errors[`deduction_lines.${index}.reason`] || errors[`deduction_lines.${index}.category`]}</span>
                    )}
                  </div>
                </div>
                );
              })}
            </div>
          </section>

          {previewSlip && (
            <Payslip
              payslip={previewSlip}
              currency={settings.currency}
              company={settings.company_name}
              employee={employees.find((item) => String(item.id) === String(form.employee_id))?.full_name || "This month"}
              period={`${MONTHS[Number(form.month) - 1] || ""} ${form.year}`}
              details={{
                employee_code: preview.profile?.employee_code,
                department: preview.profile?.department_name,
                job: preview.profile?.job_title,
                email: preview.profile?.email,
                kpi: preview.profile?.kpi_score,
                kpiAmount: preview.profile?.kpi_amount,
                kpiPay: preview.profile?.kpi_pay,
                leave: preview.profile?.annual_leave_balance,
              }}
            />
          )}
          {preview?.insurance_floor_applied && <p className="form-text">The wage is below the {form.year} minimum insurable wage, so insurance is calculated on that minimum.</p>}
          {preview?.insurance_ceiling_applied && <p className="form-text">Insurance is capped at the {form.year} maximum insurable wage. Tax still uses the taxable pay.</p>}

          <Field label="Payment status" htmlFor="payment-status" error={errors.payment_status}>
            <select id="payment-status" className="form-select" value="pending" disabled aria-describedby="payment-status-help">
              <option value="pending">Pending</option>
            </select>
            <p id="payment-status-help" className="form-text">Paid is only available after accountant approval, then Lock and Mark paid.</p>
          </Field>
          <Field label="Notes" htmlFor="payroll-notes" error={errors.notes}>
            <textarea id="payroll-notes" className="form-control" rows="2" value={form.notes} onChange={(event) => setForm({ ...form, notes: event.target.value })} />
          </Field>
        </form>
      </Modal>

      <Modal
        open={Boolean(payslipRecord)}
        title="Payslip"
        onClose={() => setPayslipRecord(null)}
        size="modal-xl modal-dialog-scrollable"
        footer={
          <>
            <button type="button" className="btn btn-light" onClick={() => setPayslipRecord(null)}>Close</button>
            <button type="button" className="btn btn-light" onClick={printPayslip}>Print</button>
            <button
              type="button"
              className="btn btn-light"
              onClick={async () => {
                try {
                  const result = await api.post(`/payroll/${payslipRecord.id}/email`, {});
                  notify(result.data?.message || `Payslip emailed to ${result.data?.to_email || "your email"}.`, "success");
                } catch (error) {
                  notify(error.message, "error");
                }
              }}
            >
              Email payslip
            </button>
            {(payslipRecord?.payment_status === "paid" || payslipRecord?.lifecycle_status === "paid") && (
              <button type="button" className="btn btn-primary" onClick={() => downloadRecordPdf(payslipRecord)}>Download PDF</button>
            )}
          </>
        }
      >
        {payslipRecord && (
          <Payslip
            payslip={payslipRecord.payslip}
            currency={settings.currency}
            company={settings.company_name}
            employee={payslipRecord.employee_name}
            period={`${MONTHS[payslipRecord.month - 1]} ${payslipRecord.year}`}
            details={recordDetails(payslipRecord)}
            paymentStatus={payslipRecord.payment_status}
            lifecycleStatus={payslipRecord.lifecycle_status}
          />
        )}
      </Modal>
    </>
  );
}

export default function Payroll() {
  const { user } = useAuth();
  if (user?.role === "employee" || user?.role === "team_leader") return <AgentPayslip />;
  return <PayrollDesk />;
}
