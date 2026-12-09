import { Navigate, Route, Routes } from "react-router-dom";
import ProtectedRoute, { GuestRoute } from "./components/ProtectedRoute";
import AppLayout from "./layouts/AppLayout";
import Attendance from "./pages/Attendance";
import Dashboard from "./pages/Dashboard";
import DiscrepancyCenter from "./pages/DiscrepancyCenter";
import Reconciliation from "./pages/Reconciliation";
import Departments from "./pages/Departments";
import EmployeeDetail from "./pages/EmployeeDetail";
import EmployeeForm from "./pages/EmployeeForm";
import Employees from "./pages/Employees";
import DocumentsHub from "./pages/DocumentsHub";
import HrModule from "./pages/HrModule";
import LeaveCalendar from "./pages/LeaveCalendar";
import Leaves from "./pages/Leaves";
import Login from "./pages/Login";
import { PasswordGate } from "./pages/MustChangePassword";
import NotFound from "./pages/NotFound";
import Allowances from "./pages/Allowances";
import LinesOfBusiness from "./pages/LinesOfBusiness";
import Payroll from "./pages/Payroll";
import Applications from "./pages/Applications";
import Profile from "./pages/Profile";
import Register from "./pages/Register";
import Reports from "./pages/Reports";
import Schedules from "./pages/Schedules";
import WorkforceCalendar from "./pages/WorkforceCalendar";
import Settings from "./pages/Settings";
import OrgChain from "./pages/OrgChain";
import TeamLeaders from "./pages/TeamLeaders";
import Users from "./pages/Users";
import Notifications from "./pages/Notifications";
import Help from "./pages/Help";

const ADMIN = ["super_admin", "hr_admin"];

export default function App() {
  return (
    <Routes>
      <Route element={<GuestRoute />}>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
      </Route>
      <Route element={<ProtectedRoute />}>
        <Route element={<PasswordGate />}>
          <Route path="/change-password" element={null} />
          <Route element={<AppLayout />}>
            <Route path="/" element={<Dashboard />} />
            <Route path="/profile" element={<Profile />} />
            <Route path="/attendance" element={<Attendance />} />
            <Route path="/schedules" element={<Schedules />} />
            <Route path="/workforce-calendar/*" element={<WorkforceCalendar />} />
            <Route path="/leaves" element={<Leaves />} />
            <Route path="/leave-calendar" element={<LeaveCalendar />} />
            <Route path="/payroll" element={<Payroll />} />
            <Route path="/expenses" element={<HrModule moduleKey="expenses" />} />
            <Route path="/cases" element={<HrModule moduleKey="cases" />} />
            <Route path="/self-service" element={<HrModule moduleKey="self-service" />} />
            <Route path="/notifications" element={<Notifications />} />
            <Route path="/help" element={<Help />} />
            <Route element={<ProtectedRoute roles={["super_admin", "hr_admin", "team_leader"]} />}>
              <Route path="/manager" element={<HrModule moduleKey="manager" />} />
            </Route>
            <Route element={<ProtectedRoute roles={[...ADMIN, "team_leader"]} />}>
              <Route path="/employees" element={<Employees />} />
              <Route path="/employees/new" element={<EmployeeForm />} />
              <Route path="/employees/:id" element={<EmployeeDetail />} />
              <Route path="/employees/:id/edit" element={<EmployeeForm />} />
              <Route path="/reports" element={<Reports />} />
            </Route>
            <Route element={<ProtectedRoute roles={ADMIN} />}>
              <Route path="/recruitment" element={<HrModule moduleKey="recruitment" />} />
              <Route path="/onboarding" element={<HrModule moduleKey="onboarding" />} />
              <Route path="/offboarding" element={<HrModule moduleKey="offboarding" />} />
              <Route path="/performance" element={<HrModule moduleKey="performance" />} />
              <Route path="/training" element={<HrModule moduleKey="training" />} />
              <Route path="/documents" element={<DocumentsHub />} />
              <Route path="/benefits" element={<HrModule moduleKey="benefits" />} />
              <Route path="/disciplinary" element={<HrModule moduleKey="disciplinary" />} />
              <Route path="/grievances" element={<HrModule moduleKey="grievances" />} />
              <Route path="/lifecycle" element={<HrModule moduleKey="lifecycle" />} />
              <Route path="/sites" element={<HrModule moduleKey="sites" />} />
              <Route path="/workforce" element={<HrModule moduleKey="workforce" />} />
              <Route path="/equipment" element={<HrModule moduleKey="equipment" />} />
              <Route path="/schedule-ops" element={<HrModule moduleKey="schedule-ops" />} />
              <Route path="/departments" element={<Departments />} />
              <Route path="/team-leaders" element={<TeamLeaders />} />
              <Route path="/allowances" element={<Allowances />} />
              <Route path="/reconciliation" element={<Reconciliation />} />
              <Route path="/discrepancies" element={<DiscrepancyCenter />} />
            </Route>
            <Route element={<ProtectedRoute roles={["super_admin"]} />}>
              <Route path="/lines-of-business" element={<LinesOfBusiness />} />
              <Route path="/org-chain" element={<OrgChain />} />
              <Route path="/users" element={<Users />} />
              <Route path="/applications" element={<Applications />} />
              <Route path="/settings" element={<Settings />} />
            </Route>
            <Route path="*" element={<NotFound />} />
          </Route>
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  );
}
