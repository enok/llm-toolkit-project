---
title: Where fines and photos are, and how to read the portals
tags: [brazil, traffic-fines, senatran, sne, detran, portals]
---

# Sources and portals (observed 2026-12)

## Where to look

| Source | Gives | Misses |
| --- | --- | --- |
| Bank app vehicle section | Amount with 20% off, due date, "municipal" or "estadual" | Infraction, photo, full value |
| Mail | Rental-company notices with the NA attached, SNE messages | Fines sent on paper |
| Senatran portal / Carteira Digital de Trânsito app | Every Renainf fine by driver or vehicle, all dates, NA and NP as PDF | Some agency files |
| Issuing agency (city, Detran, DER, PRF) | AIT copy, images, appeal filing | Fines of other agencies |

The agency on the record receives the defence. A city fine is not appealed at the
Detran.

## Senatran portal

`https://portalservicos.senatran.serpro.gov.br` > Infrações > Consultar Minhas
Infrações > Por Infrator or Por Veículo. It needs a gov.br sign-in, which the
user does. Default filter: unpaid, last two years.

- Open the item: full value, NA and NP dates, deadlines for defence, driver
  indication, appeal and discount.
- **Notificações > Notificação de Autuação** downloads a PDF. Its "Registro
  fotográfico" box holds the photo, if one exists. Check "Número do equipamento",
  "Identificação do agente" and "Observações" in the same PDF.
- **Pagamento** lists the discounts. Opening the menu is safe; "Reconhecer
  Cometimento da Infração" is not.
- Changing the filter can fail on an invisible CAPTCHA. Do not retry or work
  around it; ask the user to run that filter.
- Close the tab when done and do not download the same notice twice.

## Extract the photo

```bash
pdftotext -layout notice.pdf -
pdfimages -list notice.pdf     # the header logo is always there; a photo is an extra jpeg
pdfimages -j notice.pdf img
```

An empty box and only the logo in the list means no photo in the notice. The
agency may still hold one: ask.
