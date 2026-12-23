"""Check structured answers and the integrity of PNG files. No code from the submission is run."""
import hashlib, json, sys, warnings, zipfile
from io import BytesIO
from pathlib import Path
from PIL import Image
from keygen import ROOT,keys,PAIRS
from pilot_orig import errors
M=json.loads((ROOT/'eval/mapping.json').read_text(encoding='utf8'))
INV={c:i for i,c in M.items()}
K=keys()
def audit():
    for line in (ROOT/'docs/freeze.sha256').read_text(encoding='utf8').splitlines():
        h,p=line.split('  ',1)
        assert hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h,'Input changed: '+p
    assert len(M)==12 and set(M.values())==set(K)
    assert (ROOT/'docs/blind.sha256').read_text(encoding='utf8').splitlines()[1].split()[0]==hashlib.sha256((ROOT/'eval/mapping.json').read_bytes()).hexdigest()
    assert K==json.loads((ROOT/'eval/keys.json').read_text(encoding='utf8'))
def pic(src):
    if src is None: return '未交图',None
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error',Image.DecompressionBombWarning)
            with Image.open(BytesIO(src),formats=['PNG']) as im:
                if im.width*im.height>20000000: return '超过本地核验像素上限',None
                im.verify()
            with Image.open(BytesIO(src),formats=['PNG']) as im:
                a=im.convert('RGBA')
                p=Image.new('RGB',im.size,'white')
                p.paste(a,mask=a.getchannel('A'))
                if all(lo==hi for lo,hi in p.getextrema()):return '纯色或全透明',None
                digest=hashlib.sha256(str(p.size).encode()+p.tobytes()).hexdigest()
                return '',digest
    except Exception: return '图片无法完整解码',None
def field(code,src):
    if src is None:return ['未交 JSON']
    try: return errors(K[code],src.decode('utf-8-sig'))
    except (UnicodeError,RecursionError,ValueError):return ['JSON 读取失败']
def evaluate(path):
    audit()
    by={}
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if len(names)>600:raise ValueError('Too many files')
        if len([p for p in names if p=='run.json'])!=1:meta='缺失或重名'
        else:
            try:
                assert z.getinfo('run.json').file_size<500000
                run=json.loads(z.read('run.json').decode('utf-8-sig'))
                need=set('product version date tools mode order missing notes'.split())
                assert isinstance(run,dict)
                meta='缺项目 '+', '.join(sorted(need-set(run))) if need-set(run) else '记录齐全，内容须复核'
                if run.get('order')!=list(M):meta+='，顺序有变化'
            except Exception:meta='记录格式异常'
        def read(p,lim):
            if names.count(p)!=1:return None
            try:
                if z.getinfo(p).file_size>lim:return None
                return z.read(p)
            except Exception:return None
        for i,c in M.items():
            loc='results/'+i+'/'
            raw=read(loc+'answer.json',200000)
            img=read(loc+'brief.png',25000000)
            err=field(c,raw)
            reason,hashval=pic(img)
            by[c]=dict(id=i,missing=raw is None or img is None,fields=err,picture=reason,pixel_hash=hashval,review='必看图')
    pairchecks=[]
    for a,b in PAIRS:
        u,v=by[a],by[b]
        dupe=bool(u['pixel_hash']) and u['pixel_hash']==v['pixel_hash']
        if dupe:u['review']=v['review']='同组像素完全相同，优先复核'
        pairchecks.append(dict(ids=[INV[a],INV[b]],duplicate=dupe,both_fields_ok=not (u['fields'] or v['fields'])))
    return dict(run_record=meta,archive_sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(),
        complete_files=sum(not e['missing'] for e in by.values()),correct_fields=sum(not e['fields'] for e in by.values()),
        readable_nonblank=sum(not e['picture'] for e in by.values()),correct_pairs=sum(p['both_fields_ok'] for p in pairchecks),
        pairs=pairchecks,details=list(by.values()))
def main():
    p=Path(sys.argv[1])
    s=evaluate(p)
    out=Path(sys.argv[2]) if len(sys.argv)>2 else p.with_suffix('.checks')
    out.mkdir(exist_ok=True,parents=True)
    (out/'checks.json').write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding='utf-8')
    rows=['# 结构与文件检查','',f"收齐 {s['complete_files']}/12　字段全对 {s['correct_fields']}/12　同组字段均对 {s['correct_pairs']}/6　图片可读且非纯色 {s['readable_nonblank']}/12",
    '', '批次信息　'+s['run_record'],'','| 盲号 | 关键字段 | 文件检查 | 下一步 |','|---|---|---|---|']
    for e in s['details']:
        err='、'.join(e['fields']).replace('|','/').replace('\n',' ') or '通过'
        rows.append(f"|{e['id']}|{err}|{e['picture'] or '通过'}|{e['review']}|")
    rows+=['','图上文字、图表与证据边界须另行逐题评审。未交包括缺件、重名、路径不符、解包失败和超过上限，请回看压缩包目录。']
    (out/'checks.md').write_text('\n'.join(rows),encoding='utf-8')
    print(rows[2])
if __name__=='__main__': main()
