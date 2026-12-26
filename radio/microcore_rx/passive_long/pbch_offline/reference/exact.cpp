// Exact circular maximum correlation. This program never inspects a CRC.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <string>
using namespace std;

struct Path {
    int score;
    uint64_t count;
    uint64_t word;
};

// The newest bit occupies the low position. CRC-blind ties retain the
// smallest unsigned message while counting all distinct maximizing paths.
static Path best(Path a, Path b) {
    if (a.score != b.score) return a.score > b.score ? a : b;
    return {a.score, a.count+b.count, min(a.word,b.word)};
}

static int sign_for(unsigned value) {
    int sign=1;
    while (value) {
        if (value & 1) sign=-sign;
        value >>= 1;
    }
    return sign;
}

// Advance one chip at a time, discarding the first 1600 outputs.
static int chip(uint32_t &a, uint32_t &b) {
    const int sign=((a^b)&1) ? -1 : 1;
    const uint32_t u=(a^(a>>3))&1, v=(b^(b>>1)^(b>>2)^(b>>3))&1;
    a=(a>>1)|(u<<30);
    b=(b>>1)|(v<<30);
    return sign;
}

static Path solve(const string &symbols, uint32_t &a, uint32_t &b) {
    // Sort the 40 actual positions by their transmitted column and row.
    int index[40];
    for (int t=0;t<40;t++) {
        int pos=t+24, col=(pos%32)^1, reversed=0;
        for (int k=0;k<5;k++) reversed=(reversed<<1)|((col>>k)&1);
        index[t]=2*reversed+pos/32;
    }
    int serial[120]={};
    for (int k=0;k<480;k++) {
        int x=symbols[k]=='+'?1:symbols[k]=='-'?-1:0;
        serial[k%120]+=x*chip(a,b);
    }
    int branch[40][64];
    for (int t=0;t<40;t++) {
        int rank=0;
        for (int i=0;i<40;i++) rank+=index[i]<index[t];
        for (int s=0;s<64;s++) {
            branch[t][s]=serial[rank]*sign_for(s&109u)
                        +serial[rank+40]*sign_for(s&79u)
                        +serial[rank+80]*sign_for(s&87u);
        }
    }

    Path result={-10000,0,0};
    for (int first=0;first<64;first++) {
        Path work[2][64];
        auto in=work[0], out=work[1];
        for (int k=0;k<64;k++) in[k]={-10000,0,0};
        in[first]={0,1,0};
        for (int t=0;t<40;t++) {
            for (int s=0;s<64;s++) {
                // The two predecessors differ only in the oldest bit, which
                // participates in all three convolutional generator taps.
                Path lo=in[s>>1], hi=in[(s>>1)+32];
                lo.score+=branch[t][s];
                hi.score-=branch[t][s];
                Path winner=best(lo,hi);
                winner.word=(winner.word<<1)|(s&1);
                out[s]=winner;
            }
            swap(in,out);
        }
        result=best(result,in[first]);
    }
    return result;
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);
    unsigned id,pci;
    string symbols;
    while (cin>>id>>pci>>symbols) {
        if (pci>=504 || symbols.size()!=480 || symbols.find_first_not_of("+-0")!=string::npos)
            return 2;
        uint32_t a=1,b=pci;
        for (int k=0;k<1600;k++) chip(a,b);
        for (int seg=0;seg<4;seg++) {
            Path p=solve(symbols,a,b);
            if (!p.count || p.count>(1ULL<<40) || p.score>480 || p.score<0) return 3;
            cout<<id<<" "<<seg<<" "<<p.score<<" "<<p.count<<" "<<p.word<<"\n";
        }
    }
    return cin.eof()?0:4;
}
