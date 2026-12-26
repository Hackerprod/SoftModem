/* Streaming unaligned PER reader for the public BCCH-DL-SCH SIB1 choice. */
#pragma once
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include "sib_schema.h"

typedef void (*sib_sink)(void *, unsigned, int64_t);
struct sib_stream {
    const uint8_t *data;
    int pos, limit, status, nodes;
    int begin[9], end[9];
    sib_sink sink;
    void *ctx;
};

/* A failed read consumes no following field. The maximum block is 128 bytes. */
static unsigned take_bits(struct sib_stream *s, int n)
{
    if (s->status || n < 0 || n > 30 || n > s->limit - s->pos) {
        if (!s->status) s->status = 1;
        return 0;
    }
    unsigned v = 0;
    while (n--) {
        v = (v << 1) | ((s->data[s->pos / 8] >> (7 - s->pos % 8)) & 1);
        s->pos++;
    }
    return v;
}

static int bounded(struct sib_stream *s, int lo, int hi)
{
    int width = 0;
    for (int range = hi - lo; range > 0; range >>= 1) width++;
    int v = lo + (int)take_bits(s, width);
    if (v > hi && !s->status) s->status = 2;
    return v;
}

/* Feed every decoded scalar, option map, length and choice to the local consumer. */
static void emit_field(struct sib_stream *s, int id, int64_t value)
{
    if (!s->status && s->sink) s->sink(s->ctx, id, value);
}

static void read_rule(struct sib_stream *s, int id, int depth)
{
    if (s->status) return;
    if (depth > 48 || ++s->nodes > 4096) { s->status = 3; return; }
    const struct sib_rule *r = &rules[id];
    int ext = r->ext && take_bits(s, 1);
    if (s->status) return;
    if (ext && r->kind != 5) { s->status = 3; return; }
    int n;
    switch (r->kind) {
    case 1: {
        int opts = 0;
        for (int j=0; j<r->count; j++) opts += rules[children[r->first+j]].optional;
        unsigned mask = take_bits(s, opts);
        emit_field(s,id,mask);
        for (int j=0; j<r->count && !s->status; j++) {
            int child = children[r->first+j];
            if (rules[child].optional && !(mask & (1u << --opts))) continue;
            if (!depth) s->begin[j] = s->pos;
            read_rule(s, child, depth+1);
            if (!depth) s->end[j] = s->pos;
        }
        break;
    }
    case 2:
        n = bounded(s,0,r->count-1);
        emit_field(s,id,n);
        if (!s->status) read_rule(s,children[r->first+n],depth+1);
        break;
    case 3:
        n = bounded(s,r->lo,r->hi);
        emit_field(s,id,n);
        for (int j=0; j<n && !s->status; j++) read_rule(s,children[r->first],depth+1);
        break;
    case 4:
        emit_field(s,id,bounded(s,r->lo,r->hi));
        break;
    case 5:
        if (!ext) n = bounded(s,0,r->lo-1);
        else {
            if (take_bits(s,1)) { s->status = 3; return; }
            n = take_bits(s,6);
            if (n >= r->hi && !s->status) s->status = 3;
            n += r->lo;
        }
        emit_field(s,id,n);
        break;
    case 6: emit_field(s,id,take_bits(s,1)); break;
    case 7: {
        n = bounded(s,r->lo,r->hi);
        int64_t v = 0;
        for (int j=0; j<n && !s->status; j++) v = (v<<1) | take_bits(s,1);
        emit_field(s,id,v);
        break;
    }
    case 8: {
        /* Length determinant and contained UPER are bounded by the outer PDU. */
        n = take_bits(s,8);
        if (n >= 128) { s->status = 3; return; }
        emit_field(s,id,n);
        int limit = s->limit, end = s->pos + 8*n;
        if (end > limit) { s->status=1; return; }
        if (r->count) {
            s->limit=end;
            read_rule(s,children[r->first],depth+1);
            if (!s->status && (end-s->pos>7 || take_bits(s,end-s->pos))) s->status=4;
            s->limit=limit;
        } else {
            for (int i=0;i<n && !s->status;i++) emit_field(s,id,take_bits(s,8));
        }
        break;
    }
    case 9: emit_field(s,id,0); break;
    default: s->status=3;
    }
}

/* Separate message bits from octet alignment and any transport padding. */
static int sib_read(struct sib_stream *s,const uint8_t *data,int bits,sib_sink sink,void *ctx)
{
    memset(s,0,sizeof(*s));
    s->data=data; s->limit=bits; s->sink=sink; s->ctx=ctx;
    if (!data || bits<2 || bits>1024 || take_bits(s,2)!=1) return s->status=2;
    read_rule(s,0,0);
    return s->status;
}

static int padding_or(const uint8_t *d,int from,int to)
{
    int value=0;
    for (int i=from;i<to;i++) value |= (d[i/8] >> (7-i%8)) & 1;
    return value;
}

