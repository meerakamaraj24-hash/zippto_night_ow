"""Experiment, habit, scenarios and forecast. Run after run.py: python analysis/experiment.py"""
import duckdb, numpy as np, pandas as pd
from scipy import stats
import statsmodels.formula.api as smf
o=pd.read_parquet('data/orders.parquet'); e=pd.read_csv('raw/experiment_assignment.csv')
c=pd.read_csv('raw/customers.csv',parse_dates=['signup_date'])
o['contrib']=o.net_revenue-o.rider_cost-o.packaging   # before fixed store cost
u=e.merge(c,on='customer_id').set_index('customer_id')
def add(name,s): u[name]=s.reindex(u.index).fillna(0)
pre=o[~o.since_launch]; post=o[o.since_launch]; n=post[post.is_night]; d=post[~post.is_night]
add('pre_orders',pre.groupby('customer_id').size()); add('pre_gmv',pre.groupby('customer_id').gmv.sum())
add('night_orders',n.groupby('customer_id').size()); u['converted']=(u.night_orders>0).astype(int)
add('day_orders',d.groupby('customer_id').size()); add('night_contrib',n.groupby('customer_id').contrib.sum())
add('total_contrib',post.groupby('customer_id').contrib.sum())
t=u[u.experiment_group=='free_delivery']; k=u[u.experiment_group=='control']
def comp(m):
    a,b=t[m],k[m]; diff=a.mean()-b.mean(); se=np.sqrt(a.var()/len(a)+b.var()/len(b))
    return dict(metric=m,free=a.mean(),control=b.mean(),diff=diff,lo=diff-1.96*se,hi=diff+1.96*se,p=stats.ttest_ind(a,b,equal_var=False).pvalue)
print('SRM p',stats.binomtest(len(t),len(u),.5).pvalue,len(t),len(k))
print('city balance p',stats.chi2_contingency(pd.crosstab(u.city,u.experiment_group)).pvalue)
u['signup_age']=(pd.Timestamp('2026-09-28')-u.signup_date).dt.days; t=u[u.experiment_group=='free_delivery']; k=u[u.experiment_group=='control']
res=pd.DataFrame([comp(m) for m in ['signup_age','pre_orders','pre_gmv','converted','night_orders','night_contrib','day_orders','total_contrib']]); print(res.round(4).to_string(index=False)); res.to_csv('data/experiment_results.csv',index=False)
# ratio lift CI (delta method)
a,b=t.night_orders,k.night_orders; r=a.mean()/b.mean()
se=np.sqrt(a.var()/len(a)/a.mean()**2+b.var()/len(b)/b.mean()**2)
print('lift',r-1,r*np.exp(-1.96*se)-1,r*np.exp(1.96*se)-1)
n2=n.assign(T=(n.experiment_group=='free_delivery').astype(int))
for m in ['gmv','contrib']:
    f=smf.ols(f'{m}~T',n2).fit(cov_type='cluster',cov_kwds={'groups':pd.factorize(n2.customer_id)[0]})
    print('per night order',m,f.params['T'],f.conf_int().loc['T'].tolist(),f.pvalues['T'])
print('night orderers: orders each',n.groupby(['experiment_group','customer_id']).size().groupby(level=0).mean().to_dict())
print('weekly (novelty)')
w=[]
for wk,g in n.groupby('week'):
    x=g.groupby('customer_id').size().reindex(u.index).fillna(0); a=x[u.experiment_group=='free_delivery']; b=x[u.experiment_group=='control']
    r=a.mean()/b.mean(); se=np.sqrt(a.var()/len(a)/a.mean()**2+b.var()/len(b)/b.mean()**2)
    w.append(dict(week=wk,free=a.sum(),control=b.sum(),lift=100*(r-1),lo=100*(r*np.exp(-1.96*se)-1),hi=100*(r*np.exp(1.96*se)-1)))
w=pd.DataFrame(w); print(w.round(2).to_string(index=False)); w.to_csv('data/weekly_lift.csv',index=False)
s=stats.linregress(w.week,w.lift); print('lift slope pts/week',s.slope,s.pvalue)
print('--- city x arm (8 wk, night)')
sn=pd.read_parquet('data/store_nights.parquet').groupby('city').size()*2300
for city in sn.index:
    nu=u.city==city
    for g in ['control','free_delivery']:
        x=n[(n.city==city)&(n.experiment_group==g)]; users=((u.city==city)&(u.experiment_group==g)).sum(); tot=nu.sum()
        orders=len(x)/users*tot; con=x.contrib.sum()/users*tot
        print(city,g,'per-order CM',round((con-sn[city])/orders,2),'8wk profit',round(con-sn[city]),'breakeven orders/storenight',round(2300/x.contrib.mean(),1),'orders/sn',round(orders/224,1))
for g,x in u.groupby('experiment_group'):
    print(g,'ALL-users 8wk night profit',x.night_contrib.mean()*len(u)-sn.sum())
print('--- habit: day orders/user/week, night adopters vs not')
h=pd.DataFrame({'adopter':u.converted,'pre':u.pre_orders/8,'post':u.day_orders/8}).groupby('adopter').mean(); print(h)
print('on-time: day within 15',(d.delivered_minutes<=15).mean(),'night within 10',(n.delivered_minutes<=10).mean(),'day mins',d.delivered_minutes.mean(),'night',n.delivered_minutes.mean())
print('--- weekly night orders by city'); wk=n.pivot_table(index='week',columns='city',values='gmv',aggfunc='size'); print(wk)
# forecast: day-of-week mean of the last 4 weeks
daily=n.groupby([n.ts.dt.normalize(),'city']).size().unstack()
def fc(train,idx):
    m=train.tail(28).groupby(train.tail(28).index.dayofweek).mean(); return pd.DataFrame(m.loc[idx.dayofweek].values,index=idx,columns=train.columns)
test=daily.tail(14); p=fc(daily.iloc[:-14],test.index)
print('daily',daily.shape,'backtest WAPE by city',((p-test).abs().sum()/test.sum()).round(3).to_dict(),'total',abs(p.sum(1)-test.sum(1)).sum()/test.values.sum())
f=fc(daily,pd.date_range('2026-11-23',periods=28)); fw=f.groupby(np.arange(28)//7).sum().round(); fw.index=['23-29 Nov','30 Nov-6 Dec','7-13 Dec','14-20 Dec']; print(fw); fw.to_csv('data/forecast.csv',index_label='week')
# users per city and group, used by the dashboard simulator
e=pd.read_csv('raw/experiment_assignment.csv').merge(pd.read_csv('raw/customers.csv'),on='customer_id')
e.groupby(['city','experiment_group']).size().rename('users').reset_index().to_csv('data/arm_users.csv',index=False)
