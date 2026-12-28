---
title: Company taxes - regimes, quarterly tax, quotas, late payment, declarations
tags: [irpj, csll, lucro-presumido, simples-nacional, quotas, darf, dctfweb, exportacao]
---

# Company taxes

Checked on 2026-12-28 unless marked `[confirm]`. Law table: `sources.md`.

## Contents

- Regimes
- Lucro Presumido: the quarter
- Presumption uplift (LC 224/2025, LC 239/2026)
- Quotas and their interest
- Late payment
- Simples Nacional
- Calendar and declarations
- Exported services
- Comparing regimes

## Regimes

| Regime | Who | IRPJ/CSLL base | Watch |
| --- | --- | --- | --- |
| MEI | Listed activities, low annual limit `[confirm]` | Fixed monthly DAS | One company, one employee; regulated professions excluded |
| Simples Nacional | Up to R$ 4.8 million/year | Revenue, one DAS | Annex, factor R, exclusion for debts |
| Lucro Presumido | Up to R$ 78 million in the previous year | Presumed % of revenue | Taxes revenue even in a loss |
| Lucro Real | Mandatory above that and for listed cases | Adjusted accounting profit | Losses and credits count; heavier bookkeeping |

The Presumido option is made by paying the first or only quota of the first period of
the year and holds for the whole year (Lei 9.430 art. 26). Decide before that payment.

## Lucro Presumido: the quarter

1. Revenue of the quarter by activity, on the cash or accrual basis the company
   adopted for the year. Never mix the two; on the cash basis tie each receipt to its
   invoice.
2. Presumed base = revenue x percentage.

   | Activity | IRPJ | CSLL |
   | --- | --- | --- |
   | Commerce, industry, cargo transport | 8% | 12% |
   | Services in general, regulated professions, intermediation, rental | 32% | 32% |
   | Passenger transport | 16% | 12% |
   | Fuel resale | 1.6% | 12% |

3. Add 100% of financial income, capital gains and other income.
4. IRPJ = 15% of the base + 10% of the part above R$ 20,000 x months of the period
   (R$ 60,000 in a full quarter). CSLL = 9%.
5. Subtract tax withheld at source, with the statement that proves it.

Service companies with annual revenue up to R$ 120,000 may use 16% for IRPJ, but not
regulated professions; crossing the limit makes the difference due.

Check by hand: services, R$ 300,000 in the quarter. Base 96,000. IRPJ 14,400 + 3,600 =
18,000. CSLL 8,640.

## Presumption uplift (LC 224/2025, LC 239/2026)

Applies only to revenue above R$ 5 million a year, checked as R$ 1.25 million per
quarter. Unused limit carries to later quarters of the same year and the fourth
quarter redoes the annual check. Financial income and capital gains do not count
toward the limit. Several activities share the limit by revenue.

| Period | IRPJ uplift | CSLL uplift |
| --- | --- | --- |
| 2026 Q1 | 10% | none |
| 2026 Q2 to Q4 | 10% | 10% (annual CSLL limit R$ 3.75 million in 2026) |
| 2027 Q1 | 20% | 10% to February, 20% from March; apportionment not regulated `[confirm]` |
| 2027 Q2 on | 20% | 20% |

The uplift multiplies the percentage: 32% becomes 35.2% (2026) or 38.4% (2027).
Constitutional actions are pending at the STF and, on 14/12/2026, none had suspended
it; injunctions bind only their parties.

## Quotas and their interest

Lei 9.430 art. 5, extended to CSLL by art. 28. Each tax is split on its own.

- Single payment by the last business day of the month after the quarter, or up to
  three equal monthly quotas due on the last business day of the three months after it.
- No quota below R$ 1,000. Tax below R$ 2,000 is a single payment.
- Interest is Selic from the first day of the **second** month after the quarter to the
  month before payment, plus 1% in the payment month:

| Quarter closes | Quota 1 | Quota 2 | Quota 3 |
| --- | --- | --- | --- |
| March | April, 0 | May, 1% | June, Selic of May + 1% |
| June | July, 0 | August, 1% | September, Selic of August + 1% |
| September | October, 0 | November, 1% | December, Selic of November + 1% |
| December | January, 0 | February, 1% | March, Selic of February + 1% |

