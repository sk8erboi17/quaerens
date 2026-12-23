# q4 - C11 inference engine for Qwen4 (GGML) and optional Mistral 5 (DS4).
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

# Il backend facoltativo si compila dai sorgenti locali, senza cambiare
# la copia di DS4. I kernel Metal sono risolti accanto all'eseguibile.
# Su un albero nuovo il backend richiede DS4_DIR esplicito. Le build
# successive mantengono la scelta locale finché non si passa DS4_DIR=.
DS4_DIR ?= $(shell if test -r build/model-config; then cat build/model-config; fi)
ifneq ($(strip $(DS4_DIR)),)
DS4_OBJ := $(addprefix build/ds4/,ds4.o ds4_image.o ds4_distributed.o ds4_tp.o ds4_ssd.o ds4_metal.o ds4_layer_pack.o ds4_engram.o)
DS4_KERNELS := $(patsubst $(DS4_DIR)/metal/%,build/metal/%,$(wildcard $(DS4_DIR)/metal/*.metal))
DS4_FLAGS := -O3 -mcpu=native -Wall -Wextra -MMD -MP
LDFLAGS += -framework Foundation -framework Metal
build/obj/qwen4.o: CFLAGS += -DQ4_MISTRAL5 -I$(DS4_DIR)
build/obj/qwen4.o: $(DS4_DIR)/ds4.h $(DS4_DIR)/ds4_image.h $(DS4_DIR)/third_party/iris/png.h
# Solo questo oggetto vede le funzioni private di verifica di Nano.
# La revisione locale di DS4 resta intatta e viene compilata una volta.
build/ds4/ds4.o: src/qwen4.c $(DS4_DIR)/ds4.c build/model-config Makefile
	@mkdir -p $(@D)
	$(CC) $(DS4_FLAGS) -std=c11 -ffast-math -DQ4_DS4_COPY_UNIT -I$(DS4_DIR) -c $< -o $@
build/ds4/%.o: $(DS4_DIR)/%.c build/model-config
	@mkdir -p $(@D)
	$(CC) $(DS4_FLAGS) -std=c11 $(if $(filter ds4_engram,$*),,-ffast-math) -c $< -o $@
build/ds4/ds4_metal.o: $(DS4_DIR)/ds4_metal.m build/model-config
	@mkdir -p $(@D)
	$(CC) $(DS4_FLAGS) -ffast-math -fobjc-arc -c $< -o $@
build/metal/%: $(DS4_DIR)/metal/% build/model-config
	@mkdir -p $(@D)
	@cp $< $@
-include $(DS4_OBJ:.o=.d)
endif

# Un cambio di backend deve invalidare anche una compilazione incrementale.
.PHONY: force-model-config
build/model-config: force-model-config
	@mkdir -p build
	@printf '%s\n' '$(DS4_DIR)' > $@.tmp
	@cmp -s $@.tmp $@ || mv $@.tmp $@
	@rm -f $@.tmp
build/obj/qwen4.o: build/model-config
ENGINE_OBJ += $(DS4_OBJ)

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

build/q4: $(ENGINE_OBJ) $(CHAT_OBJ) $(LN_OBJ) $(STB_OBJ) | $(DS4_KERNELS)
	$(CC) $(CFLAGS) $^ -o $@ $(LDFLAGS)

# ------------------------------------------------------------------ tests

TESTS := build/test_bits build/test_sampler build/test_ple_io build/test_vision build/test_attach build/test_agent build/test_copy

build/test_%: tests/test_%.c $(ENGINE_OBJ) $(CHAT_TEST) $(LN_OBJ) $(STB_OBJ) | $(DS4_KERNELS)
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

# Con i sorgenti del progetto padre si aggiornano anche il motore,
# il verificatore e la guida. Il solo runtime resta compilabile da solo.
QUAERENS ?= ..
QUAERENS_SRC := $(if $(wildcard $(QUAERENS)/quaerens/main.c),$(QUAERENS)/quaerens,$(QUAERENS))
ifneq ($(wildcard $(QUAERENS_SRC)/main.c),)
all: quaerens
endif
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
	rm -rf build/obj build/ds4 build/qwen4-routed build/metal build/model-config build/q4 build/test_* build/llama_logits build/llama_mtmd $(TOOLS)

distclean:
	rm -rf build

# Il profilo Q4_K con pesi densi BF16 usa una copia isolata della
# revisione locale. L'albero esterno non viene compilato né modificato.
M2_REV := dd23541a2df726dae82fbba1cbb4fb233a6e5f02
M2_PATCH := third_party/dwarfstar/0001-qwen4-m2.patch third_party/dwarfstar/0003-q4-comparison.patch
M2_DIR := build/qwen4-routed
.PHONY: routed routed-test

$(M2_DIR)/.prepared: $(M2_PATCH) Makefile
	@test -n "$(DS4_DIR)" || { echo "Set DS4_DIR to a local checkout containing $(M2_REV)"; exit 1; }
	@mkdir -p build
	@set -e; temp=$$(mktemp -d "$(CURDIR)/build/routed.XXXXXXXX"); \
	  trap 'rm -rf "$$temp"' EXIT; \
	  git -C "$(DS4_DIR)" archive $(M2_REV) -- .gitignore LICENSE Makefile '*.c' '*.h' '*.inc' ds4_metal.m metal third_party docs/QWEN4_35B.md > "$$temp/source.tar"; \
	  tar -xf "$$temp/source.tar" -C "$$temp"; rm "$$temp/source.tar"; \
	  (cd "$$temp" && GIT_CEILING_DIRECTORIES="$(CURDIR)/build" git apply --whitespace=nowarn $(foreach patch,$(M2_PATCH),"$(abspath $(patch))")); \
	  test -s "$$temp/ds4_agent_team.inc"; touch "$$temp/.prepared"; \
	  rm -rf "$(M2_DIR)"; mv "$$temp" "$(M2_DIR)"

routed: $(M2_DIR)/.prepared
	$(MAKE) -C $(M2_DIR) ds4 ds4-agent speed-bench/qwen4_m2_bench speed-bench/qwen4_m2_compare

routed-test: routed
	$(MAKE) -C $(M2_DIR) ds4_agent_test tests/test_qwen4_ngrams tests/test_qwen4_kernels tests/test_qwen4_moe_mm_specialize
	cd $(M2_DIR) && ./ds4_agent_test && ./tests/test_qwen4_ngrams && DS4_TEST_QWEN4_M2=1 ./tests/test_qwen4_kernels && ./tests/test_qwen4_moe_mm_specialize
