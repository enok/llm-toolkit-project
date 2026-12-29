---
name: brazil-traffic-fines
description: Find, verify and decide Brazilian traffic fines (multas de trânsito) - locate them in bank apps, mail, Senatran/SNE and the issuing agency, read the notification and its photo, compute 20%/40% discounts, CNH points and statutory deadlines, then recommend paying, paying and appealing, or appealing (defesa prévia, JARI, CETRAN). Use for "multa", "infração", "auto de infração", "notificação de autuação/penalidade", "cadê a foto da multa", "vale a pena recorrer", "pontos na CNH" or indicating the driver. Not for tax fines or late charges (brazil-accounting-tax) or contract penalties.
license: MIT
metadata:
  author: llm-toolkit-project
  version: "1.0.0"
---

# Brazil traffic fines

Turn "I got a fine" into a verified list, an evidence check and a pay-or-appeal
decision before the deadline. Legal information, not legal advice: say so once,
and suggest a lawyer when a licence suspension is at stake. Answer in the
user's language.

## Contract

1. **Facts from the notification, not from the amount.** An amount only narrows
   the category: several infractions cost the same. Never name an infraction, or
   warn of a suspension, until the code and description have been read.
2. **Read-only until told otherwise.** Never press "Reconhecer cometimento da
   infração", pay, indicate a driver or file anything. Acknowledging gives up the
   defence and the appeal. Show the draft or the exact action and get a yes
   (`rules/external-write-authorization.md`, `rules/human-comment-reply-gate.md`).
3. **Truth only.** Draft a defence from facts the user confirms and documents
   that exist. Never invent an alibi, a signage defect or a driver.
4. **Personal data stays out of shared files:** plate, Renavam, CNH, CPF, auto
   number and photo go only to the user's own records.
5. **Law is perishable.** The references carry a verification date. Re-open the
   official source for any rule the decision depends on. Fine-appeal sites
   publish wrong amounts and invented rule changes; do not rely on them.

## Workflow

1. **Collect.** Search mail, the user's bills and bank-app screenshots, rental
   company notices (a rental's fine is charged to the card plus a fee), then the
   official record. See [sources-and-portals.md](references/sources-and-portals.md).
   Merge duplicates only by auto number (AIT). A bank entry without an AIT joins a
   notice only if agency, due date and amount all agree; otherwise it is a separate,
   unidentified fine. Never adjust a multiplier to make two entries match.
   Keep late-payment charges and tax penalties, also called "multa", in a separate
   list.
2. **Read each record:** AIT, code, description, agency, place, date and time,
   notification dates, deadlines, equipment number, agent id, photo, remarks.
3. **Compute** with the script; do not do dates or cents by hand:

   ```bash
   python3 scripts/fine_calc.py \
     --category gravissima --multiplier 3 --infraction 2026-03-02 \
     --na-issued 2026-03-20 --np-issued 2026-06-10 --due 2026-07-20 --today 2026-06-25
   ```

   It prints the amounts, the 30-day and 180/360-day checks and the days left.
   Points in 12 months: `python3 scripts/fine_calc.py points gravissima gravissima media`
   (`--ear` for a driver with paid activity). List only infractions that count: one
   with its own suspension (over 50% above the limit, alcohol) stays out of the sum.
   Add `--defence-filed` when a defesa prévia was filed on time: the limit is then 360
   days, not 180. A failed check on a camera fine is a lead, not a conclusion, because
   the term may run from the agency's knowledge. Windows: `py -3`.
4. **Check the evidence** with
   [evidence-and-defence.md](references/evidence-and-defence.md): the notices, then the
   place on dated street imagery, then the user's own records for that hour.
5. **Decide** with the table below and give one recommendation per fine.
6. **Record** the decision, the dates and what was not verified; offer reminders
   a week before each deadline.

## Two beliefs to correct

- **"No photo, no proof" is wrong.** CTB art. 280 par. 2 accepts the agent's
  declaration as proof. A missing photo matters when the notice says that
  automatic equipment detected the infraction.
- **"If I pay I cannot appeal" is wrong for the 20% discount.** Payment does not
  waive the appeal (art. 284 par. 2), and a successful appeal refunds it
  (art. 286 par. 2). Only the 40% discount requires giving up defence and appeal.

## Decision table

| Situation | Recommend |
| --- | --- |
| Evidence is sound, the user agrees it happened | 40% discount through SNE, by the due date |
| A concrete defect or doubt with better than a 25% chance (money test below), and cash allows | Pay with 20% off **and** appeal: keeps the discount and the right to a refund |
| A concrete defect, cash is tight | Appeal by the deadline without paying; it has suspensive effect. State that the discount may be lost if the appeal fails |
| Doubt that needs the file | Request the AIT copy and image now, decide at least 5 days before the deadline; an information request does not extend it |
| NA issued over 30 days after the infraction, or NP over 180 days (360 with a timely defence) | Raise that ground first: in the defesa prévia while it is open, else in the appeal |
| Leve or média, no other infraction in 12 months | The written warning is mandatory (art. 267): no fine, no points. Claim it if a fine was issued instead |
| Someone else was driving, the indication term is open | Indicate the real driver, with that person's signature |
| Points reach the limit, or the infraction itself suspends | Do not acknowledge; get legal advice before the deadline |

Money test: paying 20% off and appealing beats the 40% discount only when the chance of
winning is above 25%, for any amount (it risks 20% of the full value to recover 80%).
It ignores points; say so when they are near the limit.

An appeal with only "there is no photo" or "I do not remember" is weak: say so.

## Output

```text
<n>. <infraction> - <agency> - <date time> - <place>
   Full: R$ x | 20%: R$ y | 40%: R$ z | Points: n
   Deadlines: defence <date/closed> | driver <date/closed> | appeal and discount <date>
   Evidence: photo yes/no, equipment <id>, agent <id>, remarks
   Recommendation: <one action> by <date>, because <reason>
   Not verified: <items>
```

## Reference files

| File | Read it for |
| --- | --- |
| [law-and-deadlines.md](references/law-and-deadlines.md) | Amounts, points, suspension limits, time limits, discounts, each with its article |
| [sources-and-portals.md](references/sources-and-portals.md) | Where fines and photos are, and portal traps |
| [evidence-and-defence.md](references/evidence-and-defence.md) | What the evidence must show, grounds, templates |

## Known pitfalls

- An unidentified bank entry was merged into a known notice by assuming a x3
  multiplier, which hid a third fine. Keep it separate until its record is read.
- The minimum terms are floors: when the notice prints a later deadline, that date rules.
- A gravíssima x3 amount was read as speeding over 50% and a suspension warning
  went out; the record showed driving on channelizing marks, same amount, no
  suspension. Read the code first.
- A message offering a discount by Pix or link is a scam until the same fine shows in
  the Senatran portal or the agency's site. Pay only a slip issued there.
- A draft mixed with internal notes gets filed as it is. Keep one clean file per filing
  and put notes elsewhere.
- "The marking may not exist" was kept open until street imagery showed it a few metres
  from the number given. Check the place before calling a ground promising.
- Bank apps show the amount already reduced by 20%. The full value is in Senatran.
- The Senatran page keeps the previous record on screen when only the URL
  changes. Go back to the list, open the item, and match the AIT before reading.