DARF codes: IRPJ Presumido 2089; CSLL Presumido 2372. The period
on the DARF is the quarter's last day for all quotas. The quarter's last due date also
depends on the bank calendar: 31 December has no normal bank service, so the third quota
of the September quarter is due on 30/12 in 2026.

## Late payment

Lei 9.430 art. 61, on the original amount:

- fine of 0.33% per day from the day after the due date, capped at 20% (day 61);
- interest: Selic from the month after the due date to the month before payment, plus
  1% in the payment month. Interest does not apply to the fine.

A late quota carries both its quota interest and the late charges. Issue an updated
guide in Sicalc or DCTFWeb; do not pay an expired DARF at face value.

## Simples Nacional

Effective rate = (RBT12 x nominal rate - deduction) / RBT12, applied to the month's
revenue. The 12-month window changed (LC 214/2025 art. 517):

| Month assessed | Window of RBT12 and of the payroll |
| --- | --- |
| Up to December 2026 | the 12 months before the month assessed |
| From January 2027 | the 12 months before the month that **precedes** it: January 2027 uses December 2025 to November 2026 |

Factor R = payroll of the window / RBT12. Payroll includes salaries,
pró-labore, employer INSS and FGTS actually paid. At 28% or more, the listed
intellectual services use Annex III; below, Annex V. Raising pró-labore to reach 28%
costs INSS and IRRF: compare the total and only for real work done.

The script holds the five annex tables for 2018 to 2026 and for 2027 and 2028, when only
the sixth-bracket rate falls 0.1 point; `--year` is required. It refuses first-year
companies and warns above the R$ 3.6 million sublimit. PGDAS-D is the official
calculation.

By law, from 2027 industry in general moves to Annex I; Annex II stays only for goods
whose IPI is kept under ADCT art. 126. IPI continues in January and February 2027 by the
STF order, and no guidance was found on the Simples annex or on the 2027 tables for those
two months `[confirm]` in PGDAS-D.

## Calendar and declarations

| Item | Due |
| --- | --- |
| DAS (Simples) | day 20 of the next month |
| INSS and payroll IRRF through DCTFWeb | day 20 of the next month |
| PIS/Cofins (Presumido) | day 25 of the next month `[confirm]` |
| IRPJ/CSLL quarter | last business day of the next month, or quotas |
| DCTFWeb with MIT | last business day of the next month |
| Withholding on dividends, code 1841 | last business day of the second ten-day period of the next month |
| ISS | municipal calendar |

On a non-business day the payroll INSS and IRRF in DCTFWeb move **earlier** and the DAS
moves **later**. For any other item use the date on the guide.

- **MIT** is the DCTFWeb module that replaced the old DCTF program for IRPJ, CSLL,
  PIS/Cofins, IPI and others. IRPJ/CSLL are declared once, in the last month of the
  quarter; quota guides come from that declaration. Payments are not entered in it.
- A declared debt is a confession. A payment without declaration stays unallocated.
- ECD (accounting) and ECF (tax) are annual `[confirm]` dates.

## Exported services

- **PIS/Cofins** (until they end): not due when the service is for a person or company
  resident abroad **and** the payment brings in foreign currency. Receipt in reais in
  Brazil can qualify, and so can funds legally kept abroad (Lei 11.371/2006); an
  intermediary must act as agent of the foreign client. Keep the chain
  contract, invoice, exchange contract or statement, and bank credit (SC Cosit 160/2024,
  179/2025, 34/2026).
- **ISS:** not due on exports, unless the service is developed in Brazil and its result
  is verified here (LC 116/2003 art. 2). Cities read "result" differently.
- **CBS/IBS:** exports are immune; the test becomes foreign resident plus consumption
  abroad (LC 214/2025 arts. 79 and 80).
- **IRPJ/CSLL:** due normally. Convert revenue at the rate required for its recognition
  date and book the exchange difference separately `[confirm]` with the accountant.
- An invoice in foreign currency to the client does not replace the NFS-e.
- An expense reimbursed by the client is revenue unless contract and documents show it
  was paid in the client's name; ask the accountant before leaving it out.

## Comparing regimes

Compare the full year and the partner together: company taxes, payroll cost of
pró-labore, withholding on profits, compliance cost. Use the same revenue in every
column, show the break-even, and test revenue and margin 20% up and down. Rule of thumb
for services: Presumido taxes 32% of revenue, so Lucro Real can win when the real margin
is lower. From 2027 rebuild the comparison with CBS (`consumption-tax-reform.md`).
