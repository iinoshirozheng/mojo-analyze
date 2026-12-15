#include <emmintrin.h>
#include <stddef.h>
#include <stdint.h>
static unsigned eq(__m128i v, int c) {
    return (unsigned)_mm_movemask_epi8(_mm_cmpeq_epi8(v, _mm_set1_epi8((char)c)));
}
/* Valid JSON input only. Output punctuation offsets outside strings, not a parser. */
size_t index16(const unsigned char *s, size_t n, size_t *out) {
    size_t k=0, last=0; unsigned in=0, odd=0;
    for (size_t b=0; b<n;) {
        unsigned q=0, bs=0, p=0;
        size_t len=n-b<16?n-b:16;
        if (len==16) {
            __m128i v=_mm_loadu_si128((const __m128i *)(s+b));
            q=eq(v,'"'); bs=eq(v,'\\');
            p=eq(v,'{')|eq(v,'}')|eq(v,'[')|eq(v,']')|eq(v,':')|eq(v,',');
        } else for (size_t j=0;j<len;j++) {
            unsigned bit=1u<<j;
            switch(s[b+j]) {
            case '"': q|=bit; break; case '\\': bs|=bit; break;
            case '{': case '}': case '[': case ']': case ':': case ',': p|=bit;
            }
        }
        unsigned events=q|bs|p;
        while(events) {
            unsigned j=__builtin_ctz(events), bit=1u<<j;
            size_t i=b+j; events &= events-1;
            if (i==0 || i-1!=last) odd=0;
            if (bs&bit) odd^=1;
            else {
                if ((q&bit) && !odd) in^=1;
                if ((p&bit) && !in) out[k++]=i;
                odd=0;
            }
            last=i;
        }
        b+=len;
    }
    return k;
}
