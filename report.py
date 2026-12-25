import duckdb, re, pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import *
con=duckdb.connect(); con.execute(open('sql/01_clean.sql').read())
S=getSampleStyleSheet(); B=S['BodyText']; C=S['Code']; C.fontSize=6.5; C.leading=8; C.leftIndent=0
H=lambda t:Paragraph(t,S['Heading2']); P=lambda t:Paragraph(t,B); L=lambda xs:[Paragraph(x,B,bulletText='•') for x in xs]
def T(rows,w=None):
    t=Table([[Paragraph(str(c),B) for c in r] for r in rows],colWidths=w,repeatRows=1)
    t.setStyle(TableStyle([('GRID',(0,0),(-1,-1),.4,colors.grey),('BACKGROUND',(0,0),(-1,0),colors.whitesmoke),('VALIGN',(0,0),(-1,-1),'TOP')])); return t
s=[Paragraph('CFO memo: Night delivery (00:00 to 04:00)',S['Title']),
 P('<b>Decision:</b> Stop free night delivery now and charge Rs 25. Close night service in Gurugram and Hyderabad. Keep Bengaluru. Keep Mumbai for 4 more weeks, and close it unless margin per night order, after store cost, turns positive.'),
 H('Evidence (28 Sep to 22 Nov)'),
 *L(['<b>Nights lose money.</b> Margin is -Rs 21.52 per night order against +Rs 97.17 by day, about -Rs 6.3 lakh in 8 weeks. All four cities are negative at today’s pricing.',
 '<b>Free delivery costs more than it brings.</b> Night orders per user rose 14.9% (95% CI 10.1 to 19.8), but margin per night order fell Rs 24.73. The lift faded from 37% in week 9 to 0% in week 16. There was no detectable rise in daytime orders (+0.03 per user, CI -0.03 to 0.09).',
 '<b>Two cities cannot cover the store cost.</b> At Rs 25, a store needs about 36 to 38 orders a night to break even. Gurugram and Hyderabad get about 21. Bengaluru gets 43 (+Rs 7.90 per order); Mumbai 37 (-Rs 0.74).']),
 H('What it is worth'),
 P('Estimated from the control group, scaled to all users, per 8 weeks: today -Rs 6.31 lakh; Rs 25 everywhere -Rs 3.68 lakh; Rs 25 in Bengaluru and Mumbai only about +Rs 0.69 lakh.'),
 H('Risks'),
 *L(['<b>The profit is thin.</b> The margin definition leaves out refunds. Night refunds are 2.7% of GMV (about Rs 13 per order); deducting them in full would make Bengaluru loss-making too.',
 '<b>Churn.</b> Users who lose free delivery, or night service, may react worse than the control group suggests. Watch their daytime orders.',
 '<b>Service quality.</b> Night on-time is 80% only because the promise is 15 minutes. Against 10 minutes it is 28% (day: 97%).',
 '<b>Short window.</b> Eight weeks, with no festive or seasonal comparison. Store cost is treated as fully avoidable on closure; leases or staff contracts may delay the saving.']),
 PageBreak(),H('The 12 answers')]
