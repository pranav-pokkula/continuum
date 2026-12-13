#include "counter.h"
#include <assert.h>
#include <stdio.h>

int main(void)
{
    for (int receipts = 0; receipts <= 1; ++receipts) {
        struct record record = {0};
        assert(store_record(record) == 0);
        int duplicate = -1;
        assert(apply_increment(&record, OP_ID, receipts, &duplicate) == 0);
        assert(record.count == 1 && !duplicate);
        struct record reopened = {-1, -1};
        assert(load_record(&reopened) == 0);
        assert(reopened.receipt_id == (receipts ? OP_ID : 0));
        assert(apply_increment(&reopened, OP_ID, receipts, &duplicate) == 0);
        assert(duplicate == receipts);
        struct record final;
        assert(load_record(&final) == 0);
        assert(final.count == (receipts ? 1 : 2));
    }
    FILE *invalid = fopen("counter", "wb");
    assert(invalid && fputs("COUNTER1 1 4107\nextra", invalid) >= 0 && !fclose(invalid));
    struct record record;
    assert(load_record(&record) == -1);
    invalid = fopen("counter", "wb");
    static const char padded[] = "COUNTER1 1 4107\n";
    assert(invalid && fwrite(padded, 1, sizeof(padded), invalid) == sizeof(padded));
    assert(!fclose(invalid));
    assert(load_record(&record) == -1);
    puts("PASS host counter persistence, duplicate effects, receipts and malformed record detection");
}
