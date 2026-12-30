# -*- coding: utf-8 -*-
"""Receivables from customers, as at 10-12-2026. HBK-BWTC-BEIL JV excluded at Farhan's instruction."""
import io

SP = "/tmp/claude-0/-home-user-ClaudeCode/f198eb8f-5169-5011-a0a8-bd4d87e7e71f/scratchpad"
q = lambda n: "{:,.2f}".format(n)

# client, project, contract, received, invoiced_unpaid, not_invoiced, note
ROWS = [
    ("Consolidated Contractors (CCC)", "Cold rooms \u2014 CCC Labor Camp", 253500, 152100, 76050, 25350,
     "THIRD INSTALMENT INVOICED 29-12 under INV-344 for 76,050, pitched on completion of the works on "
     "28-09, evidenced by DN-254 and completion certificate HO/TNDK/007 (with CCC for counter-signature). "
     "Same figure as INV-293 because both stages are 30% \u2014 the invoice warns it is not a duplicate. "
     "Only the 10% retention of 25,350 then remains, release condition still unknown. See OL-186."),
    ("M/s. Q Fish Trading", "Freezer room enlargement, 1,512 cbm", 150000, 120000, 30000, 0,
     "Complete and handed over 05-12 (HO/TNDK/004). INV-327 is a consolidated final invoice of 30,000 "
     "covering both remaining stages and replacing INV-321. Nothing further will be invoiced."),
    ("Al Mairqab Industrial Investment (Aalaf)", "Chiller room, civil works, SS shelving", 95000, 28500, 0, 66500,
     "30% advance paid 12-11 by crossed cheque (RCT-313). Their LPO delivery date of 17-11 has passed."),
    ("Oscar Prime Trading (2nd job)", "Five cold rooms", 170000, 119000, 0, 51000,
     "The 119,000 advice read “Pending Approval” and has never been confirmed on a statement. A further "
     "25,000 was instructed on 19-11-2026, also “Pending Approval” — not taken to received until the credit shows."),
    ("Bismi Group International", "Freezer room, preparation room, epoxy \u2014 CONTRACT", 110000, 110000, 0, 0,
     "SETTLED IN FULL 18-12 by RCT-336. Handed over 14-12 under HO/TNDK/006; warranty to 13-12-2027. "
     "NOTE: the settling cheque 00000264 is POST-DATED to 20-12-2026 and had not been presented when "
     "this was run \u2014 26,950 of 'received' across both Bismi rows is a cheque in hand, not cleared funds."),
    ("Bismi Group International", "Additional works \u2014 SEPARATE ORDER, NOT THE CONTRACT", 16950, 16950, 0, 0,
     "SETTLED IN FULL 18-12 by RCT-336. Invoiced 18,750 under INV-335 and settled at 16,950 after an "
     "AGREED DEDUCTION of 1,800 \u2014 recorded as a price reduction, not a short payment, so the order "
     "book is reduced to 16,950. Nothing further to invoice on either Bismi account."),
    ("One A Design, Build and Trading", "Chiller + freezer — Capital Grille, ABESQ", 73500, 67125, 6375, 0,
     "INV-275 settled in full on 19-10-2026 (advice produced 19-11). Only 6,375 of INV-300 remains."),
    ("Home-Made by Earth", "Chiller + freezer rooms", 46900, 44555, 0, 2345,
     "INV-290 settled by cheque 00000008 dated 27-10-2026 (RCT-315). LPO words still read 45,300 against figures of 46,900 (OL-084) \u2014 the gap is 1,600 against a 2,345 retention."),
    ("Oscar Prime Trading (3rd job)", "Chiller room 4.00 x 3.90 x 2.70 m", 31370, 24700, 6670, 0,
     "Contract 38,000 less a 6,630 credit for the sandwich panel they supplied to site. INV-318 for the "
     "final 6,670. No written order on file — the approval is verbal."),
    ("M/s. Globalex for Trading (Mr. Jamsheer)", "Two (2) freezer rooms, 10.50 x 5.60 x 3.00 m each", 110000, 50000, 5000, 55000,
     "WON 25-11 — the signed copy amends the price in manuscript from 115,000 to 110,000, and the signed terms "
     "are 50/30/20, not the 75/20/5 on the long-form quotation. Advance is 55,000; 50,000 received 10-12 by "
     "transfer 101226A8057 (processed), so 5,000 of the advance is still due on INV-331. LPO-225 is this job’s "
     "panel and buys 0.30 mm facing against the 0.5 mm PPGI sold — see OL-175."),
    ("Global Mechanical Engineering (GMEC)", "Ras Laffan \u2014 portable freezer + SS304 shelving", 76000, 0, 38000, 38000,
     "WON 29-12 on L.P.O. GME/LPO/71652/26 against SQ162 Rev. 8. INV-345 of 30-12 for the 50% advance. "
     "On THEIR terms: 50/50, balance after testing and commissioning, payable within 30 days of invoice. "
     "WATCH: 10-day delivery by 10-01-2027 with a 500/day penalty against our quoted 14-18 days. See OL-190."),
    ("Talabat Mart \u2013 Qatar", "Al Gharrafa \u2014 chiller room + freezer room + civil works", 97500, 0, 73125, 24375,
     "WON 24-12 on P.O. DMQA-005871 against our SQ167. INV-342 of 27-12 for the 75% advance of 73,125. "
     "CAUTION: their PO states 50% advance, our quotation 75%. The conflict is declared on the invoice "
     "with an offer to reissue at 48,750. If 50% prevails, invoiced drops to 48,750. See OL-187."),
    ("M/s. Nexom Trading and Contracting", "Chiller room 3.00 x 2.30 x 2.40 m internal", 24300, 12150, 0, 12150,
     "50% ADVANCE RECEIVED IN FULL 22-12 by transfer 221226B1576, processed, RCT-343 \u2014 paid the same day "
     "INV-341 was issued. Panel delivered 27-12 under DN-256, so the 45% materials stage of 10,935 has "
     "fallen due and is NOT YET INVOICED. Then 1,215 at handover."),
    ("M/s. Dana Hypermarket", "Service call \u2014 electrical rectification + isolator", 450, 0, 450, 0,
     "INV-340 of 22-12, due on presentation. SAME DATE as INV-339 but a separate job; each invoice names "
     "the other and says both are payable. Isolator supplied and included. See OL-182."),
    ("M/s. Dana Hypermarket", "Service call \u2014 leak test, vacuum, gas charge, service", 1250, 0, 1250, 0,
     "INV-339 of 22-12, due on presentation. Gas included, no parts. Repeat client \u2014 second job after "
     "INV-270 of 26-09 (door handle, 600). Still no C.R., address or contact on file since September. "
     "30 days on workmanship only, no warranty on the charge. See OL-182."),
    ("M/s. Laziz Marza", "Maintenance call \u2014 de-icing, fan and motor, system check", 600, 0, 600, 0,
     "INV-338 of 22-12, due on presentation. Service and labour only, no parts and no gas. New client; "
     "registered name, C.R. and address not yet on file \u2014 see OL-181."),
    ("Private Office of H.H. The Father Amir", "Two (2) Rotorup axial fans 4T-S500S \u2014 supply only", 3300, 0, 3300, 0,
     "WON 08-12 on LPO PO55933 against quotation 258. Delivered to their Stores 10-12 under DN-254; "
     "INV-330 raised, 100% against delivery. Payment turns on their signed copy of the delivery note."),
    ("M/s. Panda Cakes", "Chiller room 4.35 x 2.00 x 2.40 m", 29000, 27550, 1450, 0,
     "Room complete and handed over. INV-319 for the final 5%. Every earlier stage was settled within two "
     "days of its invoice, so this should be the shortest collection on the page."),
]

