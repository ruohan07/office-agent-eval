"""Controlled checker tests. Perturbations are constructed, never attributed to a model."""
import tempfile,json,zipfile,sys
from pathlib import Path
from io import BytesIO
from PIL import Image, ImageDraw
from checks import audit, field, pic, evaluate, ROOT, PAIRS, M, INV
from pilot_orig import png
def perturb(src,case):
    if case=='截断':return src[:33]
    im=Image.open(BytesIO(src)).convert('RGB')
    if case=='白页':im=Image.new('RGB',im.size,'white')
    if case=='错图改页脚':
        # Mark the simulated print batch, without touching the substantive chart.
        draw=ImageDraw.Draw(im)
        draw.rectangle((24,im.height-18,128,im.height-12),fill='#315355')
    buf=BytesIO()
    im.save(buf,format='PNG')
    return buf.getvalue()
def run():
    audit()
    cases=['原样','错答','截断','白页','错图','错图改页脚']
    results=[]
    def ref(c,f):return (ROOT/'reference'/c/f).read_bytes()
    with tempfile.TemporaryDirectory() as td:
        tmp=Path(td)
        partner={a:b for x,y in PAIRS for a,b in [(x,y),(y,x)]}
        for c in M.values():
            other=partner[c]
            otherimg=ref(other,'brief.png')
            digest=pic(otherimg)[1]
            for case in cases:
                src=ref(other if case=='错答' else c,'answer.json')
                img=otherimg if case in ['错图','错图改页脚'] else ref(c,'brief.png')
                if case in ['截断','白页','错图改页脚']:img=perturb(img,case)
                err=field(c,src)
                p=tmp/'brief.png'
                p.write_bytes(img)
                v0=bool(err) or '头部可读' not in png(p)
                reason,h=pic(img)
                v1=bool(err or reason or (h and h==digest))
                results.append(dict(id=INV[c],condition=case,old_flag=v0,new_flag=v1))
        # Also check the end-to-end reader using temporary files with no model provenance.
        for gap in [False,True]:
            out=tmp/'fixture.zip'
            with zipfile.ZipFile(out,'w') as z:
                for i,c in M.items():
                    if gap and c=='01':continue
                    for f in ['answer.json','brief.png']:
                        z.writestr('results/'+i+'/'+f,ref(c,f))
            a=evaluate(out)
            assert a['correct_pairs']==6-int(gap) and a['complete_files']==a['readable_nonblank']==12-int(gap)
        assert field('01',b'{"saturday_orders":0,"observed_days":6,"preference_proven":false}')
        assert field('03',b'{"total":1712,"overdue":false,"follow_up":[]}')
    for case in cases:
        r=[x for x in results if x['condition']==case]
        print(case,len(r),sum(x['old_flag'] for x in r),sum(x['new_flag'] for x in r))
    dest=Path(sys.argv[1] if len(sys.argv)>1 else 'stress_results.json')
    dest.write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
if __name__=='__main__':run()
