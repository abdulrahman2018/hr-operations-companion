# PayCare payroll — independent production-readiness audit

**Date:** 2 December 2026  
**Scope:** Full payroll engine after LAW-04 / LAW-05 / LAW-06 remediation  
**Method:** Independent re-read of Labour Law 14/2025, Law 148/2019 + Decree 2437/2021, Law 7/2024 tax rules; code review; new positive/negative tests; preview↔store↔payslip↔approve reconciliation  
**Evidence:** `/tmp/payroll_production_readiness_evidence.json` · pytest **28/28** payroll readiness suite  
**Calculation reference:** `docs/PAYROLL_CALCULATION.md`  
**Constraint honored:** no real employee production payroll mutated; tests use local disposable fixtures only

---

## 1. Production-readiness decision

### Conditionally ready for **controlled finance pilot** — **not** bank-payment ready

| Gate | Status |
| --- | --- |
| Art. 121 OT premiums (+35% / +70%) | Pass |
| Art. 1 OT wage basis (أجر, not basic alone) | Pass |
| Automated day/night classification from clock times | Pass (Cairo approx table) |
| Rest-day cash + compensatory day tracking | Pass |
| Holiday cash vs alternative day off | Pass |
| SI exclusion eligibility + **30%** cap (Law 148) | Pass |
| Finalize blocked on pending compensatory credits / statutory errors | Pass |
| Preview = stored = payslip = approved figures | Pass (automated) |
| Accountant approval before lock/pay | Pass |
| Finance pilot period + record tagging | Pass (authorized below) |
| Bank transfers blocked during pilot | Pass |
| Accountant review screen + approval snapshot | Pass |
| Period finance reconciliation report | Pass |
| Legal rates registry with effective dates | Pass (`GET /api/payroll/legal-rates`) |
| NOSI / licensed accountant certification of live rates | **Open — required before bank pay** |
| Astronomical night window / multi-city sunset | Residual risk (approx table) |

**Decision:** Authorized for a **controlled finance pilot** only. Real bank transfers remain disabled until the accountant checklist in §7 is completed and documented (`payroll_pilot_checklist_complete=1` and `payroll_bank_transfers_enabled=1`).

### Finance pilot authorization (2 December 2026)

| Control | Setting / behaviour |
| --- | --- |
| Pilot mode | `payroll_pilot_mode=1` (default on) |
| Designated period | **2027-03** (`payroll_pilot_year` / `payroll_pilot_month`) |
| Record identity | `is_pilot=true`, notes tagged `[FINANCE PILOT]`, UI badge |
| Finalize scope | Lock/pay **only** allowed for the designated pilot period while pilot mode is on |
| Bank transfers | `payroll_bank_transfers_enabled=0`; `POST /api/payroll/bank-transfer` returns **409**; Mark paid sets `payment_channel=pilot_authorization_no_bank` |
| Accountant review | `GET /api/payroll/<id>/accountant-review` + UI review modal before approval |
| Approval audit | Who / when / note + `accountant_approval_snapshot` of approved figures |
| Freeze | Approved/locked/paid cannot edit/delete without reopen + reason + audit event |
| Period recon | `GET /api/payroll/finance-reconciliation?year=&month=` |
| Rate traceability | `GET /api/payroll/legal-rates` |

**Outstanding conditions before ending the pilot / enabling bank pay**

1. Accountant completes the checklist in §7 and documents sign-off.  
2. Set `payroll_pilot_checklist_complete=1` only after that documentation.  
3. Only then may `payroll_bank_transfers_enabled=1` be turned on.  
4. Clear or schedule all pending compensatory leave credits for the pilot period.  
5. Keep pilot-period reconciliation report on file for finance.

---

## 2. Independent legal assessment

### 2.1 Labour Law No. 14 of 2025

| Topic | Statute | Prior code | Finding this audit | Action |
| --- | --- | --- | --- | --- |
| OT day / night | Art. 121: ≥ wage +35% / +70% on original hourly wage | Multipliers 1.35 / 1.70 | Correct | Kept |
| Wage basis | Art. 121 uses **أجر**; Art. 1 defines أجر = basic + variable | Used **basic only** | **Non-compliant underpayment risk** | **Fixed:** `statutory_reference_wage()` |
| Night | Art. 1: sunset–sunrise | Manual category only | Incomplete | **Fixed:** auto-split from `start_time`/`end_time` + Cairo table |
| Rest day | + like day’s wage **and** compensatory day next week | Cash only; time-off “HR process” | Incomplete | **Fixed:** credits + lock gate |
| Holiday | Art. 129: + مثلى الأجر **or** alternative day off | Cash ×2 only | Incomplete | **Fixed:** `compensation_mode` cash \| compensatory_day |
| Hourly divisor | Not in Arts 117–123 / 129 | 30×8=240 policy | Acceptable if documented in contracts | Documented |

**Sources:** Official Gazette Law 14/2025 (ETA PDF); Art. 1 / 121 / 129 texts (fahmqanon / gazette).

### 2.2 Social Insurance Law 148 / Decree 2437/2021

| Topic | Rule | Finding |
| --- | --- | --- |
| Exclusion cap | Art. 53 ER: excluded allowances ≤ **30%** of contribution wage | Implemented (prior remediation incorrectly assumed 25%) |
| 25% figure | UHIA Law 2/2018 | Separate scheme — not applied to NOSI |
| Representation | Not excludable | Enforced |
| Rates / caps | 11% / 18.75%; year caps in engine | Unchanged; still hardcoded (not live NOSI tables) |

