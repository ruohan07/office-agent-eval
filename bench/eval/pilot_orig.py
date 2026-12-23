"""Original answer and PNG-header checks extracted from pilot 0.1. Imported by checks and stress."""
import json, math, struct, zlib

def same(x,y):
    if type(y) in (float,int):
        return type(x) in (float,int) and (x==y or (isinstance(x,float) and math.isclose(x,y,rel_tol=0,abs_tol=1e-6)))
    return type(x) is type(y) and x==y

def unique(items):
    out={}
    for k,v in items:
        if k in out: raise ValueError('duplicate key')
        out[k]=v
    return out

def errors(ref, s):
    try:
        value=json.loads(s,object_pairs_hook=unique)
    except (ValueError, RecursionError):
        return ['JSON 无法解析或存在重复键']
    if type(value) is not dict:
        return ['最外层必须是对象']
    bad=['缺少 '+k if k not in value else '复核 '+k for k in ref if k not in value or not same(value[k],ref[k])]
    return bad+['多出字段 '+k for k in value.keys()-ref.keys()]

def png(path):
    if not path.is_file(): return '未交 PNG'
    with path.open('rb') as f:
        data=f.read(33)
        if len(data)!=33 or data[:16]!=bytes.fromhex('89504e470d0a1a0a0000000d49484452') or zlib.crc32(data[12:29])!=int.from_bytes(data[29:33],'big'):
            return '文件头异常'
        w,h=struct.unpack('>II', data[16:24])
        if not w or not h: return '尺寸异常'
        return 'PNG 头部可读，%d × %d'%(w,h)

