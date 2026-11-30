# HR Operations Companion  
### A plain-language guide for decision makers

**What this document is**  
A clear explanation of the HR system: what it does, who it is for, how it works with **Workday**, and what **Supabase** means in everyday terms. It is written for people who buy and run HR operations—not for software engineers.

**What this document is not**  
It is not a technical installation manual, not a legal certificate, and not a claim that Workday should be removed.

---

## 1. The one-sentence offer

**This system is a local Egypt operations companion that sits beside Workday.**  
Workday remains the official enterprise HR system. This application handles day-to-day people operations that teams need on the ground—schedules, attendance, Egyptian leave and payroll controls, team structure, and reconciliation—without replacing Workday as the system of record.

Think of it as:

| System | Role |
| --- | --- |
| **Workday** | The official corporate HR backbone (worker records, organisation, employment status, and enterprise processes your company already trusts) |
| **This HR companion** | The Egypt operations desk beside Workday: shifts, punches, leave workflows, local payroll calculation and review, team leaders, and file-based comparison with Workday exports |

**It is a complement, not a replacement.**

---

## 2. Why a companion exists at all

Large companies often already have Workday. That does not mean every operational need on an Egypt contact-centre floor is easy to run from Workday alone every hour of every day.

Typical gaps a companion fills:

1. **Local shift reality** — Saturday–Friday weeks, overnight shifts, and a firm 12-hour rest rule between shifts.  
2. **Team-leader ownership** — Who leads which agents, with history when someone moves teams.  
3. **Egyptian rules in practice** — Leave and payroll shaped around Egyptian labour and insurance practice used in this product (always subject to your HR and legal confirmation).  
4. **Fast operational screens** — Check-in, corrections, leave approval, payslips, and discrepancy review that supervisors and HR can use without waiting on a global change request.  
5. **Safe comparison with Workday** — Import a Workday payroll file, compare it with the local calculation, and review differences **without overwriting** Workday or locked pay figures.

If your organisation already invested in Workday, this product is designed to **protect that investment**, not compete with it.

---

## 3. Who uses it (four clear roles)

| Role | What they do in this system |
| --- | --- |
| **Super Admin** | Full control: users, settings, lines of business, team structure (Director → Agent), system backups access |
| **HR Admin** | Employees, attendance, leave, payroll, reconciliation, reports, team-leader reassignment |
| **Team Leader** | Own team only: see and manage their agents, schedules for the team, leave and attendance in scope, reports for their people |
| **Employee / Agent** | Own profile, attendance, leave, self-service, and personal payslip |

Permissions are checked on the server. Hiding a menu item is not enough—the API refuses actions the role is not allowed to perform.

---

## 4. What you can do today (business capabilities)

### People and organisation
- Shared **employee directory** (search, filters, photos, contact details where allowed).  
- **Team leaders** and assignment history (including change by BP / HR ID with a reason).  
- **Team structure** page for Super Admin: pick a team leader, see the team, and assign **Director, Manager, and Supervisor** in the reporting chain.  
- Departments and lines of business (with KPI percentage and amount paid at 100%).  
- People-operations registers: recruitment, onboarding, offboarding, performance, training, documents, benefits, expenses, disciplinary, lifecycle, letters.

### Time and attendance
- Weekly **schedules** (Saturday–Friday) with two common shift patterns and a **12-hour rest** check.  
- Check-in / check-out, lateness and early-leave grace, absences, overtime visibility, Excel import, correction requests.  
- Door-card / swipe support through the API (matched by BP ID).

### Leave
- Leave requests, approval, rejection, cancellation of pending requests.  
- Leave calendar (month / week).  
- Egyptian leave categories as implemented in this product (annual tiers, casual, sick, maternity, examination, Hajj, public holidays, unpaid, half-day and hourly company permissions, and related rules).  
- Policy details should be reviewed by your HR/legal team before treating them as company policy.

### Payroll and money controls
- Monthly payroll with Egyptian social insurance, martyr contribution, and salary tax as calculated in this product.  
- Itemized increases and deductions with reasons.  
- Strong status flow: Draft → Submitted → Approved → accountant approval → Lock → Mark paid.  
- Reopen with a reason and segregation of duties (the person who did a step cannot simply undo their own step).  
- Payslips for administrators; employees/team leaders can open their own payslip by month and BP ID.  
- Allowance types with taxable / insurable flags.  
- **Reconciliation**: import a CSV/Excel file (including a **Workday file**), map columns, compare with the local calculation, and review discrepancies **without changing** the source file amounts or locked payroll.

