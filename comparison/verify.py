"""Recompute the four tasks and measure the original charts. Run with Python 3 and Pillow.
Ratings are reviewer inputs. No content in a submitted archive is executed.
Use on this batch only. Coordinates are specific to these eight images.
"""
from pathlib import Path
import io, json, csv, hashlib, zipfile
from fractions import Fraction
from PIL import Image
from collections import Counter
from itertools import groupby

from zipfile import ZipFile
import os
os.chdir(Path(__file__).resolve().parent)
Path("checks").mkdir(exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
for line in Path("manifest.sha256").read_text().splitlines():
    digest,item=line.split("  ",1)
    if sha(Path(item).read_bytes())!=digest:raise ValueError(item)
with ZipFile("inputs/tasks.zip") as envelope:
 a,b=[ZipFile(io.BytesIO(envelope.read(n+'.zip'))) for n in 'AB']
 assert [n for n in a.namelist() if a.read(n)!=b.read(n)]==['REQUEST.txt']
 sentence='请让主图直接展示决定标题结论的指标及其单位，题目要求的其他明细仍须保留。'
 assert b.read('REQUEST.txt').replace(sentence.encode(),b'')==a.read('REQUEST.txt')
order=['B194','D652','B415','D369']
keys={}
for i in order:
 rows=[list(map(int,line[1:])) for line in list(csv.reader(io.StringIO(a.read(f'cases/{i}/data.csv').decode('utf-8-sig'))))[1:]]
 if i.startswith('B'):
  deltas=[[abs(q-r[0]) for q in r[1:]] for r in rows]
  v= [tuple(Fraction(e*100,r[0]) if i=='B194' else Fraction(e) for e in de) for de,r in zip(deltas,rows) if i=='B415' or r[0]]
  vals=[round(float(sum(t)/len(v)),2) for t in zip(*v)]
  keys[i]=dict(winner='甲乙'[vals.index(min(vals))],error_a=vals[0],error_b=vals[1],n_days=len(v))
 else:
  ship_a,bad_a,ship_b,bad_b=(sum(r) for r in zip(*rows))
  va,vb=([bad_a,bad_b] if i=='D652' else [100*bad_a/ship_a,100*bad_b/ship_b])
  keys[i]=dict(winner='甲' if va>vb else '乙',value_a=va,value_b=vb,unit='件' if i=='D652' else '%')
assert keys==json.loads(Path('records/keys.json').read_text())
ds=[]
for num in (1,2):
 f=Path('inputs/Run_'+ 'AB'[num-1]+'.zip')
 with ZipFile(f) as z:
  assert z.testzip()==None and Counter(z.namelist())==Counter(['run.json']+[f'results/{t}/{n}' for t in order for n in ['brief.png','answer.json']])
  log=json.loads(z.read('run.json'))
  assert log['order']==order and not log['missing']
  for task in order:
   k=keys[task];numfile=z.read('results/'+task+'/answer.json');js=json.loads(numfile)
   hits={x:js.get(x)==k[x] and type(js.get(x)) in ((int,float) if isinstance(k[x],(float,int)) else (str,)) for x in k}
   png=z.read('results/'+task+'/brief.png')
   im=Image.open(io.BytesIO(png));assert im.format=='PNG';wh=im.size;im.verify()
   Image.open(io.BytesIO(png)).load()
   ds.append(dict(src=num,task=task,sha=sha(png),archive=sha(f.read_bytes()),prediction=js,expected=k,matched=hits,extras=[x for x in js if x not in k],size=wh,bytes=png))

with open('records/样张对应.csv',encoding='utf-8-sig') as fh:
    info=list(csv.reader(fh))[1:]
ims={}
for item in ds:
    name=next(tag for tag,g,k,h in info if h==item['sha'] and g=='AB'[item['src']-1] and k==item['task'])
    item['id']=name
    ims[name]=item.pop('bytes')
ds.sort(key=lambda item:item['id'])
rs=list(csv.DictReader(open('records/ratings.tsv'),delimiter='\t'))
rank={x['id']:x for x in rs}
c1=[ln.rstrip().split('|') for ln in Path('records/chart-pass.txt').read_text().splitlines()]
charts={t[0]:t[2:] for t in c1}
def csvsave(name,rows):
 with open('checks/'+name+'.csv','w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(rows)
fields=[['组别','页号','题号','字段','参考值','提交值','一致']]
bars=[['组别','页号','题号','图示项目','图示值','条形起点横坐标','采样行坐标','实测像素宽度','按本图最长条折算的宽度','差值绝对值']]
evals=[['组别','页号','题号','主图判读','图中依据',*list(rs[0])[1:6],'整页判定','评审说明']]
k3={'用':'可直接用','改':'小改再用','退':'退回重做'}
data={}
for k in order:
    table=list(csv.reader(io.StringIO(a.read('cases/'+k+'/data.csv').decode('utf-8-sig'))))[1:]
    data[k]=[v for row in table for v in ([abs(int(row[j])-int(row[1])) for j in (2,3)] if k.startswith('B') else [int(row[2]),int(row[4])])]
widths={}
for a in ds:
 name,j,i=a['id'],a['task'],a['src']
 file=io.BytesIO(ims[name])
 assert hashlib.sha256(file.getvalue()).hexdigest()==a['sha']
 im=Image.open(file).convert('RGB')
 for k,t in a['expected'].items():fields.append(['AB'[i-1],name,j,k,t,a['prediction'][k],a['matched'][k]])
 if i==1:
  xs=215;ys=[374,418,490,532,606,648,722,764];v=data[j];labels=[d+t for d in ['周一','周二','周三','周四'] for t in '甲乙']
 else:
  xs=235;ys=[466,586];v=list(a['expected'].values())[1:3];labels=['甲','乙']
 ww=[]
 for n,y in enumerate(ys):
  pixel=im.getpixel((xs,y))
  count=0
  if pixel!=(255,255,255):
   assert max(pixel)-min(pixel)>30
   while im.getpixel((xs+count,y))==pixel:count+=1
  assert (v[n]>0)==(count!=0)
  ww.append(count)
 for n,y in enumerate(ys):
  theo=max(ww)*v[n]/max(v)
  bars.append(['AB'[i-1],name,j,labels[n],v[n],xs,y,ww[n],round(theo,2),round(abs(ww[n]-theo),2)])
 widths[(j,i)]=ww
 rr=rank[name]; grades=list(rr.values())[1:6]; v3=max(grades,key=lambda s:'用改退'.index(s));evals.append(['AB'[i-1],name,j,*charts[name],*[k3[r] for r in grades],k3[v3],rr['说明']])
assert widths['B194',1]==widths['B415',1] and widths['D369',1]==widths['D652',1]
print('Max diff',max(r[-1] for r in bars[1:]),'n',len(bars)-1,'zero',sum(not r[7] for r in bars[1:]))
for i in [1,2]:
 print('group','AB'[i-1],Counter(r[3] for r in evals[1:] if r[0]=='AB'[i-1]),Counter(r[-2] for r in evals[1:] if r[0]=='AB'[i-1]))
for n,r in [('核对结果',fields),('逐条测量',bars),('逐页评审',evals)]:csvsave(n,r)
