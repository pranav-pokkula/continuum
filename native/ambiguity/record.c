#include "counter.h"

#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

/* Keep the key and its effect in one published record. Only one writer runs. */
int store_record(struct record value)
{
    FILE *out = fopen("counter.next", "wb");
    if (!out) return -1;
    int bad = fprintf(out, "COUNTER1 %d %d\n", value.count, value.receipt_id) < 0 ||
              fflush(out) != 0 || fsync(fileno(out)) != 0;
    if (fclose(out)) bad = 1;
    if (bad) return -1;
    return rename("counter.next", "counter");
}

int load_record(struct record *value)
{
    char buffer[64] = {0};
    FILE *in = fopen("counter", "rb");
    if (!in) return -1;
    size_t n = fread(buffer, 1, sizeof(buffer)-1, in);
    int bad = !feof(in) || ferror(in);
    if (fclose(in) || bad) return -1;
    /* Exact canonical records keep malformed persistent data distinct from zero. */
    for (int count = 0; count <= 2; ++count) {
        for (int seen = 0; seen <= 1; ++seen) {
            char expected[64];
            int id = seen ? OP_ID : 0;
            int len = snprintf(expected, sizeof(expected), "COUNTER1 %d %d\n", count, id);
            if ((size_t)len == n && memcmp(buffer, expected, n) == 0) {
                *value = (struct record){count, id};
                return 0;
            }
        }
    }
    errno = EINVAL;
    return -1;
}

int apply_increment(struct record *value, int op_id, int use_receipts, int *deduplicated)
{
    if (op_id != OP_ID || value->count > 1) { errno = EINVAL; return -1; }
    *deduplicated = use_receipts && value->receipt_id == op_id;
    if (*deduplicated) return 0;
    struct record next = {value->count + 1, use_receipts ? op_id : 0};
    if (store_record(next)) return -1;
    *value = next;
    return 0;
}
