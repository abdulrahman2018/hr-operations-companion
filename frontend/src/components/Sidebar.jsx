import { NavLink } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const LINKS = [
  { to: "/", label: "Dashboard", icon: "bi-grid-1x2", roles: ["super_admin", "hr_admin", "team_leader", "employee"] },
  { to: "/payroll", label: "Payroll", icon: "bi-wallet2", roles: ["super_admin", "hr_admin", "team_leader", "employee"], section: "Payroll" },
  { to: "/lines-of-business", label: "Lines of business", icon: "bi-diagram-2", roles: ["super_admin"] },
  { to: "/employees", label: "Employees", icon: "bi-people", roles: ["super_admin", "hr_admin", "team_leader"] },
  { to: "/departments", label: "Departments", icon: "bi-diagram-3", roles: ["super_admin", "hr_admin"] },
  { to: "/team-leaders", label: "Team Leaders", icon: "bi-person-badge", roles: ["super_admin", "hr_admin"] },
  { to: "/org-chain", label: "Team structure", icon: "bi-diagram-3-fill", roles: ["super_admin"] },
  { to: "/attendance", label: "Attendance", icon: "bi-clock-history", roles: ["super_admin", "hr_admin", "team_leader", "employee"] },
  { to: "/schedules", label: "Schedules", icon: "bi-calendar-week", roles: ["super_admin", "hr_admin", "team_leader", "employee"] },
  { to: "/workforce-calendar", label: "Company Workforce Calendar", icon: "bi-building", roles: ["super_admin", "hr_admin", "team_leader", "employee"] },
  { to: "/leaves", label: "Leave", icon: "bi-calendar2-check", roles: ["super_admin", "hr_admin", "team_leader", "employee"] },
  { to: "/leave-calendar", label: "Leave calendar", icon: "bi-calendar3", roles: ["super_admin", "hr_admin", "team_leader", "employee"] },
  { to: "/recruitment", label: "Recruitment", icon: "bi-briefcase", roles: ["super_admin", "hr_admin"], section: "People" },
  { to: "/onboarding", label: "Onboarding", icon: "bi-person-check", roles: ["super_admin", "hr_admin"] },
  { to: "/offboarding", label: "Offboarding", icon: "bi-box-arrow-right", roles: ["super_admin", "hr_admin"] },
  { to: "/performance", label: "Performance", icon: "bi-graph-up", roles: ["super_admin", "hr_admin"] },
  { to: "/training", label: "Training", icon: "bi-mortarboard", roles: ["super_admin", "hr_admin"] },
  { to: "/documents", label: "Documents", icon: "bi-file-earmark-text", roles: ["super_admin", "hr_admin"] },
  { to: "/benefits", label: "Benefits", icon: "bi-heart-pulse", roles: ["super_admin", "hr_admin"] },
  { to: "/expenses", label: "Expenses", icon: "bi-receipt", roles: ["super_admin", "hr_admin", "team_leader", "employee"] },
  { to: "/self-service", label: "Self-service", icon: "bi-person-lines-fill", roles: ["super_admin", "hr_admin", "team_leader", "employee"] },
  { to: "/manager", label: "Manager", icon: "bi-people", roles: ["super_admin", "hr_admin", "team_leader"] },
  { to: "/disciplinary", label: "Disciplinary", icon: "bi-exclamation-diamond", roles: ["super_admin", "hr_admin"] },
  { to: "/grievances", label: "Grievances", icon: "bi-shield-exclamation", roles: ["super_admin", "hr_admin"] },
  { to: "/lifecycle", label: "Lifecycle", icon: "bi-arrow-left-right", roles: ["super_admin", "hr_admin"] },
  { to: "/sites", label: "Sites", icon: "bi-geo-alt", roles: ["super_admin", "hr_admin"] },
  { to: "/workforce", label: "Workforce planning", icon: "bi-people-fill", roles: ["super_admin", "hr_admin"] },
  { to: "/equipment", label: "Equipment", icon: "bi-laptop", roles: ["super_admin", "hr_admin"] },
  { to: "/schedule-ops", label: "Schedule templates", icon: "bi-calendar2-range", roles: ["super_admin", "hr_admin"] },
  { to: "/cases", label: "Cases", icon: "bi-inbox", roles: ["super_admin", "hr_admin", "team_leader", "employee"] },
  { to: "/notifications", label: "Notifications", icon: "bi-bell", roles: ["super_admin", "hr_admin", "team_leader", "employee"] },
  { to: "/help", label: "Help & policies", icon: "bi-question-circle", roles: ["super_admin", "hr_admin", "team_leader", "employee"], section: "Support" },
  { to: "/profile", label: "My Profile", icon: "bi-person-circle", roles: ["super_admin", "hr_admin", "team_leader", "employee"] },
  { to: "/allowances", label: "Allowances", icon: "bi-cash-coin", roles: ["super_admin", "hr_admin"], section: "Administration" },
  { to: "/reconciliation", label: "Reconciliation", icon: "bi-arrow-left-right", roles: ["super_admin", "hr_admin"] },
  { to: "/discrepancies", label: "Discrepancy center", icon: "bi-exclamation-diamond", roles: ["super_admin", "hr_admin"] },
  { to: "/reports", label: "Reports", icon: "bi-bar-chart-line", roles: ["super_admin", "hr_admin", "team_leader"] },
  { to: "/users", label: "Users", icon: "bi-person-gear", roles: ["super_admin"] },
  { to: "/applications", label: "Applications", icon: "bi-person-plus", roles: ["super_admin"] },
  { to: "/settings", label: "Settings", icon: "bi-sliders", roles: ["super_admin"] },
];

export default function Sidebar({ open, onNavigate }) {
  const { user, settings } = useAuth();
  const links = LINKS.filter((link) => link.roles.includes(user?.role)).map((link) => (
    link.to === "/payroll" && (user?.role === "employee" || user?.role === "team_leader")
      ? { ...link, label: "Payslip" }
      : link
  ));

  return (
    <aside className={`sidebar ${open ? "open" : ""}`}>
      <div className="brand">
        <span className="brand-mark">HR</span>
        <div>
          <strong>{settings.company_name || "HR Management System"}</strong>
          <small>People operations</small>
        </div>
      </div>
      <nav className="side-nav">
        {links.map((link, index) => {
          const previous = links[index - 1];
          const heading = link.section && link.section !== previous?.section ? link.section : null;
          return (
            <span key={link.to}>
              {heading && <div className="side-section">{heading}</div>}
              <NavLink
                to={link.to}
                end={link.to === "/"}
                className={({ isActive }) => `side-link ${isActive ? "active" : ""}`}
                onClick={onNavigate}
              >
                <i className={`bi ${link.icon}`} aria-hidden="true" />
                <span>{link.label}</span>
              </NavLink>
            </span>
          );
        })}
      </nav>
    </aside>
  );
}
