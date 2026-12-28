---
title: Bookkeeping, reconciliation, month close and statements
tags: [partidas-dobradas, conciliacao, balancete, dre, balanco, fechamento]
---

# Bookkeeping and month close

The reconciliation categories were adapted in our own words from the finance plugin of
`anthropics/knowledge-work-plugins` (Apache-2.0).

## Principles

- **Entity:** company money is not the partner's money. Each transfer between them is a
  pró-labore, profit, loan, capital or reimbursement, with a document.
- **Accrual:** record revenue when earned and expense when incurred. Cash basis is a tax
  option for Presumido and Simples; it does not replace the accounting.
- **Double entry:** debits equal credits. Assets and expenses grow by debit; liabilities,
  equity and revenue by credit.
- **Standards:** NBC TG 1002 for revenue up to R$ 4.8 million a year (balance sheet,
  income statement, retained earnings); NBC TG 1001 up to R$ 78 million (adds changes in
  equity, cash flow, notes).

## Frequent entries

| Event | Debit | Credit |
| --- | --- | --- |
| Service invoiced | Clients | Service revenue |
| Foreign receipt above the booked value | Bank | Clients; exchange gain |
| Quarterly IRPJ/CSLL | Income tax expense | IRPJ/CSLL payable |
| Quota paid with interest | IRPJ/CSLL payable; financial expense | Bank |
| Pró-labore | Pró-labore expense | Pró-labore payable; INSS and IRRF withheld |
| Employer INSS | Payroll charges | INSS payable |
| Profit distributed | Retained profits | Bank or partners payable |
| Installment plan accepted | Tax payable | Installments, current and long term |
| Loan received | Bank | Loans, current and long term |

Loan principal is never an expense, a card bill payment is not a second expense, and tax
installments are not the tax of the month.

## Reconciliation

1. Bank balance at the date against ledger balance at the same date, per account.
2. Match by date, amount and counterparty. Classify what is left:
   **timing** (clears by itself), **adjustment** (needs an entry: fee, interest, error,
   duplicate), **investigate** (no document yet).
3. Bring both sides to one adjusted balance. A difference is explained or reported,
   never forced with a plug entry.
4. Age the open items; the same item two months running is a process problem.

Also reconcile: revenue in the invoices x revenue in the tax base x bank receipts;
taxes payable x DCTFWeb x receipts; partner withdrawals x records; export invoices x
exchange contracts.

## Month close

1. Collect: bank and card statements, invoices issued and received, exchange contracts,
   tax guides with receipts, payroll, contracts signed, loans and installments.
2. Reconcile accounts and classify every partner transfer.
3. Accrue taxes, payroll, interest, depreciation, prepaid items.
4. Review the trial balance: negative cash, clients in credit, old suspense items,
   revenue without tax.
5. Compare with last month and with the budget; explain what moved and why.
6. Send the accountant one package with a list of doubts, not loose files.

## Reading the statements

- **Income statement (DRE):** revenue - taxes on revenue = net revenue; - costs and
  expenses = operating profit; +/- financial result; - IRPJ/CSLL = net profit.
- Profit is not cash: tax quotas, loan principal, withdrawals and late clients explain
  the gap. Build the bridge from profit to change in cash.
- Set tax aside when the revenue arrives. In Presumido the quarter's IRPJ/CSLL falls due
  one to three months later.
- Watch: months of cash, current ratio, share of one client, tax as % of revenue, debt
  service against operating cash.
