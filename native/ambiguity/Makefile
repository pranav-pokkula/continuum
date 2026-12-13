QCC ?= qcc
QNX_VARIANT ?= gcc_ntox86_64
BUILD ?= ../../build/ambiguity
CFLAGS += -std=c11 -D_QNX_SOURCE -O2 -Wall -Wextra -Werror

.PHONY: all
all: $(BUILD)/counter-lab

$(BUILD)/counter-lab: counter.c record.c counter.h
	mkdir -p "$(BUILD)"
	$(QCC) -V$(QNX_VARIANT) $(CFLAGS) counter.c record.c -o "$@"
