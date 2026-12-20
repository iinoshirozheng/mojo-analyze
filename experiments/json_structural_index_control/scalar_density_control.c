#include <stddef.h>
/* Valid JSON input only. Same contract as index16. */
size_t scalar_index(const unsigned char *s,size_t n,size_t *out) {
    size_t k=0; unsigned in=0,odd=0;
    for(size_t i=0;i<n;i++) {
        unsigned c=s[i];
        if(c=='\\') { odd^=1; continue; }
        if(c=='"' && !odd) in^=1;
        if(!in && (c=='{' || c=='}' || c=='[' || c==']' || c==':' || c==',')) out[k++]=i;
        odd=0;
    }
    return k;
}