UNKNOWN = [
    ("Mr. Hamad Abdulla Al-Sulaiti", "Flower chiller cold room, Semaisma", 25000,
     "Completed in 2026 per Farhan. NO PAYMENT RECORD ON FILE — the balance cannot be stated."),
]

DCTS = [
    ("Oriental Agro Trading", "Cold storage project", 1103286, 1093000, 10286,
     "Doha Cooling contract. 1,093,000 collected across three cheques and eight cash receipts."),
]

tot_contract = sum(r[2] for r in ROWS)
tot_recd = sum(r[3] for r in ROWS)
tot_inv = sum(r[4] for r in ROWS)
tot_notinv = sum(r[5] for r in ROWS)
tot_out = tot_inv + tot_notinv


def rows_main():
    out = []
    for i, (cl, pr, c, r, iv, ni, note) in enumerate(ROWS, 1):
        out.append(
            '<tr><td class="n">%d</td><td><b>%s</b><div class="sub">%s</div></td>'
            '<td class="r">%s</td><td class="r">%s</td><td class="r">%s</td>'
            '<td class="r">%s</td><td class="r b">%s</td></tr>'
            '<tr class="note"><td></td><td colspan="6">%s</td></tr>'
            % (i, cl, pr, q(c), q(r), q(iv) if iv else "&ndash;",
               q(ni) if ni else "&ndash;", q(iv + ni), note))
    return "".join(out)


