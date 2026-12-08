# -*- coding: utf-8 -*-
"""Completed and ongoing projects, as at 07-12-2026. TNDK unless marked Doha Cooling."""
import io

SP = "/tmp/claude-0/-home-user-ClaudeCode/f198eb8f-5169-5011-a0a8-bd4d87e7e71f/scratchpad"
q = lambda n: "{:,.0f}".format(n)

# client, scope, contract, received, note
CLOSED = [
    ("M/s. Gozl Veterinary Services", "Chiller room 4.00 x 4.00 x 2.50 m, duty and standby", 59800, 59800,
     "Handed over 21-11. Settled in full 23-11 — approved to closed in 25 days."),
    ("Oscar Prime Trading (1st job)", "Two (2) chiller rooms", 75000, 75000,
     "Settled 01-09-2026. The final 10,750 was paid three days after invoice."),
    ("Sunrise Trading &amp; Food Stuff", "Jollibee Rasaboud cold room + condensing unit relocation", 53000, 53000,
     "Settled in full 30-09-2026."),
    ("Stop n Shop — Bin Omran", "Cold room — chiller and freezer", 45000, 45000,
     "Settled; the 20,000 post-dated cheque realised."),
    ("Samoosa Shop", "Freezer cold room", 38500, 38500, "Settled."),
    ("Everbloom", "Flower display chiller, frameless glass front", 17000, 17000,
     "Handed over 26-10-2026. Settled in full and closed."),
    ("Green Land Qatar", "Three (3) Carrier air curtains to a 4.50 x 3.00 m door", 7300, 7300, "Settled."),
    ("Al Zahrawi Medical LLC", "Cold room maintenance", 4900, 4900, "Settled and closed."),
    ("Ruwais Farm", "Refrigeration maintenance; expansion valve and gas charging", 3600, 3600,
     "Two jobs, both settled — the second on 18-10-2026."),
    ("Lean N Fit", "Drainage system replacement", 1200, 1200, "Settled 11-08-2026."),
    ("BSI (Mr. Lijo)", "Cold room maintenance; checkup and gas charging", 1200, 1200, "Two jobs, both settled."),
    ("Al Noor Bakery", "Refrigeration maintenance", 800, 800, "Settled."),
]

# client, scope, contract, received, outstanding, note
DONE_OWED = [
    ("Consolidated Contractors (CCC)", "Cold rooms — CCC Labor Camp", 253500, 76050, 177450,
     "Work complete since September. The third 30% of 76,050 and the 10% retention of 25,350 have NEVER BEEN INVOICED."),
    ("M/s. Q Fish Trading", "Freezer enlargement to 18.00 x 14.00 x 6.00 m (1,512 cbm)", 150000, 120000, 30000,
     "HANDED OVER 05-12-2026. INV-327 consolidates both remaining stages; warranty WC/TNDK/002 to 04-12-2027."),
    ("M/s. Day to Day Hypermarket", "Chiller room + freezer room, 3.00 x 3.00 x 2.40 m each", 52000, 26000, 26000,
     "HANDED OVER 05-12-2026. INV-325 and INV-328 both outstanding; warranty WC/TNDK/003 to 04-12-2027."),
    ("One A Design, Build and Trading", "Chiller + freezer rooms — Capital Grille, ABESQ Hotel", 73500, 67125, 6375,
     "Complete and invoiced in full. Only the remainder of INV-300 is left."),
    ("Home-Made by Earth", "Chiller + freezer rooms", 46900, 44555, 2345,
     "Delivery stage settled 27-10. Only the 5% handover retention remains."),
    ("Oscar Prime Trading (3rd job)", "Chiller room 4.00 x 3.90 x 2.70 m", 31370, 24700, 6670,
     "Handed over 21-11. Contract 38,000 less a 6,630 credit for the panel the client supplied."),
    ("M/s. Panda Cakes", "Chiller room 4.35 x 2.00 x 2.40 m", 29000, 27550, 1450,
     "Complete and handed over. Only the 5% retention remains; every stage was paid within two days."),
]

ONGOING = [
    ("Bismi Group International", "Freezer room + preparation room, epoxy floor", 110000, 100000, 10000,
     "91% collected. All three work gates passed — THE EPOXY FLOOR IS THE REMAINING WORK, then handover."),
    ("Oscar Prime Trading (2nd job)", "Five (5) cold rooms — thawing chiller, 2 chillers, 2 freezers", 170000, 119000, 51000,
     "In progress. Neither remaining stage has been invoiced, and the 119,000 has never been confirmed on a statement."),
    ("Al Mairqab Industrial Investment (Aalaf)", "Chiller room, civil works, under-floor ventilation, SS shelving", 95000, 28500, 66500,
     "30% advance paid 12-11. Civil works first, then the room, then the shelving."),
]

