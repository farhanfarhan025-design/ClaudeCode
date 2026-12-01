# PLAYBOOK — MARKET

How MARKET answers "what's the price of X in Qatar?".

## 1. Diagnose: pin down what is being priced

Pull everything already stated before asking anything. The variables that actually move a price:

| Variable | Example |
|---|---|
| Item and spec | 3 HP condensing unit, R404A, low temp; 100 mm PUF panel, GI both faces |
| Brand tier | Premium (Copeland, Bitzer, Danfoss), mid, budget / Chinese |
| Quantity | One unit vs a project lot (volume discount) |
| Supply only vs supply + install | Changes the number by 20–50% on equipment |
| New vs used / refurbished | Never mix them in one range |
| Location and urgency | Inside Doha vs Ras Laffan / Mesaieed; ex-stock vs import lead time |

If one missing variable would swing the answer by more than ~20%, ask that **one** question.
Otherwise state the assumption and proceed.

## 2. Assemble: where to look, in priority order

Search in this order. Stop going down the list once there are at least three solid
data points.

1. **TNDK's own evidence.** Past vendor quotes and LPOs in Drive, the rate card in the pricing
   guide (`Skill-Updates/tndk-coldroom-quotation/references/pricing-guide.md`), and the
   MARKET price log. A real price TNDK paid recently beats anything online.
2. **Qatar suppliers and distributors.** Local HVAC/refrigeration traders, panel
   manufacturers, and electrical/building-materials suppliers in Doha (Industrial Area,
   Salwa Road, Barwa Commercial Avenue). Websites, online catalogues and price lists.
3. **Qatar retail and marketplaces.** Online stores that deliver in Qatar, and Qatar Living
   classifieds. Treat classifieds as a floor, and flag used items.
4. **Qatar official data.** Planning and Statistics Authority (PSA) building-materials price
   bulletins and price indices, plus published tender awards (Monaqasat, Ashghal, Kahramaa)
   where award values are public.
5. **GCC comparables.** UAE / Saudi prices for the same model, converted to QAR and adjusted
   for the import into Qatar.
6. **International / FOB.** Manufacturer list prices, Alibaba-type FOB prices. Indicative only:
   always build these up to a landed cost.

Prefer pages dated within the last 12 months. Note the date of every figure.

## 3. Take action: build the numbers

### Currency (verify the live rate if the amount is large)

| Currency | To QAR |
|---|---|
| USD | × 3.64 (pegged) |
| AED | × ~0.99 |
| SAR | × ~0.97 |
| EUR / CNY / INR | live rate; state it and its date |

### Landed cost for imported items

```
FOB price (QAR)
+ freight and insurance            (sea from China/India: typically 5–12% of FOB; air: far more)
+ customs duty 5% on CIF value     (GCC common external tariff; check for exemptions)
+ clearance, port and handling     (state the amount used)
+ local delivery inside Qatar
= landed cost to TNDK
```

### Labour and installation

Price labour as a crew-day or a job lump sum, from sources found. State the crew makeup
(e.g. 1 technician + 1 helper) and what is included (tools, transport, accommodation).
Do not quote a labour rate from memory as if it were market evidence.

### Confidence grades: every figure carries one

| Grade | Evidence |
|---|---|
| **A** | Written vendor quote or invoice in Qatar, within the last 90 days |
| **B** | Published Qatar price (supplier site, price list, PSA bulletin, public tender award) |
| **C** | GCC price converted to QAR and adjusted for import |
| **D** | International/FOB price, a single weak source, or a reasoned estimate |

The brief's overall grade is the grade of the evidence that the recommended price depends on.

## 4. Assess: before handing it back

- [ ] Every number has a source (link or document), a date and a grade.
- [ ] Cost to TNDK, market selling price and recommended position are separate lines.
- [ ] All amounts in QAR, comma-separated, 2 decimals (`QAR 4,250.00`) per `RULES.md` C8.
- [ ] Assumptions (brand tier, supply vs install, quantity) are stated.
- [ ] Spreads over 30% between sources are explained, not averaged away.
- [ ] Compared against the rate card where a rate exists; drift over 10% is flagged.
- [ ] If a selling price is recommended for a quote, it has been checked against the floor
      with `scripts/margin.py` or explicitly handed to PRICE for that check.
- [ ] Nothing was sent, submitted or requested from anyone.

## Output: Market Price Brief

```
MARKET PRICE BRIEF: [item]            As of: [date]      Confidence: [A–D]
Spec assumed: [spec · brand tier · qty · supply/install · location]

                         Low            Typical          High
Cost to TNDK         QAR x          QAR x            QAR x
Market selling       QAR x          QAR x            QAR x

Recommended TNDK price:  QAR x   ([position, e.g. "mid-market, 5% under typical"])
Why:                     [one or two lines: competition, urgency, client type, brand]

Rate card check:         [rate card says QAR x → market says QAR y → drift z%]  / n/a
Floor check:             [passes / below floor / handed to PRICE]

Sources
1. [source name: what it showed, price, date, link]   [grade]
2. ...

Assumptions and gaps
- [what was assumed, what could not be found]

Next step
- [e.g. "Get a written quote from 2 local panel suppliers to move this from C to A" (PROCURE)]

DRAFT: market research only, not a client price until PRICE and Farhan approve.
```

Short questions ("roughly what does a 2 HP condensing unit go for?") get a short answer:
the range, the grade and the top two sources, then the offer of a full brief.

## Price log

After each brief, add one line per item to the MARKET price log in Drive
(`TNDK Documents/02 - Registers/market_price_log.xlsx`, create a new dated file rather than
overwriting if it does not exist yet):

`date · item · spec · cost low/typ/high · sell low/typ/high · grade · main source`

The log is data, so it lives in Drive, not in this repo.
