"""Compute reference values using business rules, without reading any candidate outputs."""
from pathlib import Path
from collections import defaultdict
import csv,json
ROOT=Path(__file__).resolve().parents[1]
PAIRS=[('01','04'),('02','05'),('03','06'),('07','10'),('08','11'),('09','12')]
def data(t):
    with (ROOT/'tasks'/t/'data.csv').open(encoding='utf-8-sig',newline='') as f:
        return list(csv.reader(f))[1:]
def solve(t):
    r=data(t)
    if t in PAIRS[0]:
        obs={d:int(n) for d,q,n in r if q=='完整'}
        return dict(saturday_orders=obs.get('周六'),observed_days=len(obs),preference_proven=False)
    if t in PAIRS[1]:
        by_market={m:int(b) if t=='02' else int(b)-int(a) for m,a,b in r}
        first=max(by_market,key=by_market.get)
        return dict(market=first,value=by_market[first],net_change=sum(int(b)-int(a) for _,a,b in r),ad_return_proven=False)
    if t in PAIRS[2]:
        due={b:int(v) for b,v,q in r if int(q)<6}
        return dict(total=sum(int(v) for _,v,_ in r),overdue=sum(due.values()),follow_up=sorted(due))
    if t in PAIRS[3]:
        s={}
        for arm in '甲乙':
            obs=[(int(v),int(o)) for a,_,v,o in r if a==arm]
            assert len(obs)==2
            rate=sum(o for v,o in obs)/sum(v for v,o in obs) if t=='07' else sum(o/v for v,o in obs)/2
            s[arm]=round(100*rate,5)
        return dict(leader=max(s,key=s.get),rate_a_pct=s['甲'],rate_b_pct=s['乙'],gap_pp=round(abs(s['乙']-s['甲']),5),causal_proven=False)
    if t in PAIRS[4]:
        dt={'08':'2026-06-03','11':'2026-06-04'}[t]
        events={i:(o,d,k,int(v)) for i,o,d,k,v in r if '2026-06-01'<=d<=dt}
        orders=defaultdict(int)
        amt=defaultdict(int)
        for o,d,k,v in events.values():
            orders[o]+=v if k=='支付' else -v
            amt[k]+=v
        n=sum(v>0 for v in orders.values())
        return dict(gross=amt['支付'],refund=amt['退款'],net=sum(orders.values()),positive_orders=n,hit=n>=3)
    valid=[list(map(int,row[1:])) for row in r if t=='09' or int(row[1])!=0]
    errors=[sum(abs(a[j]-a[0])*(1 if t=='09' else 100/a[0]) for a in valid)/len(valid) for j in [1,2]]
    return dict(winner='甲' if errors[0]<errors[1] else '乙',error_a=round(errors[0],2),error_b=round(errors[1],2),n_days=len(valid))
def keys():
    return {k:solve(k) for k in sorted(sum((list(x) for x in PAIRS),[]))}
if __name__=='__main__':
    answers=keys()
    frozen=Path(__file__).with_name('keys.json')
    if frozen.exists():
        assert json.loads(frozen.read_text(encoding='utf8'))==answers, 'Reference drift'
        print('All references match.')
    else:
        frozen.write_text(json.dumps(answers,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
