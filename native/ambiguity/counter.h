#ifndef COUNTER_H
#define COUNTER_H
enum { OP_ID = 4107, INTERRUPTION = 75 };
enum fault { NO_FAULT, BEFORE_EFFECT, AFTER_EFFECT };
enum policy { RETRY, SKIP, DIAGNOSE, RECEIPT };
enum operation { READY, INCREMENT, INSPECT, STOP };
struct record { int count, receipt_id; };
struct request { int magic, operation, op_id; };
struct reply { int magic, value, was_duplicate; };
int store_record(struct record value);
int load_record(struct record *value);
int apply_increment(struct record *value, int op_id, int use_receipts, int *deduplicated);
#endif
