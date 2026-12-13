#ifndef CONTINUUM_PROCESS_H
#define CONTINUUM_PROCESS_H

#include "continuum.h"
#include <signal.h>

struct child { struct endpoint endpoint; int version; };
extern struct child children[4];
extern volatile sig_atomic_t cancelled;
void setup_run(void);
void reset_run(void);
void replace_service(enum role role, int version);
int transact(enum role role, enum operation operation, struct reply *reply);
int collect_checkpoint(void);
_Noreturn void fatal(const char *operation);
#endif
