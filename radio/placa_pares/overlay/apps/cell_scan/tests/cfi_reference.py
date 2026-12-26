"""Independent 50 PRB PCFICH reference test in the frequency domain."""
import math
import random

def gold(seed, n):
    a = [1] + [0]*30
    b = [(seed >> i)&1 for i in range(31)]
    for i in range(1600+n):
        a.append(a[i]^a[i+3])
        b.append(b[i]^b[i+1]^b[i+2]^b[i+3])
    return [1-2*(a[i]^b[i]) for i in range(1600,1600+n)]

def signs(pci,sf):
    return gold(512*(sf+1)*(2*pci+1)+pci,32)

def pilots(pci,l):
    x = gold(1024*(78+l)*(2*pci+1)+2*pci+1,320)
    return [complex(x[i],x[i+1])/math.sqrt(2) for i in range(120,320,2)]

words = [[1-2*int(bit) for bit in (pattern*11)[:32]] for pattern in ['000','011','101','110']]
channels = [1+.25j,-.4+1j,.3-.7j,.8+.5j]

def make_grid(pci,q,sf=5):
    grid = [[0j]*600 for _ in range(2)]
    for p,h in enumerate(channels):
        for i,ref in enumerate(pilots(pci,p//2)):
            grid[p//2][6*i+(pci+3*(p%2))%6] = h*ref
    bits = [a*b for a,b in zip(words[q],signs(pci,sf))]
    symbols = [complex(a,b)/2 for a,b in zip(bits[::2],bits[1::2])]
    pos = []
    for offset in (0,150,300,450):
        start = (6*pci+offset)%600
        pos.extend(k for k in range(start,start+6) if not grid[0][k])
    for i in range(0,16,2):
        x,y = symbols[i:i+2]
        h,g = channels[i//2%2::2]
        grid[0][pos[i]] = h*x-g*y.conjugate()
        grid[0][pos[i+1]] = h*y+g*x.conjugate()
    return grid

def check(grid,pci,sf):
    h = []
    for l in range(2):
        refs = pilots(pci,l)
        for v in [0,3]:
            h.append(sum(y/r for y,r in zip(grid[l][(pci+v)%6::6],refs))/100)
    soft = []
    for reg in range(4):
        k = 6*((pci+25*reg)%100)
        data = [grid[0][k+i] for i in range(6) if i%3 != pci%3]
        for p in range(2):
            x,y = data[p*2:p*2+2]
            a,b = h[p],h[p+2]
            power = abs(a)**2+abs(b)**2
            for z in [a.conjugate()*x+b*y.conjugate(),a.conjugate()*y-b*x.conjugate()]:
                soft.extend([z.real/power,z.imag/power])
    norm = math.sqrt(32*sum(x*x for x in soft))
    scores = sorted([(sum(x*y*z for x,y,z in zip(soft,signs(pci,sf),w))/norm,i)
                     for i,w in enumerate(words)],reverse=True)
    return scores[0][1] if scores[0][0]>=.8 and scores[0][0]-scores[1][0]>=.35 else 0

rng = random.Random(125)
for pci in [0,1,2,97,98,99,503]:
    for q in range(4):
        grid = make_grid(pci,q)
        assert check(grid,pci,5)==q
        assert check(grid,pci,6)==0
        assert check(make_grid(pci,q,6),pci,5)==0
    for _ in range(20):
        grid = make_grid(pci,1)
        for i in range(600):
            if i%3 != pci%3:
                grid[0][i] = complex(rng.gauss(0,1),rng.gauss(0,1))
        assert check(grid,pci,5)==0
print("PASS reference CFI 1/2/3, reserved, wrong sequence, noise, band wrap, six shifts")
