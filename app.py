import pandas as pd, plotly.express as px, streamlit as st
st.set_page_config(page_title="Zippto night delivery", layout="wide")

@st.cache_data
def load():
    o = pd.read_parquet("data/orders.parquet")
    o["on_time"] = o.delivered_minutes <= o.promised_minutes
    o["margin"] = o.net_revenue - o.rider_cost - o.packaging - o.store_cost
    return o
o = load()

import plotly.io as pio
pio.templates.default = "plotly_white"
px.defaults.color_discrete_sequence = ["#3D4EAC"]

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@400;600&display=swap');
h1,h2,h3,.hero{font-family:'Sora',sans-serif!important}
.hero{background:#16213E;color:#fff;border-radius:14px;padding:28px 32px}
.hero h1{color:#fff;font-size:2rem;margin:0;padding:0}
.hero p{color:#C9CFE8;margin:6px 0 20px;max-width:70ch}
.strip{display:flex;align-items:flex-end;gap:3px;height:90px}
.strip i{flex:1;border-radius:3px 3px 0 0;transform-origin:bottom;animation:grow .7s ease-out both}
.axis{display:flex;justify-content:space-between;color:#C9CFE8;font-size:.75rem;margin-top:6px}
@keyframes grow{from{transform:scaleY(0)}}
@media (prefers-reduced-motion:reduce){.strip i{animation:none}}
[data-testid="stMetric"]{background:#fff;border:1px solid #E1E4EF;border-radius:10px;padding:14px}
</style>""", unsafe_allow_html=True)

since = o[o.since_launch]
by_hour = since.groupby("hr").margin.mean()
bars = "".join(
    f'<i title="{h:02d}:00, ₹{v:.0f} per order" style="height:{abs(v) / by_hour.abs().max():.0%};'
    f'background:{"#FF7A6B" if v < 0 else "#5FD3A6"};animation-delay:{i * 30}ms"></i>'
    for i, (h, v) in enumerate(by_hour.items()))
st.markdown(f"""<div class="hero"><h1>Zippto night delivery</h1>
<p>Orders from midnight to 4 AM lose money. Charge ₹25, close Gurugram and Hyderabad, and review Mumbai in 4 weeks.</p>
<div class="strip">{bars}</div>
<div class="axis"><span>00:00</span><span>06:00</span><span>12:00</span><span>18:00</span><span>23:00</span></div>
<div class="axis"><span>Margin per order by hour since launch. Red bars are losses.</span></div></div>""", unsafe_allow_html=True)
st.write("")
f = o
with st.sidebar:
    for label, col in [("City", "city"), ("Hour band", "hour_band"), ("Week", "week"), ("Experiment group", "experiment_group")]:
        default = list(range(9, 17)) if col == "week" else []
        pick = st.multiselect(label, sorted(o[col].unique()), default=default, help="Empty = all")
        if pick:
            f = f[f[col].isin(pick)]

t0, t2, t1, t3, t4 = st.tabs(["Decision", "Scenarios", "Explore", "Experiment", "Order patterns"])

with t0:
    night_now = since[since.is_night]
    k = st.columns(3)
    k[0].metric("Night margin per order", f"-₹{abs(night_now.margin.mean()):.2f}")
    k[1].metric("Day margin per order", f"₹{since[~since.is_night].margin.mean():.2f}")
    k[2].metric("Night share of orders", f"{since.is_night.mean():.1%}")
    d = night_now.groupby("city", as_index=False).margin.mean().sort_values("margin")
    fig = px.bar(d, x="margin", y="city", orientation="h", text_auto=".1f", title="Night margin per order by city (₹)", labels={"margin": "", "city": ""})
    fig.update_traces(marker_color="#C0392B")
    st.plotly_chart(fig, width="stretch")

with t1:
    if f.empty:
        st.warning("No orders match these filters.")
    else:
        m = st.columns(6)
        m[0].metric("Orders", f"{len(f):,}")
        m[1].metric("GMV", f"₹{f.gmv.sum()/1e6:.2f}M")
        m[2].metric("AOV", f"₹{f.gmv.mean():.0f}")
        m[3].metric("Margin / order", f"₹{f.margin.mean():.2f}")
        m[4].metric("Repeat rate", f"{(f.customer_id.value_counts() >= 2).mean():.1%}", help="Customers with 2+ orders within the current filters")
        m[5].metric("On-time", f"{f.on_time.mean():.1%}", help="Promise is 15 min at night, 10 min by day")

        def summary(by):
            g = f.groupby(by)
            t = g.agg(orders=("gmv", "size"), GMV=("gmv", "sum"), AOV=("gmv", "mean"), margin_per_order=("margin", "mean"), on_time=("on_time", "mean"))
            c = f.groupby([by, "customer_id"]).size()
            t["repeat_rate"] = (c >= 2).groupby(level=0).mean()
            t["on_time"] *= 100
            t["repeat_rate"] *= 100
            return t.reset_index()

        metric = st.selectbox("Chart metric", ["orders", "GMV", "AOV", "margin_per_order", "repeat_rate", "on_time"], index=3)
        a, b = st.columns(2)
        a.plotly_chart(px.line(summary("week"), x="week", y=metric, markers=True, title="By week"), width="stretch")
        b.plotly_chart(px.bar(summary("hour_band"), x="hour_band", y=metric, title="By hour band"), width="stretch")

        st.subheader("Drill down: city → store → day → order")
        city = st.selectbox("City", ["All"] + sorted(f.city.unique()))
        if city == "All":
            st.dataframe(summary("city").round(2), hide_index=True, width="stretch")
        else:
            f = f[f.city == city]
            st.dataframe(summary("store_id").round(2), hide_index=True, width="stretch")
            store = st.selectbox("Store", ["All"] + sorted(f.store_id.unique()))
            if store != "All":
                f = f[f.store_id == store].assign(date=lambda x: x.ts.dt.date)
                st.dataframe(summary("date").round(2), hide_index=True, width="stretch")
                day = st.selectbox("Day", sorted(f.date.unique()))
                st.dataframe(f[f.date == day][["order_id", "ts", "gmv", "discount", "delivery_fee", "delivered_minutes", "margin"]], hide_index=True, width="stretch")


with t2:
    st.header("Should each city stay open at night?")
    st.caption("Uses all night orders since 28 Sep; sidebar filters do not apply. Demand and margin come from the experiment group that saw the chosen price, scaled to all users.")
    c1, c2, c3 = st.columns(3)
    price = c1.radio("Night delivery fee", ["₹25", "Free"], horizontal=True)
    rent = c2.slider("Store cost per night (₹)", 1000, 3500, 2300, 100)
    refunds = c3.toggle("Deduct refunds in full", help="The brief's margin definition leaves refunds out")
    cities = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
    open_cities = st.multiselect("Cities open at night", cities, default=["Bengaluru", "Mumbai"])

    group = "control" if price == "₹25" else "free_delivery"
    users = pd.read_csv("data/arm_users.csv").set_index(["city", "experiment_group"]).users
    store_nights = pd.read_parquet("data/store_nights.parquet").groupby("city").size()
    night = o[o.is_night & o.since_launch]
    rows = []
    for c in cities:
        x = night[(night.city == c) & (night.experiment_group == group)]
        scale = users[c].sum() / users[c, group]
        contrib = x.net_revenue - x.rider_cost - x.packaging - (x.refund if refunds else 0)
        profit = contrib.sum() * scale - store_nights[c] * rent
        rows.append(dict(city=c, profit=profit, per_order=profit / (len(x) * scale),
                         orders_per_store_night=len(x) * scale / store_nights[c],
                         breakeven=rent / contrib.mean() if contrib.mean() > 0 else None))
    r = pd.DataFrame(rows)
    r["result"] = r.profit.apply(lambda v: "Makes money" if v >= 0 else "Loses money")
    total = r[r.city.isin(open_cities)].profit.sum()
    st.metric("Night profit for open cities, 8 weeks", f"{'-' if total < 0 else ''}₹{abs(total)/1e5:.2f} lakh")

    # city centres; the dataset has no store coordinates
    coords = {"Bengaluru": (12.97, 77.59), "Mumbai": (19.08, 72.88), "Gurugram": (28.46, 77.03), "Hyderabad": (17.39, 78.49)}
    r["lat"] = r.city.map(lambda c: coords[c][0])
    r["lon"] = r.city.map(lambda c: coords[c][1])
    r["status"] = r.result.where(r.city.isin(open_cities), "Closed")
    fig = px.scatter_map(r, lat="lat", lon="lon", color="status", size="orders_per_store_night", size_max=35,
                         hover_name="city", hover_data={"per_order": ":.2f", "lat": False, "lon": False},
                         color_discrete_map={"Makes money": "#1B7F5A", "Loses money": "#C0392B", "Closed": "#888888"},
                         zoom=3.6, center={"lat": 20, "lon": 77}, height=520, map_style="carto-positron")
    st.plotly_chart(fig, width="stretch")
    st.dataframe(r[["city", "status", "profit", "per_order", "orders_per_store_night", "breakeven"]].round(1), hide_index=True, width="stretch")

with t3:
    st.subheader("Did free delivery build a habit?")
    w = pd.read_csv("data/weekly_lift.csv")
    fig = px.line(w, x="week", y="lift", markers=True, labels={"lift": "Lift in night orders per user (%)"})
    fig.update_traces(error_y=dict(type="data", array=w.hi - w.lift, arrayminus=w.lift - w.lo))
    fig.add_hline(y=0, line_dash="dash")
    st.plotly_chart(fig, width="stretch")
    st.caption("Bars are 95% confidence intervals. All assigned users; sidebar filters do not apply.")

with t4:
    st.subheader("Night orders by city, week by week")
    p = since[since.is_night].groupby(["week", "city"]).size().reset_index(name="orders")
    fig = px.bar(p, x="city", y="orders", animation_frame="week", range_y=[0, p.orders.max() * 1.1])
    st.plotly_chart(fig, width="stretch")
    st.caption("Press play to watch weeks 9 to 16.")
    st.subheader("Orders by weekday and hour")
    if f.empty:
        st.warning("No orders match these filters.")
    else:
        h = f.assign(day=f.ts.dt.day_name(), hour=f.ts.dt.hour).pivot_table(index="day", columns="hour", values="gmv", aggfunc="size")
        h = h.reindex(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"])
        st.plotly_chart(px.imshow(h, aspect="auto", color_continuous_scale="Blues", labels=dict(color="Orders")), width="stretch")
        st.caption("Sidebar filters apply. With all weeks selected, night hours exist only from week 9.")