ans=['316,981','Bengaluru 32,123,771.74; Mumbai 29,164,027.49; Gurugram 17,017,372.66; Hyderabad 16,815,852.52 (Rs)','16.89%','Night Rs 475.08; day Rs 575.30','Night 80.31%; day 66.58% (promises differ: 15 vs 10 min)','Night -Rs 21.52; day Rs 97.17','Hyderabad, -Rs 52.14 (Gurugram -50.65, Mumbai -9.41, Bengaluru -1.77)','85.72% of 8,968 night customers','Night 2.719%; day 1.810%','3,702 (matched on order_id across all raw rows)','102,224','Free 0.7467; control 0.6501; lift 14.85%']
qs=re.findall(r'-- name: (\w+)\n(.*?;)',open('sql/02_answers.sql').read(),re.S)
for i,((n,q),a) in enumerate(zip(qs,ans),1): s+=[P(f'<b>Q{i}.</b> {a}'),Preformatted(q,C,maxLineLength=110,newLineChars='')]
s+=[PageBreak(),H('Data quality'),P('Raw 340,249 rows. After de-duplication 336,547. After test removal 335,647. Of these, 316,981 delivered, 10,005 refunds, 8,661 cancelled.'),
T([['Issue','Rows affected','Fix'],['UTC timestamps (legacy_pos)','102,224 raw; 17,710 would switch night/day','Add 5h30m before any date or hour logic'],['City spellings and casing','102,359','Trim, lowercase, map to 4 cities'],['Duplicate order_id (both systems or re-load)','3,702','Keep one row per order_id, app copy first. IST times then match exactly'],['QA test orders (Rs 1, C_TEST_QA)','917 raw; 900 after de-duplication','Drop on is_test'],['Refunds as negative rows (id ends -R)','10,005 after cleaning','Strip -R, join to parent; night/day follows the parent order'],['Cancelled','8,661','Excluded']],[170,130,220]),
P('Checks: every refund matches one parent and never exceeds its GMV. No night orders exist before launch once times are in IST.'),
H('Unit economics'),P('Margin = 22% x (GMV - discount) + delivery fee - rider cost by hour - Rs 7 packaging - Rs 2,300 per night store-night (896 store-nights, none empty). Store cost applies only to 00:00-04:00. Since launch, Rs per order:')]
x=con.execute("select hour_band,city,avg(net_revenue-rider_cost-packaging-store_cost) m from orders where since_launch group by all").df().pivot(index='hour_band',columns='city',values='m')
s+=[T([['Hour band',*x.columns]]+[[i,*[f'{v:.1f}' for v in r]] for i,r in x.iterrows()]),P('Night: net revenue about 114, rider 58, packaging 7, leaving 49 before a store cost of about 70. Night is not margin-positive.'),
H('Experiment readout'),P('Randomisation: 21,098 free vs 20,902 control (sample-ratio p=0.34); city mix p=0.49; pre-launch orders p=0.83; pre-launch GMV p=0.53. Signup age differs by 3 days in about 255 (p=0.009): small, but disclosed. Effects are intention-to-treat over all assigned users, 8 weeks.')]
r=pd.read_csv('data/experiment_results.csv').set_index('metric')
names={'converted':'Placed any night order (share)','night_orders':'Night orders per user','night_contrib':'Night margin per user before store cost, Rs','day_orders':'Day orders per user','total_contrib':'All-day margin per user before store cost, Rs'}
s+=[T([['Metric','Free','Control','Difference (95% CI)','p']]+[[v,f'{r.free[k]:.4g}',f'{r.control[k]:.4g}',f'{r["diff"][k]:.4f} ({r.lo[k]:.4f} to {r.hi[k]:.4f})',f'{r.p[k]:.3g}'] for k,v in names.items()],[170,60,60,170,60]),
P('Per night order (standard errors clustered by customer): AOV +Rs 0.99 (-4.21 to 6.19); margin before store cost -Rs 24.73 (-25.87 to -23.59). Free delivery mainly raised frequency among night users (3.47 vs 3.07 orders each), not the number of night users.'),
CondPageBreak(220),H('Novelty effect')]
w=pd.read_csv('data/weekly_lift.csv')
s+=[T([['Week','Free','Control','Lift %','95% CI']]+[[int(a.week),int(a.free),int(a.control),f'{a.lift:.1f}',f'{a.lo:.1f} to {a.hi:.1f}'] for a in w.itertuples()]),P('The lift falls about 4 points a week (linear fit, p=0.002). The 8-week average overstates the lasting effect.'),
H('Could the experiment be wrong?'),P('Users may have talked across groups; promo use (NIGHT15) occurs in both; the 8-week window may miss slow habit formation; it says nothing about removing the fee for someone already used to free delivery. City and weekly cuts are exploratory.'),
H('Bonus: habit and forecast'),P('Night users did not order more by day: their daytime orders per week were 0.432 before launch and 0.430 after; other users went from 0.425 to 0.430. Night users are self-selected, so the randomised day-order result above is the stronger evidence.'),
P('Forecast: same-weekday average of the last 4 weeks. Error on a 2-week holdout (WAPE, daily): 6% to 10% by city. It assumes current pricing and no new trend or festive effect.')]
f=pd.read_csv('data/forecast.csv'); s+=[T([list(f.columns)]+f.astype(str).values.tolist()),
H('AI judgment'),*L(['<b>Where AI helped:</b> Claude (AI) profiled the data, wrote the SQL, analysis, dashboard and this report draft.','<b>Where it was wrong:</b> its first refund check matched refund IDs directly to order IDs and reported all 10,128 refund rows as orphans. Refund IDs carry an -R suffix. Trusting that result would have left net GMV equal to GMV.','<b>How it was checked:</b> row counts reconcile at each step, refunds match parents, the UTC fix removes all pre-launch night orders, and margin per night order times night orders matches the scenario total.'])]
SimpleDocTemplate('report.pdf',pagesize=A4,leftMargin=40,rightMargin=40,topMargin=36,bottomMargin=36).build(s)
