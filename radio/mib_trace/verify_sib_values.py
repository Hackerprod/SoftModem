"""Host-only cross-check of all scalar events on synthetic ASN.1 messages."""
from ctypes import CDLL, CFUNCTYPE,c_void_p,c_uint,c_longlong,c_char_p,c_int
import sys
from gen_sib_vectors import SCHEMA,make_sib1
from gen_sib_schema import ROOT,by_identity

def expected(t,v):
    i=by_identity[id(t)]
    if t.TYPE=='SEQUENCE':
        mask=0
        for k in t._root_opt:mask=2*mask+int(k in v)
        yield i,mask
        for key in t._root:
            if key in v:yield from expected(t._cont[key],v[key])
    elif t.TYPE=='SEQUENCE OF':
        yield i,len(v)
        for sub in v:yield from expected(t._cont,sub)
    elif t.TYPE=='CHOICE':
        yield i,t._root.index(v[0])
        yield from expected(t._cont[v[0]],v[1])
    elif t.TYPE=='ENUMERATED':yield i,(t._root+list(t._ext or ())).index(v)
    elif t.TYPE=='BIT STRING':yield i,v[0]
    elif t.TYPE=='OCTET STRING':
        if t._const_cont:
            inner=t._const_cont
            inner.set_val(v[1])
            yield i,len(inner.to_uper())
            yield from expected(inner,v[1])
        else:
            yield i,len(v)
            for b in v:yield i,b
    else:yield i,int(v)

callback=CFUNCTYPE(None,c_void_p,c_uint,c_longlong)
fn=CDLL(sys.argv[1]).verify_synthetic
fn.argtypes=[c_char_p,c_int,callback]
total=0
for k in range(96):
    m=make_sib1(k%48)
    sib=m['message'][1][1]
    if k>=48:
        sib['schedulingInfoList'][0]['sib-MappingInfo']=['sibType19-v1250','sibType29-v1610']
        sib['cellAccessRelatedInfo']['plmn-IdentityList'][0]['plmn-Identity']['mnc']=[0,0,1]
    SCHEMA.set_val(m)
    b=SCHEMA.to_uper_ws()
    bits=SCHEMA._struct[0].get_bl()
    SCHEMA.from_uper(b)
    ref=list(expected(ROOT,SCHEMA.get_val()['message'][1][1]))
    got=[]
    result=fn(b,len(b),callback(lambda _,i,v:got.append((i,v))))
    assert result==bits and ref==got,(k,result,bits,len(ref),len(got),[(a,b) for a,b in zip(ref,got) if a!=b][:3])
    total+=len(ref)
print('PASS 96 synthetic PDUs',total,'decoded values and structural events')