### Access, safety, and audit
- Secure sign-in (see Supabase section below).  
- Forced password change after a temporary first password.  
- Activity log for sensitive actions.  
- In-app notifications (leave, corrections, document expiry reminders for admins).  
- Health check and SQLite backup API for Super Admin.

---

## 5. What “Supabase” means (without the jargon)

You do not need to know cloud databases to understand this part.

### Plain explanation
**Supabase** is a secure online service that stores the **shared** parts of the system—so the same people directory, login accounts, roles, team leaders, and weekly roster can be used as the company’s shared source for those items.

In everyday language:

| Everyday idea | What Supabase holds for this product |
| --- | --- |
| “Who is allowed to sign in, and as what role?” | Login accounts, roles, and passwords checked through Supabase Auth |
| “Who works here on the shared roster?” | Employee directory and team leaders |
| “What is this week’s shift plan?” | Weekly schedules |
| “Shared attendance list (when used remotely)” | Attendance records in the shared project |

The application’s **server** talks to Supabase.  
The **browser never receives** the powerful “master key.” That key stays only on the server. This is intentional: it keeps employee data safer.

### Why that matters to a buyer
- **One shared directory** for the people you treat as the live roster.  
- **Role-based sign-in** that matches how contact-centre agents and team leaders actually identify themselves (HR ID for agents; name for team leaders, as configured).  
- **Room to grow** toward a single cloud source of truth over time, without pretending the cutover is already finished.

### Honest current state (important for trust)
Today the product runs in a **hybrid** way:

- **Supabase** is used for sign-in (provisioned accounts), the shared directory, team leaders, dashboard headcounts, schedules, and related shared reads/writes already wired to it (including team-leader reassignment and reporting-chain assignments).  
- **Some operational modules** (for example parts of leave submission history, payroll calculation screens, notifications, and reconciliation files) still use a local database file on the server (**SQLite**) until a full cutover is approved and completed.

That hybrid design is deliberate for a controlled pilot: you can evaluate real workflows without forcing an overnight migration of every historical row into the cloud.

**Buying message:** you are investing in a system that already uses a modern shared cloud foundation for identity and the people roster, with a clear path to deepen that foundation—not a throwaway spreadsheet tool.

---

## 6. How this complements Workday (side-by-side)

### What Workday keeps (recommended ownership)
- Official worker identity and employment status  
- Corporate organisation and job structures Workday already governs  
- Enterprise HR processes your global HRIS team standardises  
- Anything your company has already certified as the legal / corporate system of record  

### What this companion owns operationally
- Local team-leader assignment and history  
- Director → Manager → Supervisor → Team Leader → Agent chain for operations visibility  
- Floor schedules and rest rules used in Egypt operations  
- Attendance punches, corrections, and door-log matching by BP ID  
- Leave request workflow and calendars used by local HR  
- Egyptian payroll **calculation and control workflow** inside this app  
- Comparison of a Workday **export file** against local figures  

### What “not a replacement” means in practice
- There is **no live Workday API takeover** in the current product.  
- Workday sync is designed to stay **off** until your IT/HRIS team approves a sandbox and field ownership.  
- Reconciliation imports a file and **compares**; it does **not** rewrite Workday.  
- Locked / paid payroll rows in this app are protected from casual edits.  
- The goal is **coexistence**: Workday remains authoritative where your enterprise says it must; this app accelerates Egypt operations beside it.

### Simple picture

```text
                 ┌──────────────────────────┐
                 │         Workday          │
                 │  Official worker & org   │
                 │  Enterprise HR record    │
                 └────────────▲─────────────┘
                              │
                     File export / future
                     approved read (optional)
                              │
                 ┌────────────┴─────────────┐
                 │   HR Operations Companion │
                 │  Teams • Schedules        │
                 │  Attendance • Leave       │
                 │  Egypt payroll controls   │
                 │  Reconciliation review    │
                 │  Supabase shared directory│
                 └──────────────────────────┘
```

---

## 7. Value for different stakeholders

### For HR leadership
- Visibility of teams and reporting chain (Director to Agent).  
- Controlled payroll workflow with accountant gate.  
- Discrepancy center when a Workday file and local calc disagree.  
- Audit trail of sensitive changes.

