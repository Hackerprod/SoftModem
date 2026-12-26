"""Visit every schema rule on synthetic UPER messages. This is syntax coverage."""
from gen_sib_schema import ROOT, by_identity, children_for, rules
from verify_sib_values import expected,fn,callback,SCHEMA

paths={}
def visit(node,path):
    if id(node) in paths:return
    path=path+[id(node)]
    paths[id(node)]=path
    for item in children_for(node,node.TYPE):visit(item,path)
visit(ROOT,[])
def sample(t,needed,high):
    def sub(y):return sample(y,needed,high)
    r=rules[by_identity[id(t)]]
    if t.TYPE=='SEQUENCE':
        return {k:sub(t._cont[k]) for k in t._root if k in t._root_mand or id(t._cont[k]) in needed}
    if t.TYPE=='CHOICE':
        k=next((k for k in t._root if id(t._cont[k]) in needed),t._root[0])
        return (k,sub(t._cont[k]))
    if t.TYPE=='SEQUENCE OF':
        return [sub(t._cont) for _ in range(max(1,r['lo']))]
    if t.TYPE=='ENUMERATED':return (t._root+list(t._ext or ()))[-1 if high else 0]
    if t.TYPE=='INTEGER':return r['hi' if high else 'lo']
    if t.TYPE=='BOOLEAN':return high
    if t.TYPE=='NULL':return 0
    if t.TYPE=='BIT STRING':return ((1<<r['lo'])-1 if high else 0,r['lo'])
    if t.TYPE=='OCTET STRING':
        if t._const_cont:return (t._const_cont._typeref.called[1],sub(t._const_cont))
        return b'\x02\x07'
    raise ValueError(t.TYPE)

used=set()
count=0
for path in paths.values():
    for high in (False,True):
        sib=sample(ROOT,set(path),high)
        SCHEMA.set_val({'message':('c1',('systemInformationBlockType1',sib))})
        raw=SCHEMA.to_uper_ws()
        bits=SCHEMA._struct[0].get_bl()
        SCHEMA.from_uper(raw)
        ref=list(expected(ROOT,SCHEMA.get_val()['message'][1][1]))
        out=[]
        actual=fn(raw,len(raw),callback(lambda _,i,v:out.append((i,v))))
        assert len(raw)<=128 and actual==bits and ref==out,(by_identity[path[-1]],actual,bits,len(raw))
        used.update(i for i,v in out)
        count+=1
assert len(used)==len(rules)
print('PASS',count,'schema paths, low/high constraints,',len(used),'rules')

