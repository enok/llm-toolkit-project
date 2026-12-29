---
name: brazil-accounting-tax
description: Brazilian accounting and company-tax knowledge for small companies and their owners. Use when the user asks about or sends contabilidade, contador, DARF, DAS, IRPJ, CSLL, PIS/Cofins, ISS, CBS/IBS, INSS, pró-labore, distribuição de lucros, Lucro Presumido, Simples Nacional, fator R, quotas, multa or juros, DCTFWeb, CND or certidão, certificado digital e-CNPJ, débitos na Receita, exportação de serviços, DRE, balancete or conciliação, wants a tax guide checked, a regime compared, a month closed or a message to the accountant prepared, even if the word accounting is never used. Not for filing returns, personal income-tax returns in detail, or other countries.
license: MIT
metadata:
  author: llm-toolkit-project
  version: "1.0.0"
---

# Brazilian accounting and company tax

Check, explain and prepare. The accountant (CRC) signs, files and answers for the
bookkeeping; the owner decides and pays. Answer in the user's language and keep the
official Portuguese name of each tax, guide and declaration.

## Contract

1. **Fix the facts first:** tax regime, activity, competence period (month or
   quarter), revenue split domestic/export, and what the document in hand says. Ask
   only for a fact that changes the answer; otherwise state the assumption.
2. **Date every rule.** Brazilian rates and deadlines change inside the year. The
   references were checked on 2026-12-28. For any rate, threshold, due date or code
   that affects a payment, confirm it in the official source in
   `references/sources.md` when the period is later than that check or the item is
   marked `[confirm]`. If it cannot be confirmed, say so next to the number.
3. **Compute with the script, not in prose:** `scripts/br_tax.py`. Show inputs,
   formula and result. Selic comes from the official table, never from memory.
4. **Never invent** an article, code, rate, court case or amount. An unreadable PDF
   or missing number is reported, not estimated.
5. **Look for the reason before calling a guide wrong.** Two guides for the "same"
   tax often differ because one consolidates periods, quotas or charges
   (`references/debts-and-certificates.md`, "Two guides disagree").
6. **Nothing is paid, filed, sent or marked paid by the agent.** Prepare the message
   or checklist and let the owner act. Paying twice is slow to recover; paying late
   costs 0.33% a day. When a due date is near and a doubt remains, say what is safe
   to pay now and what must wait for the accountant.
7. **Lawful planning only.** No simulated contracts, split companies, invented
   payroll or omitted revenue. Name the risk and the way to regularize.
8. **Protect the data.** CNPJ, CPF, amounts and statements stay out of web searches,
   shared repositories, examples and the knowledge base.

## Route

| Question | Read | Script |
| --- | --- | --- |
| IRPJ/CSLL of a quarter, quotas, late payment, Simples, declarations, exported services | `references/company-taxes.md` | `presumido`, `quotas`, `late`, `simples` |
| Pró-labore, profit distribution, 10% withholding, minimum income tax | `references/partners-and-payroll.md` | `dividends` |
| CBS, IBS, end of PIS/Cofins, 2027 budget | `references/consumption-tax-reform.md` | - |
| CND blocked, open debts, installment plan, guides that disagree, refund | `references/debts-and-certificates.md` | `late` |
| Company digital certificate (e-CNPJ, certificado digital A1) to renew or pay | `references/debts-and-certificates.md`, "Company digital certificate" | - |
| Journal entries, reconciliation, month close, DRE and balance sheet, documents to send | `references/bookkeeping-and-close.md` | - |
| Is this rule still valid, where did it come from | `references/sources.md` | - |

```bash
python3 scripts/br_tax.py presumido --year 2026 --quarter 3 --revenue services=300000
python3 scripts/br_tax.py quotas --tax 18000 --count 3 --selic-second-month <Selic % of month 2>
python3 scripts/br_tax.py simples --year 2026 --annex factor-r --rbt12 360000 --month-revenue 30000 --payroll12 100800
```

Windows: `py -3` in place of `python3`. Amounts are plain decimals (`12345.67`).

## Rules that are easy to get wrong

- **Quota interest:** quota 1 has none, quota 2 has 1%, quota 3 has the Selic of the
  second month after the quarter plus 1%. This is not a late fine.
- **Presumption uplift:** above R$ 1.25 million of revenue in the quarter the presumed
  percentages rise 10% in 2026 and **20% in 2027** (32% becomes 38.4% on the excess).
  Text written before 24/11/2026 still says 10%.
- **CBS starts on 1 March 2027, not 1 January:** PIS/Cofins remain due for January and
  February. The STF decision behind the date still awaits the plenary `[confirm]`.
- **Dividends:** above R$ 50,000 in a month from one company to one person, 10% is
  withheld on the **whole** amount, not on the excess.
- **Declared is confessed:** a tax in DCTFWeb that is not paid blocks the certificate
  without any assessment.
- **31 December** has no normal bank service: a due date at the end of the year falls on
  30 December in practice. Use the date printed on the guide.
- **Simples window:** from January 2027 RBT12 and factor R skip the month just before the
  one assessed.
- **Exported services** are free of PIS/Cofins and, usually, ISS, but **not** of
  IRPJ and CSLL.

## Output

For a check or calculation:

```text
Conclusion: <one sentence with amount and due date>
Inputs: <period, regime, base, source document>
Calculation: <script output, short>
Difference found: <none | amount and likely reason>
Confirm with the accountant: <short list>
Rule and date checked: <law, article, checked on>
```

A message to the accountant names company, tax, period and due date, attaches the
evidence, and asks one answerable question. It is a draft until the owner approves it
(`rules/human-comment-reply-gate.md`).
