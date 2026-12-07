# PayCare Egyptian payroll calculation

Last verified: **2 December 2026** (independent production-readiness audit).  
Engine: `backend/app/services/egypt_payroll.py`.  
This document describes the **application’s reading** of statute and company policy. It is **not** a legal certification.

## Wage bases

| Quantity | Formula | Source |
| --- | --- | --- |
| **Statutory reference wage (Art. 1 أجر)** | monthly **basic + variable wage elements** on the slip (non–Art. 121/129 increase lines + flat allowances). Art. 121/129 premiums themselves are excluded from their own base. | Labour Law 14/2025 Art. 1 (أجر = basic + variable) + Art. 121 (“أجر ساعة عمله الأصلية”) |
| Daily wage | reference wage ÷ 30 | Company policy (statute does not fix the divisor) |
| Hourly wage | reference wage ÷ (30 × 8) = ÷ 240 | Company policy |

**Independent finding:** pricing OT/rest/holiday from **basic alone** underpays the statutory minimum when variable elements exist. The engine now uses Art. 1 wage.

## Overtime and special days (Law 14/2025)

In force for private-sector workers from **1 September 2025** (Official Gazette 3 May 2025).

| Line | Input | Multiplier | Legal basis |
| --- | --- | --- | --- |
| `overtime` | hours (daytime) | **1.35** | Art. 121 |
| `overtime_night` | hours (night) | **1.70** | Art. 121; night = sunset–sunrise (Art. 1) |
| `rest_day` | days | **1.00** × daily wage **and** compensatory day off next week | Art. 121 |
| `holiday` | days | **2.00** × daily wage **or** alternative day off on written request | Art. 129 |

### Day/night classification

If `work_date`, `start_time`, and `end_time` are provided on an OT line, the engine **auto-splits** minutes into day vs night using a **Cairo approximate** mid-month sunrise/sunset table (`_CAIRO_SUN`). Intervals may cross midnight. Without times, the selected category (`overtime` / `overtime_night`) is used as-is.

Presence in the establishment must not exceed **12 hours** in a day (Art. 121). Soft monthly OT hour cap: **124**.

### Compensatory time-off

| Event | Cash | Time off |
| --- | --- | --- |
| Rest-day work | Always +1 × daily wage | **Always** opens a `CompensatoryLeaveCredit` due within 7 days of `work_date` (Art. 121) |
| Holiday work (`compensation_mode=cash`) | +2 × daily wage | None required |
| Holiday work (`compensation_mode=compensatory_day`) | **0** cash premium | Opens a pending compensatory credit (Art. 129) |

Credits: `GET /api/leaves/compensatory-credits`, decide via `POST /api/leaves/compensatory-credits/<id>/decision` (`approved` / `scheduled` / `taken` / `cancelled`).

**Lock and pay are blocked** while any credit for that payroll remains `pending`, and if re-validation finds statutory errors.

## Social insurance allowance exclusions (Law 148)

| Rule | Value | Source |
| --- | --- | --- |
| Exclusion cap | **30%** of contribution reference wage | Law 148 + Decree **2437/2021 Art. 53** |
| Excludable in app | transport, meal, housing, car, fuel, clothing | Art. 1 أجر الاشتراك lists |
| Not excludable | representation and all other categories | Law 148 excepts بدل التمثيل |
| UHIA 25% | **not** applied to NOSI payroll | Law 2/2018 (health insurance) |

## Tax and other statutory shares

Employee SI **11%**, employer **18.75%**, martyr **0.05%** of gross, personal exemption **20,000** (disability **30,000**), Law 7/2024 tax bands with collapse rules.

## Payslip / preview fields

- `statutory_reference_wage` — Art. 1 base used for OT/rest/holiday  
- `statutory_breakdown` — line-level legal arithmetic  
- `si_exclusion` — included vs excluded allowances  
- `compensatory_credits` — pending Art. 121/129 day-off obligations  

## Schema

SQLite: `compensatory_leave_credits` table (via `db.create_all`); `payroll_lines.work_date`, `start_time`, `end_time`, `compensation_mode` columns (additive migration in `schema.py`).  
Remote: credits and statutory metadata stored in `calculation_snapshot` JSON.

## Remaining risks

1. Cairo sunrise/sunset table is **approximate**, not a nautical almanac / location-specific service.  
2. Compensatory day-off is tracked and gated for finalize; it does **not** auto-create a leave request calendar entry.  
3. Supabase `overtime_policy_2026` legacy 1.5/1.75 multipliers remain unread.  
4. Figures are not NOSI- or accountant-certified for bank payment.