### 2.3 Income tax (Law 7/2024 amending Law 91/2005)

Brackets, collapse thresholds, personal exemption 20,000 — prior vectors still hold (e.g. 10,000 basic → net 8,302.50). Not re-litigated; regression green.

---

## 3. Risks resolved in this audit

1. **Statutory OT wage basis** → Art. 1 reference wage (basic + variable lines).  
2. **Day/night automation** → clock interval split vs Cairo sunrise/sunset table.  
3. **Compensatory time-off** → `CompensatoryLeaveCredit` + approval API; rest-day always; holiday optional.  
4. **Finalize guard** → lock/pay blocked if pending credits or statutory re-validation fails (local + remote snapshot).

---

## 4. Test execution evidence

### Automated (local SQLite / TESTING)

| Suite | Result |
| --- | --- |
| `test_egypt_statutory_pay.py` | Pass |
| `test_payroll_production_readiness.py` (new) | Pass — wage basis, night split, compensatory lock gate, preview↔store |
| `test_payroll_lines.py` / `rules` / `phase1` / `reconciliation` | Pass |
| **Total this gate** | **28 passed / 0 failed** |

### Reconciliation checks covered

- Preview net / SI / tax / gross == stored payroll  
- Payslip net == stored net  
- Approved record figures unchanged vs create  
- Multiple salary structures (basic-only, allowances+absence, OT with COLA+clock split, holiday+rest_day)

### Not run against production payment rows

Per instruction: no mutation of real employee payroll / production payment records.

---

## 5. Financial reconciliation summary

For tested fixtures, amounts reconcile across:

`/api/payroll/calculate` → create → `payslip` → approve  

Within **0.02 EGP** tolerance on net, SI, tax, and gross.

---

## 6. Outstanding risks

| ID | Risk | Severity | Mitigation |
| --- | --- | --- | --- |
| R1 | Cairo sunset/sunrise table is approximate | Medium | Replace with location/date ephemeris or published Ministry table; keep clock override |
| R2 | Compensatory credit ≠ leave calendar booking | Medium | Ops process: after `scheduled`, create leave request |
| R3 | Live Supabase policy JSON still stale (1.5/1.75) | Low | Calculator ignores it; delete or update to avoid confusion |
| R4 | Hardcoded SI caps / tax bands not gazette-loaded | Medium | Accountant verifies annually; load verified tables before cutover |
| R5 | Remote line items still snapshot-heavy | Low | Accept for pilot; enrich child tables later |

---

## 7. Accountant approval requirements (before bank pay)

1. Confirm employment contracts state the **240-hour** monthly divisor (or adopt another documented divisor).  
2. Confirm which recurring allowances form **Art. 1 variable wage** for OT (system includes all non-statutory increase lines).  
3. Sample-check 3–5 slips: OT with evening hours in winter vs summer (night split).  
4. Confirm every rest-day work in the period has an **approved/scheduled** compensatory credit.  
5. Confirm SI exclusions ≤ 30% and categories are contractually eligible.  
6. Sign accountant approval in-app **before** lock/pay (already enforced).  
7. Do **not** rely on UHIA 25% for NOSI contribution wage.

---

## 8. Totals (audit trail)

| Wave | Cases | Pass | Fail |
| --- | --- | --- | --- |
| Original Dec-2 audit | 62 (live+pytest) | 59 | 3 (LAW-04/05/06) |
| First remediation | +statutory tests + disposable remote | Gaps closed; SI% corrected to 30% | — |
| **This independent readiness audit** | **28 pytest** | **28** | **0** |
| **Finance pilot safeguards** | **+4** (`test_payroll_finance_pilot.py`) | **4** | **0** |
| **Combined payroll gate after pilot auth** | **30** | **30** | **0** |

LAW-04 / LAW-05 / LAW-06 remain closed. Finance pilot is authorized with bank transfers off. Residual items are operational/ephemeris/certification — not missing premium formulas.

---

## 9. Files touched

### Readiness remediation
- `backend/app/services/egypt_payroll.py` — Art. 1 wage basis, night split, compensatory specs  
- `backend/app/utils/validators.py` — expand OT from times; require rest-day dates  
- `backend/app/services/payroll.py` / `remote_payroll.py` — credits sync, finalize guards  
- `backend/app/models/leave_policy.py` — `CompensatoryLeaveCredit`  
- `backend/app/services/leaves.py` + `routes/leaves.py` — list/decide credits  
- `backend/app/models/payroll_ops.py` + `schema.py` — persist work_date / times / mode  
- `frontend/src/pages/Payroll.jsx` — times + holiday compensation UI  
- `backend/tests/test_payroll_production_readiness.py`

### Finance pilot authorization
- `backend/app/services/pilot_payroll.py` — pilot config, review package, recon, legal rates  
- `backend/app/constants.py` / `settings.py` — pilot defaults; TESTING disables period lock  
- `backend/app/models/payroll.py` / `schema.py` — `is_pilot`, `payment_channel`, approval snapshot  
- `backend/app/routes/payroll.py` — `/pilot`, `/legal-rates`, `/finance-reconciliation`, `/bank-transfer`, `/accountant-review`  
- `frontend/src/pages/Payroll.jsx` — pilot banner, accountant review modal, recon report  
- `backend/tests/test_payroll_finance_pilot.py`  
- `docs/PAYROLL_CALCULATION.md` / this report

---

## Verified baseline vector (unchanged)

EGP 10,000 basic, 2026, no extras: Employee SI 1,100.00 · Employer SI 1,875.00 · Tax 592.50 · Martyr 5.00 · **Net 8,302.50**
