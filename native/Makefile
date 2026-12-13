QCC ?= qcc
QNX_VARIANT ?= gcc_ntox86_64
BUILD ?= ../build/native
CPPFLAGS += -D_QNX_SOURCE -Iinclude
CFLAGS += -std=c11 -O2 -Wall -Wextra -Werror
COMPILE = $(QCC) -V$(QNX_VARIANT) $(CPPFLAGS) $(CFLAGS)
COMMON = $(BUILD)/ipc.o $(BUILD)/state.o
SERVICE_COMMON = $(COMMON) $(BUILD)/workload.o
ROLES = sensor controller config
VERSIONED = $(foreach role,$(ROLES),$(addprefix $(BUILD)/$(role)-v,1 2))

.PHONY: all
all: $(BUILD)/continuum-runner $(VERSIONED)

$(BUILD):
	mkdir -p "$@"

$(BUILD)/%.o: services/%.c include/continuum.h | $(BUILD)
	$(COMPILE) -c $< -o "$@"

$(BUILD)/continuum-runner: runner/main.c runner/process.c runner/process.h include/continuum.h $(COMMON)
	$(COMPILE) runner/main.c runner/process.c $(COMMON) -o "$@"

define service_rule
$(BUILD)/$(1)-v%: services/main.c include/continuum.h $(SERVICE_COMMON)
	$$(COMPILE) -DSERVICE_ROLE=$(2) -DSERVICE_VERSION=$$* $$< $$(SERVICE_COMMON) -o "$$@"
endef
$(eval $(call service_rule,sensor,SENSOR))
$(eval $(call service_rule,controller,CONTROLLER))
$(eval $(call service_rule,config,CONFIG))