HTML = u"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>TNDK Receivables</title>
<style>
  * { -webkit-print-color-adjust: exact; print-color-adjust: exact; box-sizing: border-box; }
  @page { size: A4; margin: 12mm 9mm; }
  body { font-family: Arial, "Liberation Sans", Helvetica, sans-serif; font-size: 8.5pt;
         color: #222; margin: 0; line-height: 1.35; }
  .band { background: #1F3864; color: #fff; padding: 12pt 14pt 10pt 14pt; }
  .band .co { font-size: 14pt; font-weight: bold; line-height: 1.12; }
  .band .ad { font-size: 7.6pt; padding-top: 3pt; color: #D7DEEB; }
  .band .ttl { font-size: 10.5pt; font-weight: bold; color: #C9A24E; padding-top: 7pt; letter-spacing: .4pt; }
  .rule { background: #C9A24E; height: 3.5pt; font-size: 1pt; }
  .asat { background: #EEF2F8; padding: 5pt 14pt; font-size: 8.2pt; }
  h2 { font-size: 9.6pt; color: #fff; background: #1F3864; padding: 4.5pt 8pt; margin: 12pt 0 0 0; }
  table { width: 100%; border-collapse: collapse; }
  th { background: #DCE3EF; color: #1F3864; font-size: 7.6pt; text-align: right;
       padding: 4pt 6pt; border: 0.5pt solid #C9CDD6; }
  th.l { text-align: left; }
  td { border: 0.5pt solid #C9CDD6; padding: 4pt 6pt; vertical-align: top; }
  td.n { width: 15pt; text-align: center; color: #666; }
  td.r { text-align: right; white-space: nowrap; width: 58pt; }
  td.b { font-weight: bold; color: #1F3864; }
  .sub { font-size: 7.5pt; color: #555; padding-top: 1pt; }
  tr.note td { border-top: 0; font-size: 7.4pt; color: #444; font-style: italic;
               background: #FAFBFD; padding-top: 0; }
  tr.tot td { background: #EEF2F8; font-weight: bold; color: #1F3864; border-top: 1pt solid #1F3864;
              font-style: normal; font-size: 8.5pt; }
  .cards { display: table; width: 100%; margin: 9pt 0 2pt 0; border-spacing: 6pt 0; }
  .card { display: table-cell; width: 33%; background: #EEF2F8; border-left: 3pt solid #C9A24E; padding: 7pt 9pt; }
  .card .k { font-size: 17pt; font-weight: bold; color: #1F3864; line-height: 1; }
  .card .l { font-size: 7.3pt; color: #444; padding-top: 3pt; text-transform: uppercase; letter-spacing: .3pt; }
  .note2 { background: #FFF8E1; border-left: 3pt solid #C9A24E; padding: 7pt 9pt; margin: 9pt 0 0 0; font-size: 7.9pt; }
  .note2 b { color: #1F3864; }
  .foot { background: #1F3864; color: #fff; text-align: center; padding: 6pt; font-size: 7.4pt; margin-top: 12pt; }
  .foot i { color: #C9A24E; }
</style></head><body>

<div class="band">
  <div class="co">THE NEW DOHA KITCHEN EQUIPMENT SERVICES W.L.L.</div>
  <div class="ad">P.O. Box 80247, Doha, State of Qatar&nbsp; |&nbsp; C.R. 199351&nbsp; |&nbsp; Tel: 7706 0676&nbsp; |&nbsp; farhan@dctsqatar.com</div>
  <div class="ttl">AMOUNTS RECEIVABLE FROM CUSTOMERS</div>
</div>
<div class="rule"></div>
<div class="asat"><b>As at 10 December 2026.</b> Figures in Qatari Riyals.
<b>Al Zahrawi Medical, Everbloom, Oscar Prime's first contract, Gozl Veterinary and Day to Day Hypermarket are settled and closed off this list.</b> <b>Day to Day paid their whole 26,000 balance in cash on 09-12-2026, four days after handover, closing a 52,000 contract approved only on 12-11-2026.</b> <b>Gozl paid the final 11,960 on 23-11-2026, closing a 59,800 contract approved only on 29-10-2026.</b> <b>Oscar Prime's 10,750 was paid on 01-09-2026 and One A's INV-275 on 19-10-2026 — both advices were produced only on 19-11, having been carried as unpaid until then.</b> <b>HBK-BWTC-BEIL JV (Mesaieed) is excluded at your instruction</b> &mdash; that contract carries a further
QAR 400,000.00 receivable, of which 340,000.00 has never been invoiced.</div>

<div class="cards">
  <div class="card"><div class="k">__OUT__</div><div class="l">Total receivable from customers</div></div>
  <div class="card"><div class="k">__INV__</div><div class="l">Invoiced and awaiting payment</div></div>
  <div class="card"><div class="k">__NOTINV__</div><div class="l">Contracted, not yet invoiced</div></div>
</div>

<h2>RECEIVABLE BY CUSTOMER &mdash; largest first</h2>
<table>
<tr><th class="l">#</th><th class="l">Customer / project</th><th>Contract</th><th>Received</th><th>Invoiced,<br/>unpaid</th><th>Not yet<br/>invoiced</th><th>Total<br/>receivable</th></tr>
__ROWS__
<tr class="tot"><td></td><td>TOTAL &mdash; 10 customers, HBK excluded</td><td class="r">__CONTRACT__</td><td class="r">__RECD__</td><td class="r">__INV__</td><td class="r">__NOTINV__</td><td class="r">__OUT__</td></tr>
</table>

<h2>NOT INCLUDED IN THE TOTAL &mdash; no payment record on file</h2>
<table>
<tr><th class="l">#</th><th class="l">Customer / project</th><th>Contract</th><th class="l" style="text-align:left">Position</th></tr>
<tr><td class="n">1</td><td><b>Mr. Hamad Abdulla Al-Sulaiti</b><div class="sub">Flower chiller cold room, Semaisma</div></td><td class="r">25,000.00</td><td style="font-size:7.6pt">Completed in 2026 per Farhan. <b>No payment record on file</b>, so no balance can be stated. Excluded from every figure above.</td></tr>
</table>

<h2>DOHA COOLING TRADING &amp; SOLUTIONS W.L.L. &mdash; separate entity, C.R. 93354</h2>
<table>
<tr><th class="l">#</th><th class="l">Customer / project</th><th>Contract</th><th>Received</th><th>Receivable</th></tr>
<tr><td class="n">1</td><td><b>Oriental Agro Trading</b><div class="sub">Cold storage project</div></td><td class="r">1,103,286.00</td><td class="r">1,093,000.00</td><td class="r b">10,286.00</td></tr>
</table>

<div class="note2">
<b>Where the money actually is.</b>
&nbsp;<b>1.</b> <b>Two customers hold 62% of everything owed</b> &mdash; CCC 177,450 and Aalaf 95,000. <b>Q Fish have now paid 80% of a contract whose panel has not been ordered</b>, which is cash in hand and an obligation in equal measure.
&nbsp;<b>2.</b> <b>101,400 of CCC's balance has never been invoiced</b> on a job completed in September, and is the
single easiest sum on this page to turn into cash: the third 30% of 76,050 and the 10% retention of 25,350.
&nbsp;<b>3.</b> <b>Oscar Prime owe 57,670 across their two live contracts</b>, of which only the 6,670 on the third job is invoiced. Their first
contract was settled in full on 01-09-2026 and is closed. <b>But 144,000 of what they are shown as having paid rests
on advices that read &ldquo;Pending Approval&rdquo;</b> &mdash; the 119,000 of 06-10 and the 25,000 instructed on 19-11,
which is not counted as received above. Neither has been confirmed on a bank statement.
&nbsp;<b>4.</b> <b>One A are down to 6,375</b>, the remainder of INV-300. Their INV-275 had in fact been settled on
19-10-2026, so the chasing letter of 31-10 was wrong and has been withdrawn. Nothing further will be invoiced;
settlement of the 6,375 closes that account.
&nbsp;<b>5.</b> <b>Aalaf have paid nothing at all</b> &mdash; 95,000 contracted, advance invoiced on 03-11 and still
outstanding, with their own delivery date of 17-11 already past.
</div>

<div class="foot">
The New Doha Kitchen Equipment Services W.L.L.&nbsp; |&nbsp; P.O. Box 80247, Doha, State of Qatar&nbsp; |&nbsp; C.R. 199351&nbsp; |&nbsp; Tel: 7706 0676<br/>
<i>Internal receivables report &mdash; prepared 10 December 2026 from the order book.</i>
</div>
</body></html>"""

html = (HTML.replace("__ROWS__", rows_main())
        .replace("__CONTRACT__", q(tot_contract))
        .replace("__RECD__", q(tot_recd))
        .replace("__INV__", q(tot_inv))
        .replace("__NOTINV__", q(tot_notinv))
        .replace("__OUT__", q(tot_out)))

out = SP + "/report/receivables.html"
io.open(out, "w", encoding="utf-8").write(html)
print("contract", q(tot_contract), "received", q(tot_recd))
print("invoiced unpaid", q(tot_inv), "| not invoiced", q(tot_notinv), "| TOTAL RECEIVABLE", q(tot_out))
print("check contract-received =", q(tot_contract - tot_recd))