UNRECORDED = [
    ("HBK-BWTC-BEIL JV", "Mesaieed animal waste cold room", 400000,
     "Reported COMPLETE by Farhan. 60,000 invoiced under INV-276; 340,000 has never been invoiced. Excluded from the receivables list at Farhan's instruction."),
    ("Mr. Hamad Abdulla Al-Sulaiti", "Flower chiller cold room, Semaisma", 25000,
     "Reported complete in 2026 by Farhan. NO PAYMENT RECORD ON FILE, so no balance can be stated."),
]

QUOTED = [
    ("M/s. Frozza Refrigeration Solutions", "Installation only — 19 plug-in units + 3 cold rooms", 22125, "QUT/DCTS/262, 27-11-2026"),
    ("M/s. Sarus Trading and Contracting", "Building 8 condensing unit replacement", 15800, "QUT/DCTS/260, 21-11-2026"),
    ("Bismi Group International", "ADDITIONAL — evaporator to the chiller room + 50 mm panel room", 12000, "QUT/DCTS/263, 01-12-2026"),
    ("M/s. Premium Limited Group (PLG)", "Relocation and re-installation of an existing cold room", 11800, "QUT/DCTS/261, 26-11-2026"),
    ("Private Office of H.H. The Father Amir", "Two (2) Rotorup axial fans — supply only", 3300, "QUT/DCTS/258, 01-11-2026"),
    ("M/s. Kalima", "Leak testing, gas charging and water service", 2350, "QUT/DCTS/259, 03-11-2026"),
]

DCTS = [
    ("Oriental Agro Trading", "Cold storage project", 1103286, 1093000, 10286, "Substantially settled; 10,286 outstanding."),
    ("Oriental Agro Trading", "Insulated sectional overhead doors (4 nos.)", 81000, 81000, 0, "Settled 11-05-2026."),
    ("Westin Hotel", "Three (3) ALCO power assemblies", 1800, 1800, 0, "Settled."),
    ("Paramount Trading Co.", "10 nos 40 ft container cold rooms, Ras Laffan", 635000, None, None, "No payment record on file."),
    ("Alayees General Trading", "Cold storage facility — 3 chiller rooms, epoxy, racking, doors", 595000, None, None, "No payment record on file."),
    ("Paramount Trading Co.", "7 nos walk-in chiller rooms (4 + 3 laboratory)", 210000, None, None, "No payment record on file."),
]

c_closed = sum(r[2] for r in CLOSED)
c_done = sum(r[2] for r in DONE_OWED); o_done = sum(r[4] for r in DONE_OWED)
c_ong = sum(r[2] for r in ONGOING); o_ong = sum(r[4] for r in ONGOING)
c_quo = sum(r[2] for r in QUOTED)


def rows(data, cols):
    out = []
    for i, r in enumerate(data, 1):
        vals = cols(r)
        cells = "".join('<td class="r%s">%s</td>' % (" b" if j == len(vals) - 1 else "", c)
                        for j, c in enumerate(vals))
        out.append('<tr><td class="n">%d</td><td><b>%s</b><div class="sub">%s</div></td>%s</tr>'
                   '<tr class="note"><td></td><td colspan="%d">%s</td></tr>'
                   % (i, r[0], r[1], cells, len(vals) + 1, r[-1]))
    return "".join(out)


