# q4 - C11 inference engine for Qwen4-35B-A3B on GGML.
#
# Our sources are C11 only (see AGENTS.md). GGML is built by its own CMake as
# shared libraries; we only use its C headers. `make` also brings the GGML
# build up to date (a no-op unless third_party/ggml changed, e.g. a patch).

CC       ?= cc
CFLAGS   ?= -O3 -g
CFLAGS   += -std=c11 -D_DARWIN_C_SOURCE -D_POSIX_C_SOURCE=200809L -Wall -Wextra -Wshadow -Wno-unused-function \
            -Isrc -Ithird_party/ggml/include -Ithird_party/linenoise -Ithird_party/stb

GGML_SRC   := third_party/ggml
GGML_BUILD := build/ggml
GGML_LIBDIRS := $(GGML_BUILD)/src $(GGML_BUILD)/src/ggml-metal $(GGML_BUILD)/src/ggml-blas
GGML_LIB   := $(GGML_BUILD)/src/libggml.dylib
LDFLAGS    += $(foreach d,$(GGML_LIBDIRS),-L$(d) -Wl,-rpath,$(abspath $(d))) -lggml -lggml-base -lggml-cpu -lm -pthread

# The sources are four files and one header (AGENTS.md, "Layout"). main() is
# in qwen4_chat.c; the tests have a main() of their own, so they link a copy of
# that file built with -DQ4_NO_MAIN.
ENGINE_SRC := src/qwen4.c src/qwen4_agent.c src/qwen4_cdp.c
ENGINE_OBJ := $(ENGINE_SRC:src/%.c=build/obj/%.o)
CHAT_OBJ   := build/obj/qwen4_chat.o
CHAT_TEST  := build/obj/qwen4_chat_nomain.o
LN_OBJ     := build/obj/linenoise.o
STB_OBJ    := build/obj/stb_image.o

.PHONY: all ggml test tools oracle quaerens clean distclean

all: ggml build/q4

ggml: $(GGML_LIB)
	cmake --build $(GGML_BUILD) -j

$(GGML_LIB):
	cmake -S $(GGML_SRC) -B $(GGML_BUILD) -G Ninja -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=ON \
	      -DGGML_METAL=ON -DGGML_METAL_EMBED_LIBRARY=ON -DGGML_NATIVE=ON \
	      -DGGML_BUILD_TESTS=OFF -DGGML_BUILD_EXAMPLES=OFF
	cmake --build $(GGML_BUILD) -j

build/obj/%.o: src/%.c src/qwen4.h | $(GGML_LIB)
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -c $< -o $@

$(CHAT_TEST): src/qwen4_chat.c src/qwen4.h | $(GGML_LIB)
	@mkdir -p $(dir $@)
	$(CC) $(CFLAGS) -DQ4_NO_MAIN -c $< -o $@

$(LN_OBJ): third_party/linenoise/linenoise.c third_party/linenoise/linenoise.h
	@mkdir -p $(dir $@)
	$(CC) -std=c11 -D_DEFAULT_SOURCE -D_DARWIN_C_SOURCE -O2 -w -c $< -o $@

$(STB_OBJ): third_party/stb/stb_image.c third_party/stb/stb_image.h
	@mkdir -p $(dir $@)
	$(CC) -std=c11 -O2 -w -c $< -o $@

build/q4: $(ENGINE_OBJ) $(CHAT_OBJ) $(LN_OBJ) $(STB_OBJ)
	$(CC) $(CFLAGS) $^ -o $@ $(LDFLAGS)

# ------------------------------------------------------------------ tests

TESTS := build/test_bits build/test_sampler build/test_ple_io build/test_vision build/test_attach build/test_agent build/test_copy

build/test_%: tests/test_%.c $(ENGINE_OBJ) $(CHAT_TEST) $(LN_OBJ) $(STB_OBJ)
	$(CC) $(CFLAGS) $^ -o $@ $(LDFLAGS)

test: $(TESTS)
	@for t in $(TESTS); do echo "== $$t"; ./$$t || exit 1; done

# ------------------------------------------------------------------ tools

TOOLS := build/compare_logits build/dispatch_bench build/weight_budget build/requant
tools: $(TOOLS)

build/compare_logits: tools/compare_logits.c
	@mkdir -p build
	$(CC) $(CFLAGS) $< -o $@ -lm

build/dispatch_bench build/weight_budget build/requant: build/%: tools/%.c | $(GGML_LIB)
	$(CC) $(CFLAGS) $< -o $@ $(LDFLAGS)

# ------------------------------------------------------------- Quaerens

# The agent's quaerens tool (docs/AGENT.md, section 2) runs Quaerens, the
# prover and solver of the parent project, from beside q4: mathresearcher,
# checker and the guide to its notation, built with the commands Quaerens
# documents (its INSTRUCTION.md, section 1). Not part of `all`, so that q4
# builds without the parent project; without them the tool is not offered.
QUAERENS ?= ..
QUAERENS_SRC := $(if $(wildcard $(QUAERENS)/quaerens/main.c),$(QUAERENS)/quaerens,$(QUAERENS))
quaerens: build/mathresearcher build/checker build/INSTRUCTION.md

build/mathresearcher: $(QUAERENS_SRC)/main.c $(QUAERENS_SRC)/checker.c $(wildcard $(QUAERENS_SRC)/*.h)
	@mkdir -p build
	$(CC) -std=c11 -O2 -o $@ $<

build/checker: $(QUAERENS_SRC)/checker.c
	@mkdir -p build
	$(CC) -std=c11 -O2 -o $@ $<

build/INSTRUCTION.md: $(QUAERENS)/INSTRUCTION.md
	@mkdir -p build
	cp $< $@

# ------------------------------------------------------- llama.cpp oracle

LLAMA_DIR := ref/llama.cpp
oracle: build/llama_logits build/llama_mtmd

build/llama_logits: tools/llama_logits.c
	@mkdir -p build
	$(CC) -std=c11 -O2 -Wall -I$(LLAMA_DIR)/include -I$(LLAMA_DIR)/ggml/include $< -o $@ \
	      -L$(LLAMA_DIR)/build/bin -Wl,-rpath,$(abspath $(LLAMA_DIR)/build/bin) -lllama -lggml -lggml-base -lm

build/llama_mtmd: tools/llama_mtmd.c
	@mkdir -p build
	$(CC) -std=c11 -O2 -Wall -I$(LLAMA_DIR)/include -I$(LLAMA_DIR)/ggml/include -I$(LLAMA_DIR)/tools/mtmd $< -o $@ \
	      -L$(LLAMA_DIR)/build/bin -Wl,-rpath,$(abspath $(LLAMA_DIR)/build/bin) -lmtmd -lllama -lggml -lggml-base -lm

clean:
	rm -rf build/obj build/q4 build/test_* build/llama_logits build/llama_mtmd $(TOOLS)

distclean:
	rm -rf build
