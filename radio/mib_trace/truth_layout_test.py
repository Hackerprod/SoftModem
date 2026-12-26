# SPDX-License-Identifier: AGPL-3.0-or-later
"""Comprueba el orden real del receptor local sin consumir muestras ni usar un puerto."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile


def checked(path, digest):
    """Los fragmentos compilados proceden exclusivamente de la version auditada."""
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest().upper() != digest:
        raise ValueError('Cambio la fuente revisada de ' + path.name)
    return data.decode('utf8').replace('\r\n', '\n')


def body(src, name):
    """Tomar funciones completas y rechazar un nombre ambiguo."""
    if src.count(name) != 1:
        raise ValueError('Funcion ausente o ambigua ' + name)
    a = src.index(name)
    return src[a:src.index('\n}', a) + 2] + '\n'


def analyze(k,rv,n0,n1,nr):
    """Calcular las posiciones no nulas con el mapa inverso de las tres ramas."""
    if any(type(x) is not int for x in (k, rv, n0, n1, nr)):
        raise ValueError('Geometria no entera')
    if not (24 < k <= 1024 and k % 8 == 0 and 0 <= rv <= 3 and 0 < nr <= 50
            and 0 < n0 <= 7 * 24 * nr and n1 == 144 * nr):
        raise ValueError('Geometria incompatible con el ensayo')
    n=(k+4+31)//32
    kp=n*32
    d=kp-k-4
    def col(i):
        return n*int(f'{i%32:05b}'[::-1],2)+i//32
    m={}
    for i in range(k+4):
        m[col(i+d)]=(i,0)
        m[kp+2*col(i+d)]=(i,1)
        m[kp+2*col((i+d-1)%kp)+1]=(i,2)
    assert len(m)==3*(k+4)
    start=n*(2*((3*kp+8*n-1)//(8*n))*rv+2)
    order=[m[x] for x in sorted(m,key=lambda x:(x-start)%(3*kp))]
    edges=[n0,n0+80*nr,n0+n1]
    part=Counter()
    unique=Counter()
    for j in range(n0+n1):
        i,a=order[j%len(order)]
        if a==0 and i<k-24:
            band=next(group for group,b in enumerate(edges) if j<b)
            part[band]+=1
            unique[i]+=1
    return [part[i] for i in range(3)],dict(Counter(unique.values())),len(unique)==k-24


def source(root, tag):
    """Contrastar la ruta de la imagen con las funciones originales sin modificarla."""
    lt = root / 'src/components/lte_phy'
    codec = checked(lt / 'turbodecoder_gen.c', 'D63BD94DE8FA7E72C59ABA77276BC0B9FCA38F641C98CC89052DB1E3E843E6AB')
    app = checked(root / 'scratch/app_main.c', '2A30A8C623B352933FE7FFA216A331E7D021C83A51122C684522B4702DD23C0A')
    dl = checked(root / tag / 'dl_rar.c', '8C8F0D9AC7817EC85826DEB58E866A309ABCE15A90733A007B81969C69D663CF')
    image = (root / tag / 'app_main.c').read_text(encoding='utf8')
    for func in ('static int join_rv(int phase)', 'void sib_pair_llr(int16_t *demi, int k, int rv)\n{'):
        if body(app, func) != body(image, func):
            raise ValueError('Cambio el combinado de la primera lectura')
    if not __debug__:
        sys.exit('Ejecutar sin -O para activar todas las comprobaciones')
    for name in ('turbodecoder_gen','turbodecoder'):
        h=(root/'src/third_party/srsran/include/srsran/phy/fec/turbo'/(name+'.h')).read_text(encoding='utf-8')
        assert re.search(r'#define\s+SRSRAN_TCOD_RATE\s+3\b',h)
    assert '#define NINPUTS 2' in codec
    assert 'demi[i*3+j] = (wb[kidx]' in dl and 'float llr = -active[bi] * s * 20.0f;' in dl
    assert 'int n = 3 * (k + 4);' in app
    code=r'''
#include <stdint.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#define PHASE_CAPACITY 96
#define JOIN_BITS 1024
#define NINPUTS 2
#define SRSRAN_TCOD_RATE 3
static int16_t keep[3*(JOIN_BITS+4)];
static int16_t *join_soft=keep;
static struct {int phase;} phase_rows[2];
static int phase_count;
    '''
    code+=app[app.index('static struct join_result {'):app.index('} join_state;')+len('} join_state;')]
    code+='\n'+body(app,'static int join_rv(int phase)')+body(app,'void sib_pair_llr(int16_t *demi, int k, int rv)\n{')
    code+=body(codec,'void tdec_gen_extract_input(')+body(codec,'void tdec_gen_decision_byte(')
    geometry=set()
    for src in ('balance','scratch'):
        for row in json.load(open(src+'.json'))['sessions']:
            if row['status']!='complete' or len(row['transport']['packets'])!=192:continue
            for p,q,j in zip(row['ph'][8:],row['qual'][8:],row['join'][8:]):
                if j['trust']:
                    geometry.add((q['k'],p['rv'],q['n0'],q['n1'],q['nr']))
    expected={}
    for v in sorted(geometry):
        group,counts,cover=analyze(*v)
        if not cover: raise RuntimeError('systematic uncovered')
        expected[v]=group+[counts.get(1,0),counts.get(2,0)]
    code+='#define NCOLS_RM 32\n'
    code+=dl[dl.index('static const uint8_t RMPERM[32]'):dl.index('static int rm_isdummy(')]+body(dl,'static int rm_isdummy(')
    code+=r'''
static int check(int k,int rv,int n0,int n1,int nr,int d0,int d1,int tail,int one,int two) {
 enum { CAP = 3 * 32 * ((JOIN_BITS + 4 + 31) / 32) };
 int address[CAP],rep[JOIN_BITS]={0},where[3]={0};
 if(k<=24||k>JOIN_BITS||k%8||rv<0||rv>3||nr<=0||nr>50)return 1;
 int rows=(k+4+31)/32,kp=32*rows,nd=kp-k-4;
 int jp=rows*(24*rv+2);
 for(int i=0;i<3*kp;i++)address[i]=-1;
 for(int i=0;i<k-24;i++) address[RMPERM[(i+nd)%32]*rows+(i+nd)/32]=i;
 for(int ord=0;ord<n0+n1;ord++){
  while(rm_isdummy(jp,kp,rows,nd))jp=(jp+1)%(3*kp);
  if(address[jp]>=0) {
   rep[address[jp]]++;
   where[ord<n0?0:ord<n0+80*nr?1:2]++;
  }
  jp=(jp+1)%(3*kp);
 }
 int a=0,b=0;
 for(int i=0;i<k-24;i++){a+=rep[i]==1;b+=rep[i]==2;}
 if (a!=one||b!=two||a+b!=k-24||where[0]!=d0||where[1]!=d1||where[2]!=tail)return 1;
 printf("K %d rv %d n %d zones %d %d %d once %d twice %d\n",k,rv,k-24,d0,d1,tail,a,b);
 return 0;
}
int main(void){
    '''
    for key,values in expected.items(): code+=' if(check('+','.join(map(str,(*key,*values)))+')) return 7;\n'
    code+=r'''
 int16_t x[3090]={0},y[3090]={0},sy[1030],p[1030],t[1030],z[1030];
 uint8_t data[128],out[128];
 unsigned trials=0;
 for(int k=32;k<=JOIN_BITS;k+=8) for(int phase=0;phase<=2;phase+=2) {
  size_t bytes=3*(k+4)*sizeof(int16_t);
  for(int i=0;i<k/8;i++)data[i]=(uint8_t)(i*91+k+phase*22+13);
  for(int i=0;i<k;i++){
   x[3*i]=((data[i/8]>>(7-i%8))&1)?(i%115+1):-(i%115+1);
   x[3*i+1]=-x[3*i];x[3*i+2]=100;
  }
  for(int i=0;i<3*(k+4);i++)y[i]=(i&1)?INT16_MIN:INT16_MAX;
  phase_rows[0].phase=phase;phase_rows[1].phase=phase+4;
  join_rows[0].mix=join_rows[1].mix=1; join_rows[1].used=0;
  phase_count=1;join_state.current=join_rows;join_state.second=false;join_state.k=0;
  sib_pair_llr(x,k,join_rv(phase)^1);
  if(join_state.k)return 1;
  sib_pair_llr(x,k,join_rv(phase));
  if(join_state.k!=k||memcmp(keep,x,bytes))return 2;
  tdec_gen_extract_input(keep,sy,p,t,z,k);
  tdec_gen_decision_byte(sy,out,k);
  if(memcmp(out,data,k/8))return 3;
  for(int i=0;i<k;i++)if(sy[i]!=x[3*i]||t[i]!=x[3*i+1]||z[i]!=x[3*i+2])return 4;
  phase_count=2;join_state.current=join_rows+1;join_state.second=true;
  sib_pair_llr(y,k-8,join_rv(phase+4));
  if(join_rows[1].used||memcmp(keep,x,bytes))return 5;
  sib_pair_llr(y,k,join_rv(phase+4));
  if(!join_rows[1].used||memcmp(keep,x,bytes))return 6;
  trials++;
 }
 printf("layout checks %u\n",trials);
 return 0;
}
    '''
    return code


def run(code):
    """Compilar solo en el directorio temporal del usuario con las herramientas instaladas."""
    vswhere=Path(os.environ['ProgramFiles(x86)'])/'Microsoft Visual Studio/Installer/vswhere.exe'
    vs=subprocess.check_output([str(vswhere),'-latest','-products','*','-requires','Microsoft.VisualStudio.Component.VC.Tools.x86.x64','-find','VC/Auxiliary/Build/vcvars64.bat'],text=True).strip()
    assert vs and Path(vs).is_file()
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)
        (p/'audit.c').write_text(code,encoding='utf8')
        (p/'audit.cmd').write_text('@echo off\ncall "'+vs+'" >NUL\nif errorlevel 1 exit /b 1\ncl /nologo /O2 /std:c11 /W3 /utf-8 audit.c /Fe:audit.exe\n',encoding='ascii')
        subprocess.run([str(p/'audit.cmd')],cwd=d,check=True)
        subprocess.run([str(p/'audit.exe')],cwd=d,check=True)


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[2] not in ('scratch', 'truth', 'boundary'):
        sys.exit('truth_layout_test.py RUTA_DE_COMPILACION scratch|truth|boundary')
    run(source(Path(sys.argv[1]).resolve(), sys.argv[2]))