HTML = u"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>TNDK Projects</title>
<style>
@page { size: A4; margin: 12mm 11mm 12mm 11mm; }
body { font-family: Helvetica, Arial, sans-serif; color:#1a1a1a; font-size:8.4pt; margin:0; }
.hd { background:#1e3a5f; color:#fff; padding:13pt 14pt 11pt 14pt; }
.co { font-size:15pt; font-weight:bold; letter-spacing:.3pt; }
.ad { font-size:7.6pt; color:#c9d6e5; padding-top:3pt; }
.ttl { font-size:12.5pt; font-weight:bold; color:#c9a227; padding-top:9pt; }
.rule { height:3pt; background:#c9a227; }
.asof { font-size:8.2pt; padding:9pt 2pt 2pt 2pt; color:#333; }
h2 { font-size:9.6pt; color:#1e3a5f; margin:16pt 0 5pt 0; padding-bottom:3pt; border-bottom:1.1pt solid #c9a227;
     text-transform:uppercase; letter-spacing:.4pt; }
table { width:100%; border-collapse:collapse; }
th { background:#1e3a5f; color:#fff; font-size:7.5pt; padding:4.5pt 5pt; text-align:right; }
th.l { text-align:left; }
td { padding:4pt 5pt; border-bottom:.5pt solid #dfe4ea; vertical-align:top; font-size:8.2pt; }
td.n { color:#8a8a8a; width:3.5%; }
td.r { text-align:right; white-space:nowrap; }
td.b { font-weight:bold; color:#1e3a5f; }
.sub { font-size:7.4pt; color:#666; padding-top:1pt; }
tr.note td { border-bottom:.5pt solid #dfe4ea; font-size:7.3pt; color:#555; font-style:italic; padding-top:0; }
tr.tot td { background:#eef2f7; font-weight:bold; color:#1e3a5f; border-top:1pt solid #c9a227; font-size:8.4pt; }
.cards { display:flex; gap:7pt; margin:10pt 0 2pt 0; }
.card { flex:1; background:#eef2f7; border-left:3pt solid #c9a227; padding:7pt 9pt; }
.card .k { font-size:13pt; font-weight:bold; color:#1e3a5f; }
.card .l { font-size:7.2pt; color:#555; padding-top:2pt; }
.note2 { margin-top:14pt; background:#fbf7e9; border:.7pt solid #c9a227; padding:8pt 10pt; font-size:7.8pt; line-height:1.5; }
.foot { margin-top:14pt; border-top:.7pt solid #c9a227; padding-top:6pt; font-size:7.2pt; color:#777; text-align:center; }
</style></head><body>
<div class="hd">
  <div class="co">THE NEW DOHA KITCHEN EQUIPMENT SERVICES W.L.L.</div>
  <div class="ad">P.O. Box 80247, Doha, State of Qatar&nbsp; |&nbsp; C.R. 199351&nbsp; |&nbsp; Tel: 7706 0676&nbsp; |&nbsp; farhan@dctsqatar.com</div>
  <div class="ttl">PROJECT STATUS &mdash; COMPLETED AND ONGOING</div>
</div>
<div class="rule"></div>
<div class="asof"><b>As at 7 December 2026.</b> Figures in Qatari Riyals. Doha Cooling Trading &amp; Solutions W.L.L.
is a separate entity and is shown separately at the end.</div>

<div class="cards">
  <div class="card"><div class="k">__NCLOSED__</div><div class="l">Completed &amp; settled in full</div></div>
  <div class="card"><div class="k">__NDONE__</div><div class="l">Completed, money outstanding</div></div>
  <div class="card"><div class="k">__NONG__</div><div class="l">Ongoing on site</div></div>
  <div class="card"><div class="k">__NQUO__</div><div class="l">Quoted, awaiting an order</div></div>
</div>

<h2>1 &nbsp;&mdash;&nbsp; Completed and settled in full &mdash; nothing outstanding</h2>
<table>
<tr><th class="l">#</th><th class="l">Client / scope</th><th>Contract</th><th>Received</th></tr>
__CLOSED__
<tr class="tot"><td></td><td>TOTAL &mdash; __NCLOSED__ projects closed</td><td class="r">__CCLOSED__</td><td class="r">__CCLOSED__</td></tr>
</table>

<h2>2 &nbsp;&mdash;&nbsp; Completed or handed over &mdash; payment still outstanding</h2>
<table>
<tr><th class="l">#</th><th class="l">Client / scope</th><th>Contract</th><th>Received</th><th>Outstanding</th></tr>
__DONE__
<tr class="tot"><td></td><td>TOTAL &mdash; __NDONE__ projects</td><td class="r">__CDONE__</td><td class="r">__RDONE__</td><td class="r">__ODONE__</td></tr>
</table>

<h2>3 &nbsp;&mdash;&nbsp; Ongoing on site</h2>
<table>
<tr><th class="l">#</th><th class="l">Client / scope</th><th>Contract</th><th>Received</th><th>Outstanding</th></tr>
__ONG__
<tr class="tot"><td></td><td>TOTAL &mdash; __NONG__ projects live</td><td class="r">__CONG__</td><td class="r">__RONG__</td><td class="r">__OONG__</td></tr>
</table>

<h2>4 &nbsp;&mdash;&nbsp; Reported complete, but not recorded &mdash; excluded from every total above</h2>
<table>
<tr><th class="l">#</th><th class="l">Client / scope</th><th>Contract</th></tr>
__UNREC__
</table>

<h2>5 &nbsp;&mdash;&nbsp; Quoted and awaiting an order</h2>
<table>
<tr><th class="l">#</th><th class="l">Client / scope</th><th>Quoted</th></tr>
__QUO__
<tr class="tot"><td></td><td>TOTAL &mdash; __NQUO__ live quotations</td><td class="r">__CQUO__</td></tr>
</table>

<h2>6 &nbsp;&mdash;&nbsp; Doha Cooling Trading &amp; Solutions W.L.L. &mdash; separate entity, C.R. 93354</h2>
<table>
<tr><th class="l">#</th><th class="l">Client / scope</th><th>Contract</th><th>Received</th><th>Outstanding</th></tr>
__DCTS__
</table>

<div class="note2">
<b>How this page reads.</b>
&nbsp;<b>1.</b> <b>Four projects were handed over in the last three weeks</b> &mdash; Gozl, Oscar Prime's third room,
Q Fish and Day to Day &mdash; and Panda Cakes is complete bar its retention. That is the busiest completion
run on this book.
&nbsp;<b>2.</b> <b>The work is largely done; the collecting is not.</b> Section 2 holds __ODONE__ against projects
that are finished, of which <b>CCC alone is 177,450 on work completed in September that has never been invoiced</b>.
&nbsp;<b>3.</b> <b>Only three projects are live on site</b>, and Bismi needs an epoxy floor and a handover to close.
&nbsp;<b>4.</b> <b>Section 4 is the uncomfortable part.</b> HBK's Mesaieed job is reported complete at 400,000 with
340,000 never invoiced, and Al-Sulaiti's 25,000 has no payment record at all. Neither can be stated as a
receivable until the paperwork exists.
&nbsp;<b>5.</b> Doha Cooling's three large contracts &mdash; Paramount twice and Alayees, <b>1,440,000 between them</b>
&mdash; carry no payment record on this file at all.
</div>

<div class="foot">
The New Doha Kitchen Equipment Services W.L.L.&nbsp; |&nbsp; P.O. Box 80247, Doha, State of Qatar&nbsp; |&nbsp; C.R. 199351&nbsp; |&nbsp; Tel: 7706 0676<br/>
<i>Internal project status &mdash; prepared 7 December 2026 from the order book.</i>
</div>
</body></html>"""


def dcts_rows():
    out = []
    for i, (cl, sc, c, r, o, n) in enumerate(DCTS, 1):
        rr = q(r) if r is not None else "&mdash;"
        oo = q(o) if o is not None else "<i>not recorded</i>"
        out.append('<tr><td class="n">%d</td><td><b>%s</b><div class="sub">%s</div></td>'
                   '<td class="r">%s</td><td class="r">%s</td><td class="r b">%s</td></tr>'
                   '<tr class="note"><td></td><td colspan="4">%s</td></tr>' % (i, cl, sc, q(c), rr, oo, n))
    return "".join(out)


html = (HTML
        .replace("__CLOSED__", rows(CLOSED, lambda r: [q(r[2]), q(r[3])]))
        .replace("__DONE__", rows(DONE_OWED, lambda r: [q(r[2]), q(r[3]), q(r[4])]))
        .replace("__ONG__", rows(ONGOING, lambda r: [q(r[2]), q(r[3]), q(r[4])]))
        .replace("__UNREC__", "".join(
            '<tr><td class="n">%d</td><td><b>%s</b><div class="sub">%s</div></td><td class="r b">%s</td></tr>'
            '<tr class="note"><td></td><td colspan="2">%s</td></tr>' % (i, r[0], r[1], q(r[2]), r[3])
            for i, r in enumerate(UNRECORDED, 1)))
        .replace("__QUO__", "".join(
            '<tr><td class="n">%d</td><td><b>%s</b><div class="sub">%s</div></td><td class="r b">%s</td></tr>'
            '<tr class="note"><td></td><td colspan="2">%s</td></tr>' % (i, r[0], r[1], q(r[2]), r[3])
            for i, r in enumerate(QUOTED, 1)))
        .replace("__DCTS__", dcts_rows())
        .replace("__NCLOSED__", str(len(CLOSED))).replace("__CCLOSED__", q(c_closed))
        .replace("__NDONE__", str(len(DONE_OWED))).replace("__CDONE__", q(c_done))
        .replace("__RDONE__", q(c_done - o_done)).replace("__ODONE__", q(o_done))
        .replace("__NONG__", str(len(ONGOING))).replace("__CONG__", q(c_ong))
        .replace("__RONG__", q(c_ong - o_ong)).replace("__OONG__", q(o_ong))
        .replace("__NQUO__", str(len(QUOTED))).replace("__CQUO__", q(c_quo)))

out = SP + "/report/project_status.html"
io.open(out, "w", encoding="utf-8").write(html)
print("closed %s (%d)  done-owed %s outstanding %s (%d)  ongoing %s outstanding %s (%d)  quoted %s (%d)"
      % (q(c_closed), len(CLOSED), q(c_done), q(o_done), len(DONE_OWED),
         q(c_ong), q(o_ong), len(ONGOING), q(c_quo), len(QUOTED)))
print("total completed work outstanding:", q(o_done), "| live site work outstanding:", q(o_ong))
