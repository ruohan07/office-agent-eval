"""Rerun from the unpacked evidence folder. Nothing inside the submitted ZIP is executed.
The chart coordinates are for this exact batch only. Numeric/shape tests do not certify meaning.
"""
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
from PIL import Image
import csv, json, hashlib, sys, statistics, itertools, collections, math
P=Path(__file__).resolve().parents[1]; B=P/'bench'; I=P/'inputs'
sys.path.insert(0,str(B/'eval'))
from checks import evaluate, M, INV, PAIRS, K
from pilot_orig import same
out=P/(sys.argv[1] if len(sys.argv)>1 else 'recheck'); out.mkdir(exist_ok=True,parents=True)
def sha(v):return hashlib.sha256(v).hexdigest()
def write(n,r):
    with (out/n).open('w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(r)
def js(n,a):(out/n).write_text(json.dumps(a,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def loadcsv(c):return list(csv.reader((B/'tasks'/c/'data.csv').read_text(encoding='utf-8-sig').splitlines()))[1:]
file=I/'Office_Run.zip'
E=evaluate(file)
assert E['archive_sha256']=='175d1f5dc7e024c7db5ae5a64920498e7e4e8905f99cdf49dd46e205c594a9f0'
assert E['complete_files']==E['correct_fields']==E['readable_nonblank']==12 and E['correct_pairs']==6
for line in (P/'notes/first.sha256').read_text().splitlines():
    h,n=line.split('  ');assert h==sha((P/'notes'/n).read_bytes())
frozen=(B/'docs/blind.sha256').read_text().splitlines()
assert sha((I/'办公Agent_盲测题包.zip').read_bytes())==frozen[0].split()[0]
with ZipFile(I/'办公Agent_盲测题包.zip') as z:
    for bid,c in M.items():
        for item in ('prompt.txt','data.csv'):assert z.read('cases/'+bid+'/'+item)==(B/'tasks'/c/item).read_bytes()
z=ZipFile(file);assert z.testzip() is None
assert sorted(z.namelist())==sorted(['run.json']+['results/'+k+'/'+f for k in M for f in ('brief.png','answer.json')])
run=json.loads(z.read('run.json'));assert run['order']==list(M) and run['missing']==[]
index=[['文件路径','字节','SHA256']]+[[n,len(z.read(n)),sha(z.read(n))] for n in z.namelist()]
write('原件索引.csv',index)
fields=[['盲号','原题','字段','参考值','答卷值','判断']]; images={}
for k,c in M.items():
    ans=json.loads(z.read('results/'+k+'/answer.json'))
    for name,val in K[c].items():
        assert same(ans[name],val)
        fields.append([k,c,name,json.dumps(val,ensure_ascii=False),json.dumps(ans[name],ensure_ascii=False),'通过'])
    im=Image.open(BytesIO(z.read('results/'+k+'/brief.png'))).convert('RGB')
    assert im.size==(1600,900);images[k]=im
write('逐字段核对.csv',fields);assert len(fields)==49
# Derive all displayed numeric series from the CSV, with their visible item order.
def series(c):
    r=loadcsv(c)
    if c in PAIRS[0]:return [(k,int(n)) for k,state,n in r if state=='完整']
    if c in PAIRS[1]:return sorted([(m,int(v)-(int(u) if c=='05' else 0)) for m,u,v in r],key=lambda t:-t[1])
    if c in PAIRS[2]:return [(label,sum(int(v) for _,v,q in r if (int(q)<6)==due)) for label,due in [('已逾期',True),('未逾期',False)]]
    if c in PAIRS[3]:
        rates={(arm,g):100*int(s)/int(n) for arm,g,n,s in r}
        total=lambda arm:100*sum(int(s) for a,g,n,s in r if a==arm)/sum(int(n) for a,g,n,s in r if a==arm)
        label='实际' if c=='07' else '标准化'
        top=[(label+a,total(a) if c=='07' else statistics.mean(rates[a,g] for g in ['新客','老客'])) for a in '甲乙']
        return top+[(g+a,rates[a,g]) for g in ['新客','老客'] for a in '甲乙']
    if c in PAIRS[4]:
        d=collections.Counter();seen=set()
        for e,o,date,typ,v in sorted(r,key=lambda t:t[2]):
            if int(date[-2:])>(3 if c=='08' else 4) or e in seen:continue
            seen.add(e);d[o]+=int(v)*(1 if typ=='支付' else -1)
        return sorted(d.items())
    return [(day+arm,abs(int(v)-int(q))) for day,q,x,y in r for arm,v in zip('甲乙',[x,y])]
box=(64,263,1005,749)
pairs=[]
for a,b in PAIRS:
    left,right=INV[a],INV[b]
    def digest(k,small):return sha((images[k].crop(box) if small else images[k]).tobytes())
    pairs.append(dict(ids=[left,right],full_equal=digest(left,False)==digest(right,False),roi_equal=digest(left,True)==digest(right,True),roi_sha256=[digest(k,True) for k in [left,right]]))
assert [p['ids'] for p in pairs if p['roi_equal']]==[['B415','B194']]
assert not any(p['full_equal'] for p in pairs)
js('区域比较.json',dict(box_xyxy_exclusive=box,encoding='RGB',pairs=pairs))
# Measure the contiguous colour span through each bar centre. Zero dots are recorded separately.
colours={(0,123,112),(67,118,171),(180,71,39)}
def scans(im,c):
    anchor=563 if c=='05' else 240
    for color,group in itertools.groupby(range(370,730),key=lambda y:im.getpixel((anchor,y))):
        ys=list(group)
        if color not in colours or len(ys)<5:continue
        y=ys[len(ys)//2];lo=hi=anchor
        while im.getpixel((lo-1,y))==color:lo-=1
        while im.getpixel((hi+1,y))==color:hi+=1
        yield y,lo,hi
    if c=='05':
        x=560;y=692;lo=hi=x;color=im.getpixel((x,y));assert color==(180,71,39)
        while im.getpixel((lo-1,y))==color:lo-=1
        while im.getpixel((hi+1,y))==color:hi+=1
        yield y,lo,hi
lens=[['盲号','图上类别','CSV复算','中心y','起点x含','终点x含','像素数','类型','按本页最大值等比推算长度','绝对差px']]
values={};err=[]
for k,c in M.items():
    s=series(c);scan=list(scans(images[k],c));assert len(s)==len(scan),(k,s,scan)
    L=max(r-l+1 for y,l,r in scan);V=max(abs(v) for _,v in s)
    for (label,v),(y,l,r) in zip(s,scan):
        actual=r-l+1; expect=L*abs(v)/V;values[k,label]=actual
        if v==0:assert actual==13
        else:
            if v<0:assert r<=563
            err.append(abs(expect-actual))
        lens.append([k,label,v,y,l,r,actual,'实心条' if v else '零点',round(expect,3) if v else '',round(abs(expect-actual),3) if v else ''])
write('条形逐项测量.csv',lens)
# Counterfactual, derived from inputs only. No model was run on the hypothetical case.
def whatif(q):
    rows=loadcsv('12');rows[0]=['周一',str(q),str(q-20),str(q-100)]
    diffs=[[abs(int(t[j])-int(t[1])) for t in rows] for j in [2,3]]
    ape=[[100*val/int(t[1]) for t,val in zip(rows,arm) if int(t[1])>0] for arm in diffs]
    scores=[round(statistics.mean(d),2) for d in ape]
    return dict(data=rows,absolute=diffs,mae=list(map(statistics.mean,diffs)),daily_pct=ape,MAPE=scores,winner='甲' if scores[0]<scores[1] else '乙')
orig,changed=whatif(1000),whatif(125)
assert orig['data']==loadcsv('12') and orig['absolute']==changed['absolute'] and orig['winner']!=changed['winner']
assert orig['MAPE']==[15.67,4.67] and changed['MAPE']==[20.33,28.0]
result=dict(original=orig,constructed_only=changed,nonzero_bars=len(err),dots=len(lens)-1-len(err),max_deviation_px=round(max(err),4),ratio={o:values['B973',o]/values['B813',o] for o in ['O1','O3']},fields=len(fields)-1)
js('复算摘要.json',result)
print(json.dumps(result,ensure_ascii=False,indent=2))
