---
title: Consumption tax reform - CBS, IBS and the 2027 change
tags: [cbs, ibs, reforma-tributaria, pis, cofins, simples-nacional]
---

# Consumption tax reform (EC 132/2023, LC 214/2025)

Checked on 2026-12-28. This is the fastest-moving topic of the skill: reconfirm the
start date, rate and STF status before any answer that affects a price or a payment.

| Period | What is due |
| --- | --- |
| 2026 | Test year: CBS 0.9% and IBS 0.1% shown on invoices, not collected from who complies; PIS/Cofins in full |
| Jan and Feb 2027 | PIS/Cofins, IPI, ICMS and ISS continue |
| From 1 Mar 2027 | CBS replaces PIS/Cofins; IBS 0.1%; Selective Tax |
| 2027 and 2028 | CBS is the reference rate less 0.1 point |
| 2029 to 2032 | ICMS and ISS fall to 90, 80, 70 and 60% while IBS rises |
| 2033 | ICMS and ISS end |

- **Rate:** the Senate set the 2027 reference at 10.5% (Resolução 61/2026), so 10.4% is
  charged, plus 0.1% IBS.
- **Start date:** moved from January to 1 March 2027 by a single-judge STF ratification
  on 21/12/2026 (ADIs 8.053 and 8.071). The plenary has not confirmed it; it is in force
  until then. Invoice fields and other reporting duties were not waived.

## What changes for a company

- **Presumido:** 3.65% cumulative without credits becomes 10.4% with credits on
  purchases. A service company with few purchases pays more unless the price passes it
  on; a business client can credit it, a consumer cannot.
- CBS is charged on top of the price, not inside it. Restate contracts and proposals as
  "price plus taxes" and check the adjustment clause.
- **Simples:** CBS and IBS stay inside the DAS and the client credits only what was paid
  there. Opting out for CBS/IBS only is made per half year in set windows; for clients
  that are companies, simulate both `[confirm]` the window. From January 2027
  RBT12 and factor R use a new 12-month window (`company-taxes.md`).
- **Exporters:** exports are immune and credits are kept (LC 214 arts. 79 and 80).
- **Regulated professions** may have a 30% reduction with conditions (LC 214 art. 127).
- **Split payment** will separate the tax when the client pays; no official schedule was
  found. Working capital that today relies on tax collected but not yet paid shrinks.

## 2027 budget checklist

1. January and February with PIS/Cofins; March on with CBS and its credits.
2. IRPJ/CSLL with the 20% uplift if quarterly revenue passes R$ 1.25 million.
3. Minimum wage and INSS ceiling of the year.
4. Invoice system with CST and cClassTrib, tested before March.
5. Contracts that cross 1 March: who bears the difference.
6. In Simples, RBT12 and factor R recalculated with the 2027 window.