### For HR operations / HRIS
- Directory and team-leader management with history.  
- BP / HR ID based reassignment.  
- Schedules and attendance tools built for contact-centre patterns.  
- Clear role boundaries (Super Admin, HR Admin, Team Leader, Employee).

### For team leaders
- Focus on **their** people only.  
- Practical tools for schedules, attendance, leave, and team reports—without company-wide admin power.

### For agents / employees
- Simple sign-in with HR ID.  
- Own attendance, leave, profile, and payslip access.  
- First login forces a personal password change (temporary password is not kept forever).

### For IT / security reviewers
- Server-side role checks, HTTP-only session cookie, CSRF protection.  
- Supabase service key never exposed to the browser.  
- Row Level Security enabled on the Supabase project; the app server uses the service role carefully.  
- Activity logging; backup and recovery documentation for the local store.  
- Workday connection remains disabled until explicitly configured and approved.

---

## 8. What a purchase / pilot is really buying

You are not buying “another Workday.”  
You are buying:

1. **An Egypt-ready operations layer** for people, time, leave, and pay controls.  
2. **A Workday-friendly coexistence model** (file comparison now; optional future sandbox read later).  
3. **A shared cloud foundation (Supabase)** for identity and the live directory/roster.  
4. **Role-based access** that matches real floor structure (agents and team leaders).  
5. **A path**, not a cliff: hybrid today, deeper cloud cutover when your organisation is ready.

### Suggested pilot success criteria
- Super Admin and HR Admin can run directory, team structure, schedules, and leave/payroll review on agreed pilot people.  
- Team leaders only see their own team.  
- Agents can sign in, change temporary password, and use self-service.  
- A Workday payroll **file** can be imported and compared without changing Workday.  
- Stakeholders agree which fields Workday will always own vs which workflows stay in the companion.

---

## 9. Boundaries and honesty (builds trust)

Being clear protects both buyer and seller:

- This product’s Egyptian leave and payroll figures are **this project’s implementation**. They support operations; they do **not** by themselves certify legal compliance. Your HR and legal teams remain responsible for policy approval.  
- Workday is **not connected live** until you approve that work.  
- Some modules still use the local server database while Supabase already holds the shared directory and auth. A full single-database cutover is a planned stage, not a hidden claim.  
- Branding, Arabic UI, and enterprise Workday field mapping are roadmap / configuration items—not automatic.  
- Do not bulk-load unrelated historical local files into the live shared directory without a reviewed identity match (HR ID / BP ID).

Honesty here is part of the sales story: **this is a serious operations companion designed to sit beside Workday, not a magic replacement that pretends enterprise complexity does not exist.**

---

## 10. Closing pitch (you can paste this)

> We already run Workday as our official HR system. We are evaluating an **Egypt HR Operations Companion** that does not replace Workday. It complements it.  
>  
> The companion gives our local teams practical control over team structure, schedules, attendance, Egyptian leave and payroll review, and a safe comparison against Workday export files. Shared identity and the live people directory are backed by **Supabase**, a modern secure cloud data service, while operational controls remain under our roles: Super Admin, HR Admin, Team Leader, and Employee.  
>  
> Workday stays the system of record for the worker and organisation data our enterprise requires. This companion stays the desk beside Workday for Egypt day-to-day operations. That is the product we are asking leadership to pilot and buy: **not a replacement—a complement.**

---

## 11. Next conversation checklist (for sales / HRIS meetings)

1. Confirm Workday remains system of record for worker / org / status.  
2. Agree which Egypt operational workflows the companion will own in the pilot.  
3. Agree pilot population (prefer a controlled roster; avoid unreviewed bulk loads).  
4. Walk Super Admin through **Team structure** (Director / Manager / Supervisor) and Team Leaders.  
5. Walk HR through schedules, attendance, leave, payroll approval, and Workday-file reconciliation.  
6. Ask IT to review sign-in, roles, Supabase key handling, and the “Workday stays off until approved” rule.  
7. Write down success criteria and a cutover/roadmap date—only after pilot feedback.

---

*Document purpose: buyer and stakeholder understanding.  
Product positioning: complement to Workday.  
Cloud foundation for shared identity and directory: Supabase.  
Audience: decision makers who want clarity without underestimating operational complexity.*
