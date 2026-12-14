# PayCare — Direct Operations Management Overview

> **Purpose:** explain how PayCare supports day-to-day operations and management decisions. This is an operational view, not a developer component map.
>
> **Source basis:** current `main` branch README and Flask blueprint registration. The diagram reflects capabilities documented in the repository; it does not imply a Workday integration or bank-payment connection.

## 1. Management overview

```mermaid
flowchart TB
    LEAD["Direct Operations Management<br/>Organisation oversight and decisions"]

    subgraph CONTROL["Management and access"]
      SA["Super Admin"]
      HR["HR Admin"]
      TL["Team Leader"]
      EMP["Employee self-service"]
      ACCESS["Role-based access<br/>and approval controls"]
      SA --> ACCESS
      HR --> ACCESS
      TL --> ACCESS
      EMP --> ACCESS
    end

    LEAD --> CONTROL

    subgraph PEOPLE["People lifecycle"]
      REC["Recruitment and vacancies"]
      HIRE["Hire and onboarding"]
      DIR["Employee directory<br/>and employment history"]
      PERF["Performance reviews<br/>and improvement plans"]
      LEARN["Training, skills<br/>and career development"]
      BENEFIT["Benefits and compensation reviews"]
      DOCS["Employee documents<br/>and approvals"]
      REC --> HIRE --> DIR
      DIR --> PERF
      DIR --> LEARN
      DIR --> BENEFIT
      DIR --> DOCS
    end

    subgraph DAILY["Daily workforce operations"]
      PLAN["Headcount and workforce planning"]
      ROSTER["Schedules and workforce calendar"]
      TIME["Attendance, lateness<br/>and overtime"]
      LEAVE["Leave requests, balances<br/>and coverage"]
      CASES["Grievances, service cases<br/>and equipment issues"]
      PLAN --> ROSTER --> TIME
      TIME <--> LEAVE
      DIR -. workforce records .-> PLAN
    end

    subgraph PAY["Payroll and financial controls"]
      INPUTS["Approved employee, time,<br/>leave and allowance data"]
      CALC["Payroll calculation<br/>and reconciliation"]
      REVIEW["Review and approval"]
      ACCOUNT["Accountant approval"]
      LOCK["Lock payroll"]
      PAID["Record payment status<br/>and issue payslips"]
      INPUTS --> CALC --> REVIEW --> ACCOUNT --> LOCK --> PAID
      TIME --> INPUTS
      LEAVE --> INPUTS
      BENEFIT -. approved compensation changes .-> INPUTS
    end

    subgraph COMMS["Communication and support"]
      NOTIFY["In-app notifications"]
      CHAT["Workplace Chat"]
      EMAIL["Email delivery<br/>(when SMTP is configured)"]
      AI["Optional role-scoped AI assistant"]
    end

    subgraph INSIGHT["Management visibility"]
      DASH["Organisation dashboard"]
      EXEC["Executive HR overview"]
      ANALYTICS["HR analytics"]
      REPORTS["Operational reports"]
    end

    ACCESS --> PEOPLE
    ACCESS --> DAILY
    ACCESS --> PAY
    ACCESS --> COMMS

    PEOPLE --> DASH
    DAILY --> DASH
    PAY --> DASH
    PEOPLE --> EXEC
    DAILY --> EXEC
    PAY --> EXEC
    EXEC --> ANALYTICS
    DASH --> REPORTS
    ANALYTICS --> LEAD
    REPORTS --> LEAD
    NOTIFY -. alerts and decisions .-> LEAD
    CHAT -. coordination .-> DAILY
    EMAIL -. notifications and payslips .-> EMP
    AI -. authorized HR questions .-> DIR
```

## 2. How the operating cycle works

```mermaid
flowchart LR
    A["Plan<br/>Headcount and staffing needs"]
    B["Organise<br/>Recruit, onboard and schedule"]
    C["Operate<br/>Attendance, leave and daily coverage"]
    D["Control<br/>Review exceptions and approvals"]
    E["Pay and develop<br/>Payroll, performance and training"]
    F["Measure<br/>Dashboards, analytics and reports"]
    A --> B --> C --> D --> E --> F
    F -->|"Management decisions and corrective actions"| A
```

## 3. Supporting technology (secondary view)

```mermaid
flowchart LR
    UI["React web application<br/>Management and employee screens"]
    API["Flask API<br/>Authentication, RBAC and workflows"]
    DB[("Supabase Auth<br/>PostgreSQL operational data")]
    STORE[("Private Supabase Storage<br/>Employee and enrollment documents")]
    AI["Optional local Ollama"]
    MAIL["SMTP email service<br/>if configured"]

    UI -->|"Session-based API requests"| API
    API -->|"Server-side service access"| DB
    API -->|"Authorized signed-download flow"| STORE
    API -. optional inference .-> AI
    API -. queued email .-> MAIL
```

## 4. What management can oversee

| Management area | PayCare capability |
|---|---|
| Workforce availability | Headcount, departments, team leaders, weekly schedules and workforce calendar |
| Daily execution | Attendance, lateness, overtime, leave, coverage and correction workflows |
| Hiring and retention | Vacancies, candidate pipeline, interviews, offers, onboarding and employment history |
| Performance and capability | Review cycles, appraisals, PIPs, recognition, training, skills and career plans |
| Employee administration | Benefits, compensation reviews, documents, grievances, cases and equipment issues |
| Payroll control | Payroll preparation, reconciliation, approvals, accountant approval, locking, payment-status recording and payslips |
| Management reporting | Organisation dashboard, Executive HR Overview, HR Analytics and operational reports |
| Communication | Notifications, Workplace Chat and configured email delivery |

## 5. Important boundaries

- **Workday:** no live Workday connection is documented. PayCare may sit alongside an existing HRIS, but this repository does not establish an integration.
- **Bank payments:** marking a payroll record paid records the payment status; it does not transfer money or create a bank payment.
- **Analytics:** metrics whose source data is unavailable must remain labelled unavailable, not presented as zero or estimated.
- **AI:** the assistant is optional and role-scoped; its availability depends on the configured local model / fallback behaviour.
- **Permissions:** the diagram represents management visibility, not unrestricted access. API permissions and approval rules determine what each role can view or change.
- **IT Service Desk:** a dedicated Jira-style IT ticketing module is not included in this management diagram because the current `main` README and registered Flask blueprints do not confirm it as part of this repository release.

## 6. Executive message

**PayCare connects workforce planning, people administration, daily operations, payroll control and management reporting in one role-controlled operating platform.** Its value to operations management is the ability to follow work from planning through execution and approval to measurable outcomes, while keeping sensitive employee and payroll information permission-controlled.
