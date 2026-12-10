#include "ggml-metal-fusion.h"

#include "ggml-metal-common.h"
#include "ggml-metal-device.h"
#include "ggml-metal-impl.h"
#include "ggml-metal-ops.h"

#include "ggml-backend-impl.h"
#include "ggml-impl.h"

#include <algorithm>
#include <cstddef>
#include <cstring>
#include <set>
#include <string>
#include <vector>

// derive the non-empty op sequence from the raw `ops_all` sequence
static std::vector<ggml_op> ggml_metal_fusion_filter_ops(const std::vector<ggml_op> & ops_all) {
    std::vector<ggml_op> ops;

    for (ggml_op op : ops_all) {
        if (!ggml_op_is_empty(op)) {
            ops.push_back(op);
        }
    }

    return ops;
}

struct ggml_metal_fusion {
    ggml_metal_fusion_id id;

    std::vector<ggml_op> ops;     // non-empty op sequence, derived from ops_all
    std::vector<ggml_op> ops_all; // full raw op sequence (may include empty RESHAPE/VIEW nodes)
    std::vector<int>     outs;    // additional fused output nodes, relative to ops

    // if unsafe: the generic chain/shape + ggml_can_fuse_subgraph checks are skipped and the
    // check callback below is the sole validator (used for patterns that are not elision chains,
    // e.g. the gdn + cache-cpy write-through fusion)
    bool unsafe;

    // extra backend constraints on top of ggml_can_fuse_subgraph
    // nodes[j] is the j-th node of the pattern; node_idxs[idx + j] is its raw graph index
    bool (*check)(const struct ggml_metal_fusion   * fusion,
                  const struct ggml_tensor * const * nodes,
                  const struct ggml_cgraph         * gf,
                  const int                        * node_idxs,
                        int                          idx,
                        ggml_metal_fusion_mode       mode);

    ggml_metal_fusion(
            ggml_metal_fusion_id id,
            const std::vector<ggml_op> & ops_all,
            const std::vector<int> & outs,
            bool unsafe,
            bool (*check)(const struct ggml_metal_fusion   * fusion,
                          const struct ggml_tensor * const * nodes,
                          const struct ggml_cgraph         * gf,
                          const int                        * node_idxs,
                                int                          idx,
                                ggml_metal_fusion_mode       mode))
        : id(id),
          ops(ggml_metal_fusion_filter_ops(ops_all)),
          ops_all(ops_all),
          outs(outs),
          unsafe(unsafe),
          check(check) {
    }
};

ggml_metal_fusion_id ggml_metal_fusion_get_id(const ggml_metal_fusion * fusion) {
    return fusion->id;
}

// ---- helpers -------------------------------------------------------------

// true if two tensors live in the same Metal buffer (in STRUCTURAL mode, only checks the backend buffer)
static bool ggml_metal_fusion_same_buffer(const ggml_tensor * a, const ggml_tensor * b, ggml_metal_fusion_mode mode) {
    if (!a || !b) {
        return false;
    }

    ggml_backend_buffer_t ba = a->view_src ? a->view_src->buffer : a->buffer;
    ggml_backend_buffer_t bb = b->view_src ? b->view_src->buffer : b->buffer;

    if (ba != bb) {
        return false;
    }

    if (mode == GGML_METAL_FUSION_STRUCTURAL) {
        return true;
    }

    ggml_metal_buffer_t ca = (ggml_metal_buffer_t) ba->context;
    ggml_metal_buffer_t cb = (ggml_metal_buffer_t) bb->context;

    return ggml_metal_buffer_get_id(ca, a).metal == ggml_metal_buffer_get_id(cb, b).metal;
}

// true if the memory of two tensors overlaps in the same Metal buffer
static bool ggml_metal_fusion_overlap(const ggml_tensor * a, const ggml_tensor * b) {
    ggml_backend_buffer_t ba = a->view_src ? a->view_src->buffer : a->buffer;
    ggml_backend_buffer_t bb = b->view_src ? b->view_src->buffer : b->buffer;

    const ggml_metal_buffer_id bid_a = ggml_metal_buffer_get_id((ggml_metal_buffer_t) ba->context, a);
    const ggml_metal_buffer_id bid_b = ggml_metal_buffer_get_id((ggml_metal_buffer_t) bb->context, b);

    if (bid_a.metal == nullptr || bid_a.metal != bid_b.metal) {
        return false;
    }

    return bid_a.offs <= bid_b.offs
        ? bid_b.offs - bid_a.offs < ggml_nbytes(a)
        : bid_a.offs - bid_b.offs < ggml_nbytes(b);
}

// ---- pattern checks ------------------------------------------------------

// NORM/RMS_NORM + MUL + ADD: the weight/bias of each fused step must match the norm input
// width, be contiguous rows, and the fused outputs must stay F32
static bool ggml_metal_fusion_check_norm(
        const ggml_metal_fusion       * fusion,
        const ggml_tensor * const     * nodes,
        const ggml_cgraph             * gf,
        const int                     * node_idxs,
              int                       idx,
              ggml_metal_fusion_mode    mode) {
    GGML_UNUSED(mode);
    GGML_UNUSED(gf);
    GGML_UNUSED(node_idxs);
    GGML_UNUSED(idx);

    GGML_ASSERT(fusion->ops.size() >= 2);

    if (fusion->id == GGML_METAL_FUSION_NORM_SCALE) {
        GGML_ASSERT(fusion->ops.size() == 2);

        const ggml_tensor * scale = nodes[1];
        if (scale->op != GGML_OP_SCALE || scale->src[0] != nodes[0] || scale->src[1] ||
            scale->type != GGML_TYPE_F32) {
            return false;
        }

        return true;
    }

    for (int j = 1; j < (int) fusion->ops.size(); j++) {
        // MUL/ADD are commutative, the previous node can be either operand
        const ggml_tensor * src = nodes[j]->src[0] == nodes[j - 1] ? nodes[j]->src[1] : nodes[j]->src[0];

        // the weight/bias must have the same row width as the norm input
        if (src->ne[0] != nodes[0]->ne[0]) {
            return false;
        }

        if (!ggml_is_contiguous_rows(src)) {
            return false;
        }

        if (nodes[j]->type != GGML_TYPE_F32) {
            return false;
        }
    }

    return true;
}

// SSM_CONV + UNARY (silu)
static bool ggml_metal_fusion_check_ssm_conv_silu(
        const ggml_metal_fusion       * fusion,
        const ggml_tensor * const     * nodes,
        const ggml_cgraph             * gf,
        const int                     * node_idxs,
              int                       idx,
              ggml_metal_fusion_mode    mode) {
    GGML_UNUSED(fusion);
    GGML_UNUSED(gf);
    GGML_UNUSED(node_idxs);
    GGML_UNUSED(idx);
    GGML_UNUSED(mode);

    const ggml_tensor * conv = nodes[0];
    const ggml_tensor * un   = nodes[1];

    if (conv->op != GGML_OP_SSM_CONV || un->op != GGML_OP_UNARY || un->src[0] != conv || un->src[1]) {
        return false;
    }

    if (ggml_get_unary_op(un) != GGML_UNARY_OP_SILU) {
        return false;
    }

    if (conv->type != GGML_TYPE_F32 || un->type != GGML_TYPE_F32 || !ggml_is_contiguous_rows(un)) {
        return false;
    }

    return true;
}

// q4 local addition 0007: the causal convolution of one token, as q4 builds it (src/graph.c:
// build_deltanet, 4 taps; the dilated one of the n-gram embedding, 10 taps), in one kernel
// (kernel_ssm_conv_step_f32_4 for 4 taps, kernel_ssm_conv_step_f32 for a number of taps
// that the stock scalar kernel serves):
//    0 CONCAT(cache [nc - 1, n_ch], new column [1, n_ch]; dim 0)  [VIEW: its columns 1..nc - 1]
//    1 CPY(that view -> cache)  2 SSM_CONV(., weights [nc, n_ch])  3 UNARY silu
// Outputs: the convolution (3) and the cache (1). The CONCAT output is not written.
static bool ggml_metal_fusion_check_ssm_conv_step(
        const ggml_metal_fusion       * fusion,
        const ggml_tensor * const     * nodes,
        const ggml_cgraph             * gf,
        const int                     * node_idxs,
              int                       idx,
              ggml_metal_fusion_mode    mode) {
    if (!ggml_metal_conv_step_enabled()) {
        return false;
    }

    const ggml_tensor * cat  = nodes[0];
    const ggml_tensor * cpy  = nodes[1];
    const ggml_tensor * conv = nodes[2];
    const ggml_tensor * un   = nodes[3];

    if (cat->op != GGML_OP_CONCAT || cpy->op != GGML_OP_CPY || conv->op != GGML_OP_SSM_CONV || un->op != GGML_OP_UNARY) {
        return false;
    }

    if (ggml_get_op_params_i32(cat, 0) != 0 || ggml_get_unary_op(un) != GGML_UNARY_OP_SILU) {
        return false;
    }

    const ggml_tensor * cache = cat->src[0];  // the last nc - 1 columns
    const ggml_tensor * x     = cat->src[1];  // the new column
    const ggml_tensor * view  = cpy->src[0];  // columns 1..nc - 1 of the CONCAT output
    const ggml_tensor * c     = conv->src[1]; // the weights

    // the dataflow
    if (cache == nullptr || x == nullptr || view == nullptr || c == nullptr ||
        view->op != GGML_OP_VIEW || view->view_src != cat || view->view_offs != sizeof(float) ||
        cpy->src[1] != cache || conv->src[0] != cat || un->src[0] != conv || un->src[1] != nullptr) {
        return false;
    }

    const ggml_tensor * f32s[] = { cache, x, c, cat, view, cpy, conv, un };
    for (const ggml_tensor * t : f32s) {
        if (t->type != GGML_TYPE_F32) {
            return false;
        }
    }

    // one token of one sequence; 4 taps (the float4 kernel) or a number of taps that the
    // stock SSM_CONV gives to its scalar kernel
    const int64_t nc   = c->ne[0];
    const int64_t n_ch = cat->ne[1];
    if (nc < 2 || nc > 32 || (nc != 4 && nc % 4 == 0)) {
        return false;
    }
    const int64_t sh_s[4] = { nc - 1, n_ch, 1, 1 };
    const int64_t sh_x[4] = { 1, n_ch, 1, 1 };
    const int64_t sh_c[4] = { nc, n_ch, 1, 1 };
    const int64_t sh_y[4] = { n_ch, 1, 1, 1 };
    auto shape = [](const ggml_tensor * t, const int64_t * ne) {
        return t->ne[0] == ne[0] && t->ne[1] == ne[1] && t->ne[2] == ne[2] && t->ne[3] == ne[3];
    };
    if (n_ch <= 0 || n_ch > (1 << 30) ||
        !shape(cache, sh_s) || !shape(x, sh_x) || !shape(cat, sh_c) || !shape(view, sh_s) ||
        !shape(c, sh_c) || !shape(conv, sh_y) || !shape(un, sh_y)) {
        return false;
    }

    // layouts the kernel reads with: one channel per row
    if (cache->nb[0] != sizeof(float) || cache->nb[1] != (size_t) (nc - 1)*sizeof(float) ||
        view->nb[0] != sizeof(float) || view->nb[1] != cat->nb[1] ||
        c->nb[0] != sizeof(float) || c->nb[1] != (size_t) nc*sizeof(float) ||
        un->nb[0] != sizeof(float)) {
        return false;
    }

    // the view between the nodes is the one listed in the pattern, and the CONCAT and
    // SSM_CONV outputs are read only inside it
    const int raw_start = node_idxs[idx];
    const int raw_count = node_idxs[idx + 3] - raw_start + 1;
    if (raw_count != (int) fusion->ops_all.size() || gf->nodes[raw_start + 1] != view) {
        return false;
    }
    int raw_idxs[GGML_METAL_FUSION_MAX];
    for (int i = 0; i < raw_count; i++) {
        raw_idxs[i] = raw_start + i;
    }
    const int outputs[2] = { node_idxs[idx + 3], node_idxs[idx + 1] };
    if (!ggml_can_fuse_subgraph_ext(gf, raw_idxs, raw_count, fusion->ops_all.data(), outputs, 2)) {
        return false;
    }

    if (mode == GGML_METAL_FUSION_FULL) {
        const ggml_tensor * mem[] = { cache, x, c, un };
        for (const ggml_tensor * t : mem) {
            if (t->data == nullptr) {
                return false;
            }
        }

        // float4 loads need a 16-byte aligned base
        if (nc == 4 && ((uintptr_t) c->data) % 16 != 0) {
            return false;
        }

        // every thread reads its channel before it writes it, so the cache may be the
        // only memory read and written; the output must not touch what other threads read
        if (ggml_metal_fusion_overlap(un, cache) || ggml_metal_fusion_overlap(un, x) || ggml_metal_fusion_overlap(un, c) ||
            ggml_metal_fusion_overlap(cache, x) || ggml_metal_fusion_overlap(cache, c)) {
            return false;
        }
    }

    return true;
}

// UNARY (silu) + MUL_MAT whose src1 is the silu output (q4 local addition 0002, VENDORED.txt):
// the Q8_0 _r4 mat-vec of one token applies silu to src1 as it loads it. The shapes differ, so the
// pattern is unsafe and the subgraph check (the silu output has no other use) is done here.
static bool ggml_metal_fusion_check_silu_mul_mv(
        const ggml_metal_fusion       * fusion,
        const ggml_tensor * const     * nodes,
        const ggml_cgraph             * gf,
        const int                     * node_idxs,
              int                       idx,
              ggml_metal_fusion_mode    mode) {
    const ggml_tensor * un = nodes[0];
    const ggml_tensor * mm = nodes[1];

    if (un->op != GGML_OP_UNARY || ggml_get_unary_op(un) != GGML_UNARY_OP_SILU || mm->op != GGML_OP_MUL_MAT) {
        return false;
    }
    if (mm->src[1] != un || mm->src[0] == un || ggml_get_src_scale(mm, 0) != nullptr) {
        return false;
    }
    if (un->type != GGML_TYPE_F32 || un->src[0] == nullptr || un->src[0]->type != GGML_TYPE_F32 ||
        !ggml_is_contiguous(un) || !ggml_is_contiguous(un->src[0]) || !ggml_are_same_shape(un, un->src[0])) {
        return false;
    }

    const int outputs[1] = { node_idxs[idx + 1] };
    if (!ggml_can_fuse_subgraph_ext(gf, node_idxs + idx, 2, fusion->ops.data(), outputs, 1)) {
        return false;
    }

    // the token count and the mat-vec shape are batch dependent: the full check settles them
    if (mode == GGML_METAL_FUSION_STRUCTURAL) {
        return mm->src[0]->type == GGML_TYPE_Q8_0;
    }

    // the encoder's choice for this node must be the plain mat-vec (no FWHT, no MMA)
    return ggml_metal_mv_silu_supported(mm) &&
           ggml_get_op_params_i32(mm, 1) != GGML_HINT_SRC0_IS_HADAMARD &&
           !ggml_metal_op_mul_mat_use_mma(mm);
}

// ADD x N: each ADD reads the previous ADD as src0, and all addends must share layout and buffer
static bool ggml_metal_fusion_check_add_chain(
        const ggml_metal_fusion       * fusion,
        const ggml_tensor * const     * nodes,
        const ggml_cgraph             * gf,
        const int                     * node_idxs,
              int                       idx,
              ggml_metal_fusion_mode    mode) {
    GGML_UNUSED(gf);
    GGML_UNUSED(node_idxs);
    GGML_UNUSED(idx);
    GGML_ASSERT(fusion->ops.size() >= 2);

    for (int j = 1; j < (int) fusion->ops.size(); j++) {
        if (nodes[j]->src[0] != nodes[j - 1]) {
            return false;
        }

        if (!ggml_are_same_layout(nodes[j]->src[1], nodes[j - 1]->src[1])) {
            return false;
        }

        if (!ggml_metal_fusion_same_buffer(nodes[j]->src[1], nodes[0]->src[1], mode)) {
            return false;
        }
    }

    return true;
}

// GATED_DELTA_NET + CPY: the trailing cpy scatters the gdn state snapshots into the recurrent
// cache, so the gdn kernel writes them straight to the cache and the cpy is elided.
// mirrors ggml_metal_op_can_fuse_gdn_cache (PR #25788). the gdn output has other consumers (the
// attn scores view), so unlike the other patterns this is not an elision chain: the structural
// checks live entirely in this callback (unsafe = true).
static bool ggml_metal_fusion_check_gdn_cache(
        const ggml_metal_fusion       * fusion,
        const ggml_tensor * const     * nodes,
        const ggml_cgraph             * gf,
        const int                     * node_idxs,
              int                       idx,
              ggml_metal_fusion_mode    mode) {
    GGML_UNUSED(fusion);
    GGML_UNUSED(gf);
    GGML_UNUSED(node_idxs);
    GGML_UNUSED(idx);

    const ggml_tensor * gdn = nodes[0];
    const ggml_tensor * cpy = nodes[1];

    // the kernel skips the snapshot tail, so the gdn output must not be a graph output
    if (gdn->type != GGML_TYPE_F32 || (gdn->flags & GGML_TENSOR_FLAG_OUTPUT)) {
        return false;
    }

    if (cpy->op != GGML_OP_CPY || (cpy->flags & GGML_TENSOR_FLAG_OUTPUT)) {
        return false;
    }

    const int64_t S_v      = gdn->src[2]->ne[0];
    const int64_t H        = gdn->src[2]->ne[1];
    const int64_t n_tokens = gdn->src[2]->ne[2];
    const int64_t n_seqs   = gdn->src[2]->ne[3];
    const int64_t K        = ggml_get_op_params_i32(gdn, 0);
    const size_t  tail_off = ggml_row_size(GGML_TYPE_F32, S_v * H * n_tokens * n_seqs);

    const int64_t D         = S_v * S_v * H;
    const int64_t n_written = std::min<int64_t>(n_tokens, K);

    const ggml_tensor * src = cpy->src[0]; // gdn snapshot tail view
    const ggml_tensor * dst = cpy->src[1]; // cache view

    // src must be this gdn's snapshot tail (contiguous, at the tail offset)
    if (src->op != GGML_OP_VIEW || src->view_src != gdn ||
        src->view_offs != tail_off || !ggml_is_contiguous(src)) {
        return false;
    }

    const int64_t expected_ne[GGML_MAX_DIMS] = { D, n_seqs, n_written, 1 };
    if (dst->type != GGML_TYPE_F32 ||
        !std::equal(expected_ne, expected_ne + GGML_MAX_DIMS, dst->ne) ||
        dst->nb[0] != ggml_type_size(GGML_TYPE_F32) ||
        dst->nb[1] != ggml_row_size(GGML_TYPE_F32, D)) {
        return false;
    }

    if (mode == GGML_METAL_FUSION_FULL) {
        // the cache must be allocated so the kernel can write straight to its buffer
        if (dst->data == nullptr) {
            return false;
        }
    }

    return true;
}

// q4 local addition 0003: the gated delta-net step of one token, as q4 builds it
// (src/graph.c, build_deltanet), in one kernel (kernel_gdn_step_f32_4):
//    0 RMS_NORM(q)  1 SCALE  2 RMS_NORM(k)  3 SCALE  4 ADD(alpha, dt)  5 UNARY softplus
//    6 MUL(., a)  [RESHAPE: the gate]  7 UNARY sigmoid(beta)  8 GATED_DELTA_NET
//    [VIEW: the state]  9 CPY(state -> cache)  [VIEW: the attention output]
//   10 RMS_NORM  11 MUL(., w)  12 UNARY sigmoid(z)  13 MUL
// Outputs: the gated output (13) and the cache (9, written through as in GDN_CACHE).
static bool ggml_metal_fusion_check_gdn_step(
        const ggml_metal_fusion       * fusion,
        const ggml_tensor * const     * nodes,
        const ggml_cgraph             * gf,
        const int                     * node_idxs,
              int                       idx,
              ggml_metal_fusion_mode    mode) {
    if (!ggml_metal_gdn_step_enabled()) {
        return false;
    }

    const ggml_tensor * nq  = nodes[0];
    const ggml_tensor * sq  = nodes[1];
    const ggml_tensor * nk  = nodes[2];
    const ggml_tensor * sk  = nodes[3];
    const ggml_tensor * add = nodes[4];
    const ggml_tensor * sp  = nodes[5];
    const ggml_tensor * gm  = nodes[6];
    const ggml_tensor * sb  = nodes[7];
    const ggml_tensor * gdn = nodes[8];
    const ggml_tensor * no  = nodes[10];
    const ggml_tensor * mw  = nodes[11];
    const ggml_tensor * sz  = nodes[12];
    const ggml_tensor * out = nodes[13];

    if (ggml_get_unary_op(sp) != GGML_UNARY_OP_SOFTPLUS ||
        ggml_get_unary_op(sb) != GGML_UNARY_OP_SIGMOID ||
        ggml_get_unary_op(sz) != GGML_UNARY_OP_SIGMOID) {
        return false;
    }

    // the dataflow
    const ggml_tensor * gr = gdn->src[3]; // the gate, reshaped
    const ggml_tensor * ov = no->src[0];  // the attention output
    if (sq->src[0] != nq || sk->src[0] != nk || sp->src[0] != add || gm->src[0] != sp ||
        gdn->src[0] != sq || gdn->src[1] != sk || gdn->src[4] != sb ||
        gr == nullptr || gr->op != GGML_OP_RESHAPE || gr->src[0] != gm ||
        ov->op != GGML_OP_VIEW || ov->view_src != gdn || ov->view_offs != 0 ||
        mw->src[0] != no || out->src[0] != mw || out->src[1] != sz) {
        return false;
    }

    // no replay, one state snapshot; the scales without a bias (the norm kernel applies the scale only)
    if (gdn->src[6] != nullptr || ggml_get_op_params_i32(gdn, 0) != 1 ||
        ggml_get_op_params_f32(sq, 1) != 0.0f || ggml_get_op_params_f32(sk, 1) != 0.0f) {
        return false;
    }

    const ggml_tensor * q     = nq->src[0];
    const ggml_tensor * k     = nk->src[0];
    const ggml_tensor * v     = gdn->src[2];
    const ggml_tensor * s0    = gdn->src[5];
    const ggml_tensor * alpha = add->src[0];
    const ggml_tensor * dt    = add->src[1];
    const ggml_tensor * a     = gm->src[1];
    const ggml_tensor * beta  = sb->src[0];
    const ggml_tensor * w     = mw->src[1];
    const ggml_tensor * z     = sz->src[0];

    const ggml_tensor * f32s[] = { q, k, v, s0, alpha, dt, a, beta, w, z, nq, sq, nk, sk, add, sp, gm, sb, gdn, no, mw, sz, out };
    for (const ggml_tensor * t : f32s) {
        if (t->type != GGML_TYPE_F32) {
            return false;
        }
    }

    // one token of one sequence, rows of 128, a scalar gate
    const int64_t S  = v->ne[0];
    const int64_t Hv = v->ne[1];
    const int64_t Hk = q->ne[1];
    const int64_t sh_s  [4] = { S, Hv, 1, 1 };
    const int64_t sh_k  [4] = { S, Hk, 1, 1 };
    const int64_t sh_g  [4] = { 1, Hv, 1, 1 };
    const int64_t sh_h  [4] = { Hv, 1, 1, 1 };
    const int64_t sh_w  [4] = { S, 1, 1, 1 };
    auto shape = [](const ggml_tensor * t, const int64_t * ne) {
        return t->ne[0] == ne[0] && t->ne[1] == ne[1] && t->ne[2] == ne[2] && t->ne[3] == ne[3];
    };
    if (S != 128 || Hk <= 0 || Hv % Hk != 0 || Hv % 4 != 0 ||
        !shape(v, sh_s) || !shape(q, sh_k) || !shape(k, sh_k) || !shape(nq, sh_k) || !shape(nk, sh_k) ||
        !shape(gr, sh_g) || !shape(beta, sh_g) ||
        !shape(alpha, sh_h) || !shape(dt, sh_h) || !shape(a, sh_h) || !shape(add, sh_h) ||
        !shape(ov, sh_s) || !shape(no, sh_s) || !shape(w, sh_w) || !shape(z, sh_s) || !shape(out, sh_s)) {
        return false;
    }

    // layouts the kernel reads with: rows contiguous, float4 rows at 16-byte strides
    const ggml_tensor * rows4[] = { q, k, z };
    for (const ggml_tensor * t : rows4) {
        if (t->nb[0] != sizeof(float) || t->nb[1] % 16 != 0) {
            return false;
        }
    }
    if (v->nb[0] != sizeof(float) || beta->nb[1] != sizeof(float) ||
        !ggml_is_contiguous(alpha) || !ggml_is_contiguous(dt) || !ggml_is_contiguous(a) ||
        !ggml_is_contiguous(w) || !ggml_is_contiguous(ov) || !ggml_is_contiguous(out) ||
        !ggml_is_contiguous(s0) || s0->ne[0] != S || s0->ne[1] != S || s0->ne[2] != Hv) {
        return false;
    }

    // the state write-through: the conditions of GDN_CACHE
    if (!ggml_metal_fusion_check_gdn_cache(fusion, nodes + 8, gf, node_idxs, idx + 8, mode)) {
        return false;
    }

    // the views between the nodes are the ones listed in the pattern, and every
    // intermediate is read only inside it
    const int raw_start = node_idxs[idx];
    const int raw_count = node_idxs[idx + 13] - raw_start + 1;
    if (raw_count != (int) fusion->ops_all.size()) {
        return false;
    }
    int raw_idxs[GGML_METAL_FUSION_MAX];
    for (int i = 0; i < raw_count; i++) {
        raw_idxs[i] = raw_start + i;
    }
    const int outputs[2] = { node_idxs[idx + 13], node_idxs[idx + 9] };
    if (!ggml_can_fuse_subgraph_ext(gf, raw_idxs, raw_count, fusion->ops_all.data(), outputs, 2)) {
        return false;
    }

    if (mode == GGML_METAL_FUSION_FULL) {
        // float4 loads and stores need 16-byte aligned bases
        const ggml_tensor * al[] = { q, k, z, alpha, dt, a, w, out };
        for (const ggml_tensor * t : al) {
            if (t->data == nullptr || ((uintptr_t) t->data) % 16 != 0) {
                return false;
            }
        }
    }

    return true;
}

// q4 local addition 0004 (a function of its own since 0006, which has the same nodes at
// its end): the five nodes of the hyper-connection combine with the next norm, their
// dataflow, types, shapes and layouts
static bool ggml_metal_fusion_hc_post_norm_nodes(
        const ggml_tensor * sg,
        const ggml_tensor * sc,
        const ggml_tensor * post,
        const ggml_tensor * nm,
        const ggml_tensor * mul) {
    if (ggml_get_unary_op(sg) != GGML_UNARY_OP_SIGMOID) {
        return false;
    }

    // the dataflow; the scale without a bias
    if (sc->src[0] != sg || post->src[2] != sc || post->src[3] != nullptr ||
        nm->src[0] != post || mul->src[0] != nm || ggml_get_op_params_f32(sc, 1) != 0.0f) {
        return false;
    }

    const ggml_tensor * inj = sg->src[0];
    const ggml_tensor * x   = post->src[0];
    const ggml_tensor * res = post->src[1];
    const ggml_tensor * w   = mul->src[1];

    const ggml_tensor * f32s[] = { inj, x, res, w, sg, sc, post, nm, mul };
    for (const ggml_tensor * t : f32s) {
        if (t->type != GGML_TYPE_F32) {
            return false;
        }
    }

    // one token, four streams of n_embd values: n_embd/4 threads, one per float4, as the
    // unfused norm runs them (a power of two from 32 to 1024)
    const int64_t n_embd = x->ne[0];
    const int64_t n4     = n_embd/4;
    const int64_t sh_x[4] = { n_embd, 1, 1, 1 };
    const int64_t sh_r[4] = { n_embd, 4, 1, 1 };
    const int64_t sh_i[4] = { 4, 1, 1, 1 };
    auto shape = [](const ggml_tensor * t, const int64_t * ne) {
        return t->ne[0] == ne[0] && t->ne[1] == ne[1] && t->ne[2] == ne[2] && t->ne[3] == ne[3];
    };
    if (n_embd % 4 != 0 || n4 < 32 || n4 > 1024 || (n4 & (n4 - 1)) != 0 ||
        !shape(x, sh_x) || !shape(res, sh_r) || !shape(post, sh_r) || !shape(nm, sh_r) || !shape(mul, sh_r) ||
        !shape(w, sh_r) || !shape(inj, sh_i) || !shape(sg, sh_i) || !shape(sc, sh_i)) {
        return false;
    }

    // layouts the kernel reads with: contiguous rows at 16-byte strides
    const ggml_tensor * rows[] = { res, post, w, mul };
    for (const ggml_tensor * t : rows) {
        if (t->nb[0] != sizeof(float) || t->nb[1] % 16 != 0) {
            return false;
        }
    }
    if (!ggml_is_contiguous(x) || !ggml_is_contiguous(inj)) {
        return false;
    }

    return true;
}

// q4 local addition 0004: one token of q4's hyper-connection combine with the norm of the
// next mixer (src/graph.c: build_hc_combine, then build_hc_mix), in one kernel
// (kernel_dsv4_hc_post_norm_f32_4):
//    0 UNARY sigmoid(inject)  1 SCALE  2 DSV4_HC_POST (no comb)  3 RMS_NORM
//    [RESHAPE: the norm weights as streams]  4 MUL
// Outputs: the residual (2) and the normed residual (4).
static bool ggml_metal_fusion_check_hc_post_norm(
        const ggml_metal_fusion       * fusion,
        const ggml_tensor * const     * nodes,
        const ggml_cgraph             * gf,
        const int                     * node_idxs,
              int                       idx,
              ggml_metal_fusion_mode    mode) {
    if ((ggml_metal_hc_step_mask() & 1) == 0) {
        return false;
    }

    const ggml_tensor * sg   = nodes[0];
    const ggml_tensor * sc   = nodes[1];
    const ggml_tensor * post = nodes[2];
    const ggml_tensor * nm   = nodes[3];
    const ggml_tensor * mul  = nodes[4];

    if (!ggml_metal_fusion_hc_post_norm_nodes(sg, sc, post, nm, mul)) {
        return false;
    }

    const ggml_tensor * inj = sg->src[0];
    const ggml_tensor * x   = post->src[0];
    const ggml_tensor * res = post->src[1];
    const ggml_tensor * w   = mul->src[1];

    // the only view between the nodes is the reshape of the norm weights (a view of a
    // tensor outside the pattern, so it stays out of the subgraph check), and every
    // intermediate is read only inside the pattern
    if (node_idxs[idx + 4] - node_idxs[idx] + 1 != (int) fusion->ops_all.size() ||
        gf->nodes[node_idxs[idx + 3] + 1] != w || w->op != GGML_OP_RESHAPE) {
        return false;
    }
    const int outputs[2] = { node_idxs[idx + 4], node_idxs[idx + 2] };
    if (!ggml_can_fuse_subgraph_ext(gf, node_idxs + idx, 5, fusion->ops.data(), outputs, 2)) {
        return false;
    }

    if (mode == GGML_METAL_FUSION_FULL) {
        // float4 loads and stores need 16-byte aligned bases
        const ggml_tensor * al[] = { inj, x, res, w, post, mul };
        for (const ggml_tensor * t : al) {
            if (t->data == nullptr || ((uintptr_t) t->data) % 16 != 0) {
                return false;
            }
        }

        // the two outputs are written while the inputs are read
        const ggml_tensor * ins[] = { inj, x, res, w };
        for (const ggml_tensor * t : ins) {
            if (ggml_metal_fusion_overlap(post, t) || ggml_metal_fusion_overlap(mul, t)) {
                return false;
            }
        }
        if (ggml_metal_fusion_overlap(post, mul)) {
            return false;
        }
    }

    return true;
}

// q4 local addition 0004: the up projection of a hyper-connection mixer with its gated pre,
// one token (src/graph.c, build_hc_mix), in one kernel (kernel_mul_mv_q8_0_f32_silu_hc_pre):
//    0 UNARY silu  1 MUL_MAT  [RESHAPE: the gates as streams]  2 DSV4_HC_PRE (gated)
static bool ggml_metal_fusion_check_silu_mv_hc_pre(
        const ggml_metal_fusion       * fusion,
        const ggml_tensor * const     * nodes,
        const ggml_cgraph             * gf,
        const int                     * node_idxs,
              int                       idx,
              ggml_metal_fusion_mode    mode) {
    if ((ggml_metal_hc_step_mask() & 2) == 0) {
        return false;
    }

    const ggml_tensor * un  = nodes[0];
    const ggml_tensor * mm  = nodes[1];
    const ggml_tensor * pre = nodes[2];

    if (ggml_get_unary_op(un) != GGML_UNARY_OP_SILU) {
        return false;
    }
    if (mm->src[1] != un || mm->src[0] == un || ggml_get_src_scale(mm, 0) != nullptr) {
        return false;
    }
    if (un->type != GGML_TYPE_F32 || un->src[0] == nullptr || un->src[0]->type != GGML_TYPE_F32 ||
        !ggml_is_contiguous(un) || !ggml_is_contiguous(un->src[0]) || !ggml_are_same_shape(un, un->src[0])) {
        return false;
    }

    // the gated pre of 4 streams, its scale 1 (what a decode step uses)
    const ggml_tensor * xn = pre->src[0];
    const ggml_tensor * gr = pre->src[1];
    if (ggml_get_op_params_i32(pre, 1) == 0 || ggml_get_op_params_f32(pre, 0) != 1.0f ||
        gr == nullptr || gr->op != GGML_OP_RESHAPE || gr->src[0] != mm) {
        return false;
    }
    if (mm->src[0]->type != GGML_TYPE_Q8_0 || mm->type != GGML_TYPE_F32 || xn->type != GGML_TYPE_F32 ||
        gr->type != GGML_TYPE_F32 || pre->type != GGML_TYPE_F32) {
        return false;
    }

    // one token: gates [n_embd, 4] over rows i0 + h*n_embd of the mat-vec
    const int64_t n_embd = pre->ne[0];
    if (n_embd <= 0 || n_embd > INT32_MAX/4 || pre->ne[1] != 1 || pre->ne[2] != 1 || pre->ne[3] != 1 ||
        mm->ne[0] != 4*n_embd || mm->ne[1] != 1 || mm->ne[2] != 1 || mm->ne[3] != 1 ||
        gr->ne[0] != n_embd || gr->ne[1] != 4 || gr->ne[2] != 1 || gr->ne[3] != 1 ||
        xn->ne[0] != n_embd || xn->ne[1] != 4 || xn->ne[2] != 1 || xn->ne[3] != 1 ||
        xn->nb[0] != sizeof(float) || !ggml_is_contiguous(pre) || !ggml_is_contiguous(mm)) {
        return false;
    }

    // the reshape between the nodes is the one listed in the pattern; the silu output and
    // the gates are read only inside it
    const int raw_start = node_idxs[idx];
    const int raw_count = node_idxs[idx + 2] - raw_start + 1;
    if (raw_count != (int) fusion->ops_all.size()) {
        return false;
    }
    int raw_idxs[GGML_METAL_FUSION_MAX];
    for (int i = 0; i < raw_count; i++) {
        raw_idxs[i] = raw_start + i;
    }
    const int outputs[1] = { node_idxs[idx + 2] };
    if (!ggml_can_fuse_subgraph_ext(gf, raw_idxs, raw_count, fusion->ops_all.data(), outputs, 1)) {
        return false;
    }

    // the token count and the mat-vec shape are batch dependent: the full check settles them
    if (mode == GGML_METAL_FUSION_STRUCTURAL) {
        return true;
    }

    if (xn->data == nullptr || pre->data == nullptr ||
        ggml_metal_fusion_overlap(pre, xn) || ggml_metal_fusion_overlap(pre, un->src[0])) {
        return false;
    }

    // the encoder's choice for the mat-vec must be the plain _r4 one (no FWHT, no MMA)
    return ggml_metal_mv_silu_supported(mm) &&
           ggml_get_op_params_i32(mm, 1) != GGML_HINT_SRC0_IS_HADAMARD &&
           !ggml_metal_op_mul_mat_use_mma(mm);
}

// MUL + SIN + SQR + MUL + ADD (snake activation)
static bool ggml_metal_fusion_check_snake(
        const ggml_metal_fusion       * fusion,
        const ggml_tensor * const     * nodes,
        const ggml_cgraph             * gf,
        const int                     * node_idxs,
              int                       idx,
              ggml_metal_fusion_mode    mode) {
    GGML_UNUSED(fusion);
    GGML_UNUSED(mode);
    GGML_UNUSED(gf);
    GGML_UNUSED(node_idxs);
    GGML_UNUSED(idx);

    const ggml_tensor * mul0     = nodes[0];
    const ggml_tensor * sin_node = nodes[1];
    const ggml_tensor * sqr      = nodes[2];
    const ggml_tensor * mul1     = nodes[3];
    const ggml_tensor * add      = nodes[4];

    // x carries the full activation shape, a is the broadcast operand
    const ggml_tensor * x = ggml_are_same_shape(mul0, mul0->src[0]) ? mul0->src[0] : mul0->src[1];
    const ggml_tensor * a = (x == mul0->src[0]) ? mul0->src[1] : mul0->src[0];

    // mul1 reads sqr and inv_b in either operand order
    const ggml_tensor * inv_b = (mul1->src[0] == sqr) ? mul1->src[1] : mul1->src[0];

    // closure check: the trailing add reads the same x as the leading mul
    const ggml_tensor * x_in_add = (add->src[0] == mul1) ? add->src[1] : add->src[0];

    // x is in the supported whitelist and every chain intermediate shares x's type.
    // a and inv_b bind as device const float * in the kernel, so they stay F32.
    const bool types_ok =
        (x->type == GGML_TYPE_F32 || x->type == GGML_TYPE_F16 || x->type == GGML_TYPE_BF16) &&
        (a->type    == GGML_TYPE_F32) && (inv_b->type    == GGML_TYPE_F32) &&
        (mul0->type == x->type)       && (sin_node->type == x->type) &&
        (sqr->type  == x->type)       && (mul1->type     == x->type) &&
        (add->type  == x->type);

    // a / inv_b collapse to [1, C, 1, 1], x and add stay 2D
    const bool shape_ok = ggml_are_same_shape(a, inv_b) && a->ne[0] == 1 && a->ne[1] == x->ne[1];
    const bool dim_ok =
        (x->ne[2]     == 1) && (x->ne[3]     == 1) &&
        (add->ne[2]   == 1) && (add->ne[3]   == 1) &&
        (a->ne[2]     == 1) && (a->ne[3]     == 1) &&
        (inv_b->ne[2] == 1) && (inv_b->ne[3] == 1);

    // kernel reads x[idx] and a[c] / inv_b[c] linearly, so every operand is contiguous
    const bool contig_ok =
        ggml_is_contiguous(x) && ggml_is_contiguous(add) &&
        ggml_is_contiguous(a) && ggml_is_contiguous(inv_b);

    return types_ok && shape_ok && dim_ok && contig_ok && x_in_add == x;
}

#define GGML_METAL_TOPK_MOE_MAX_EXPERTS 1024

static const std::vector<ggml_op> ops_topk_moe = {
    GGML_OP_SOFT_MAX, GGML_OP_RESHAPE, GGML_OP_ARGSORT, GGML_OP_VIEW, GGML_OP_GET_ROWS
};
static const std::vector<ggml_op> ops_topk_moe_scale = {
    GGML_OP_SOFT_MAX, GGML_OP_RESHAPE, GGML_OP_ARGSORT, GGML_OP_VIEW, GGML_OP_GET_ROWS, GGML_OP_SCALE
};
static const std::vector<ggml_op> ops_topk_moe_norm = {
    GGML_OP_SOFT_MAX, GGML_OP_RESHAPE, GGML_OP_ARGSORT, GGML_OP_VIEW, GGML_OP_GET_ROWS,
    GGML_OP_RESHAPE, GGML_OP_SUM_ROWS, GGML_OP_CLAMP, GGML_OP_DIV, GGML_OP_RESHAPE
};
static const std::vector<ggml_op> ops_topk_moe_norm_scale = {
    GGML_OP_SOFT_MAX, GGML_OP_RESHAPE, GGML_OP_ARGSORT, GGML_OP_VIEW, GGML_OP_GET_ROWS,
    GGML_OP_RESHAPE, GGML_OP_SUM_ROWS, GGML_OP_CLAMP, GGML_OP_DIV, GGML_OP_RESHAPE, GGML_OP_SCALE
};
static const std::vector<ggml_op> ops_topk_moe_norm_bias = {
    GGML_OP_SOFT_MAX, GGML_OP_RESHAPE, GGML_OP_ARGSORT, GGML_OP_VIEW, GGML_OP_GET_ROWS,
    GGML_OP_RESHAPE, GGML_OP_SUM_ROWS, GGML_OP_SCALE, GGML_OP_DIV, GGML_OP_RESHAPE
};
static const std::vector<ggml_op> ops_topk_moe_norm_scale_bias = {
    GGML_OP_SOFT_MAX, GGML_OP_RESHAPE, GGML_OP_ARGSORT, GGML_OP_VIEW, GGML_OP_GET_ROWS,
    GGML_OP_RESHAPE, GGML_OP_SUM_ROWS, GGML_OP_SCALE, GGML_OP_DIV, GGML_OP_RESHAPE, GGML_OP_SCALE
};

static const std::vector<ggml_op> ops_topk_moe_sp = {
    GGML_OP_UNARY, GGML_OP_SQRT, GGML_OP_RESHAPE, GGML_OP_ADD, GGML_OP_ARGSORT, GGML_OP_VIEW, GGML_OP_GET_ROWS
};
static const std::vector<ggml_op> ops_topk_moe_sp_scale = {
    GGML_OP_UNARY, GGML_OP_SQRT, GGML_OP_RESHAPE, GGML_OP_ADD, GGML_OP_ARGSORT, GGML_OP_VIEW, GGML_OP_GET_ROWS, GGML_OP_SCALE
};
static const std::vector<ggml_op> ops_topk_moe_sp_norm = {
    GGML_OP_UNARY, GGML_OP_SQRT, GGML_OP_RESHAPE, GGML_OP_ADD, GGML_OP_ARGSORT, GGML_OP_VIEW, GGML_OP_GET_ROWS,
    GGML_OP_RESHAPE, GGML_OP_SUM_ROWS, GGML_OP_CLAMP, GGML_OP_DIV, GGML_OP_RESHAPE
};
static const std::vector<ggml_op> ops_topk_moe_sp_norm_scale = {
    GGML_OP_UNARY, GGML_OP_SQRT, GGML_OP_RESHAPE, GGML_OP_ADD, GGML_OP_ARGSORT, GGML_OP_VIEW, GGML_OP_GET_ROWS,
    GGML_OP_RESHAPE, GGML_OP_SUM_ROWS, GGML_OP_CLAMP, GGML_OP_DIV, GGML_OP_RESHAPE, GGML_OP_SCALE
};
static const std::vector<ggml_op> ops_topk_moe_sp_norm_bias = {
    GGML_OP_UNARY, GGML_OP_SQRT, GGML_OP_RESHAPE, GGML_OP_ADD, GGML_OP_ARGSORT, GGML_OP_VIEW, GGML_OP_GET_ROWS,
    GGML_OP_RESHAPE, GGML_OP_SUM_ROWS, GGML_OP_SCALE, GGML_OP_DIV, GGML_OP_RESHAPE
};
static const std::vector<ggml_op> ops_topk_moe_sp_norm_scale_bias = {
    GGML_OP_UNARY, GGML_OP_SQRT, GGML_OP_RESHAPE, GGML_OP_ADD, GGML_OP_ARGSORT, GGML_OP_VIEW, GGML_OP_GET_ROWS,
    GGML_OP_RESHAPE, GGML_OP_SUM_ROWS, GGML_OP_SCALE, GGML_OP_DIV, GGML_OP_RESHAPE, GGML_OP_SCALE
};

static const std::vector<ggml_op> ops_topk_moe_sig = {
    GGML_OP_UNARY, GGML_OP_RESHAPE, GGML_OP_ADD, GGML_OP_ARGSORT, GGML_OP_VIEW, GGML_OP_GET_ROWS
};
static const std::vector<ggml_op> ops_topk_moe_sig_scale = {
    GGML_OP_UNARY, GGML_OP_RESHAPE, GGML_OP_ADD, GGML_OP_ARGSORT, GGML_OP_VIEW, GGML_OP_GET_ROWS, GGML_OP_SCALE
};
static const std::vector<ggml_op> ops_topk_moe_sig_norm = {
    GGML_OP_UNARY, GGML_OP_RESHAPE, GGML_OP_ADD, GGML_OP_ARGSORT, GGML_OP_VIEW, GGML_OP_GET_ROWS,
    GGML_OP_RESHAPE, GGML_OP_SUM_ROWS, GGML_OP_CLAMP, GGML_OP_DIV, GGML_OP_RESHAPE
};
static const std::vector<ggml_op> ops_topk_moe_sig_norm_scale = {
    GGML_OP_UNARY, GGML_OP_RESHAPE, GGML_OP_ADD, GGML_OP_ARGSORT, GGML_OP_VIEW, GGML_OP_GET_ROWS,
    GGML_OP_RESHAPE, GGML_OP_SUM_ROWS, GGML_OP_CLAMP, GGML_OP_DIV, GGML_OP_RESHAPE, GGML_OP_SCALE
};
static const std::vector<ggml_op> ops_topk_moe_sig_norm_bias = {
    GGML_OP_UNARY, GGML_OP_RESHAPE, GGML_OP_ADD, GGML_OP_ARGSORT, GGML_OP_VIEW, GGML_OP_GET_ROWS,
    GGML_OP_RESHAPE, GGML_OP_SUM_ROWS, GGML_OP_SCALE, GGML_OP_DIV, GGML_OP_RESHAPE
};
static const std::vector<ggml_op> ops_topk_moe_sig_norm_scale_bias = {
    GGML_OP_UNARY, GGML_OP_RESHAPE, GGML_OP_ADD, GGML_OP_ARGSORT, GGML_OP_VIEW, GGML_OP_GET_ROWS,
    GGML_OP_RESHAPE, GGML_OP_SUM_ROWS, GGML_OP_SCALE, GGML_OP_DIV, GGML_OP_RESHAPE, GGML_OP_SCALE
};

static bool ggml_metal_fusion_check_topk_moe(
        const ggml_metal_fusion       * fusion,
        const ggml_tensor * const     * nodes,
        const ggml_cgraph             * gf,
        const int                     * node_idxs,
              int                       idx,
              ggml_metal_fusion_mode    mode) {
    GGML_ASSERT(fusion->ops.size() >= 3);
    GGML_UNUSED(nodes);

    const int n_ops = (int) fusion->ops.size();

    bool with_norm = false;
    for (int j = 0; j < n_ops; ++j) {
        with_norm |= fusion->ops[j] == GGML_OP_SUM_ROWS;
    }
    const bool with_scale = fusion->ops[n_ops - 1] == GGML_OP_SCALE;

    // the fusion table operates on the non-empty node sequence; the raw graph also
    // contains the RESHAPE/VIEW nodes that the fused kernel elides.
    const std::vector<ggml_op> & ops_all = fusion->ops_all;

    const int raw_start = node_idxs[idx];
    int       raw_end   = node_idxs[idx + n_ops - 1];

    // the norm variant ends with a RESHAPE that the non-empty sequence filters out;
    // include it so the output use-count check sees the real final routing tensor
    if (with_norm && !with_scale) {
        if (raw_end + 1 >= gf->n_nodes) {
            return false;
        }
        const ggml_tensor * trailing_reshape = gf->nodes[raw_end + 1];
        if (trailing_reshape->op != GGML_OP_RESHAPE || trailing_reshape->src[0] != gf->nodes[raw_end]) {
            return false;
        }
        raw_end++;
    }

    const int raw_count = raw_end - raw_start + 1;
    if (raw_count != (int) ops_all.size()) {
        return false;
    }

    int raw_idxs[GGML_METAL_FUSION_MAX];
    for (int i = 0; i < raw_count; ++i) {
        raw_idxs[i] = raw_start + i;
        if (gf->nodes[raw_start + i]->op != ops_all[i]) {
            return false;
        }
    }

    const ggml_tensor * first = gf->nodes[raw_start];
    const ggml_tensor * out   = gf->nodes[raw_end];

    // the unary chains start at the sigmoid or the softplus node and rank biased scores
    const bool with_unary = first->op == GGML_OP_UNARY;
    const bool with_sp    = with_unary && ggml_get_unary_op(first) == GGML_UNARY_OP_SOFTPLUS;
    const bool with_sig   = with_unary && ggml_get_unary_op(first) == GGML_UNARY_OP_SIGMOID;

    if (with_unary && !with_sp && !with_sig) {
        return false;
    }

    const ggml_tensor * probs;          // the scoring output
    const ggml_tensor * scores;         // the node the argsort ranks (adds the bias for the unary chains)
    const ggml_tensor * probs_reshaped;
    const ggml_tensor * argsort;
    const ggml_tensor * ids;
    const ggml_tensor * get_rows;
    const ggml_tensor * logits = first->src[0];
    int ids_off;

    if (with_unary) {
        // the softplus chains add a SQRT node, the sigmoid chains start at the sigmoid node
        const int base = with_sp ? 1 : 0;

        probs          = gf->nodes[raw_start + base + 0];
        probs_reshaped = gf->nodes[raw_start + base + 1];
        scores         = gf->nodes[raw_start + base + 2];
        argsort        = gf->nodes[raw_start + base + 3];
        ids            = gf->nodes[raw_start + base + 4];
        get_rows       = gf->nodes[raw_start + base + 5];
        ids_off        = base + 4;

        if (scores->op != GGML_OP_ADD || scores->src[0] != probs ||
            (with_sp && (probs->op != GGML_OP_SQRT || probs->src[0] != first))) {
            return false;
        }

        // the selection bias is a per-expert vector shared by all rows
        const ggml_tensor * bias = scores->src[1];
        if (bias->type != GGML_TYPE_F32 || scores->type != GGML_TYPE_F32 || !ggml_is_contiguous(bias) ||
            bias->ne[0] != probs->ne[0] || bias->ne[1] != 1 || bias->ne[2] != 1 || bias->ne[3] != 1) {
            return false;
        }
    } else {
        probs          = first;
        scores         = first;
        probs_reshaped = gf->nodes[raw_start + 1];
        argsort        = gf->nodes[raw_start + 2];
        ids            = gf->nodes[raw_start + 3];
        get_rows       = gf->nodes[raw_start + 4];
        ids_off        = 3;

        // the fused kernel implements plain softmax only
        float scale    = 1.0f;
        float max_bias = 0.0f;
        memcpy(&scale,    ((const int32_t *) first->op_params) + 0, sizeof(scale));
        memcpy(&max_bias, ((const int32_t *) first->op_params) + 1, sizeof(max_bias));
        if (scale != 1.0f || max_bias != 0.0f || first->src[1] || first->src[2]) {
            return false;
        }
    }

    if (logits->type != GGML_TYPE_F32 || probs->type != GGML_TYPE_F32 ||
        out->type != GGML_TYPE_F32 || ids->type != GGML_TYPE_I32) {
        return false;
    }

    const int64_t n_expert      = logits->ne[0];
    const int64_t n_tokens      = logits->ne[1];
    const int64_t n_expert_used = ids->ne[0];

    // note: n_tokens == 0 (no-output batch) must match so that the packing stays shape-independent
    if (n_expert <= 0 || n_expert_used <= 0 || n_expert_used > n_expert ||
        n_expert > GGML_METAL_TOPK_MOE_MAX_EXPERTS || n_expert_used > GGML_METAL_TOPK_MOE_MAX_EXPERTS) {
        return false;
    }

    if (logits->ne[2] != 1 || logits->ne[3] != 1 ||
        ids->ne[1] != n_tokens || ids->ne[2] != 1 || ids->ne[3] != 1 ||
        out->ne[0] != 1 || out->ne[1] != n_expert_used || out->ne[2] != n_tokens || out->ne[3] != 1) {
        return false;
    }

    if (!ggml_is_contiguous(logits) || !ggml_is_contiguous(out) ||
        ids->nb[0] != ggml_type_size(GGML_TYPE_I32) ||
        ids->nb[1] != ggml_type_size(GGML_TYPE_I32) * n_expert) {
        return false;
    }

    // the top-k gathers the unbiased scores, the argsort ranks the biased ones
    if (probs_reshaped->src[0] != probs || argsort->src[0] != scores ||
        ids->src[0] != argsort || get_rows->src[0] != probs_reshaped || get_rows->src[1] != ids) {
        return false;
    }

    if (with_norm) {
        const int norm_off = with_unary ? 6 + (with_sp ? 1 : 0) : 5;

        const ggml_tensor * weights_reshaped = gf->nodes[raw_start + norm_off + 0];
        const ggml_tensor * sum_rows         = gf->nodes[raw_start + norm_off + 1];
        const ggml_tensor * denom            = gf->nodes[raw_start + norm_off + 2];
        const ggml_tensor * div              = gf->nodes[raw_start + norm_off + 3];
        const ggml_tensor * out_reshaped     = gf->nodes[raw_start + norm_off + 4];

        if (weights_reshaped->src[0] != get_rows || sum_rows->src[0] != weights_reshaped ||
            denom->src[0] != sum_rows || div->src[0] != weights_reshaped || div->src[1] != denom ||
            out_reshaped->src[0] != div) {
            return false;
        }

        // the kernel applies the sum adjustment as a lower clamp or an additive bias, never a scale
        if (denom->op == GGML_OP_SCALE && ggml_get_op_params_f32(denom, 0) != 1.0f) {
            return false;
        }

        if (with_scale && out->src[0] != out_reshaped) {
            return false;
        }
    } else if (with_scale && out->src[0] != get_rows) {
        return false;
    }

    const int outputs[2] = { raw_start + ids_off, raw_end };
    if (!ggml_can_fuse_subgraph_ext(gf, raw_idxs, raw_count, ops_all.data(), outputs, 2)) {
        return false;
    }

    if (mode == GGML_METAL_FUSION_FULL) {
        if (!logits->data || !out->data || !ids->data) {
            return false;
        }
    }

    return true;
}

#define GGML_METAL_MOE_REDUCE_MAX_EXPERTS 8

struct ggml_metal_moe_reduce_match {
    const ggml_tensor * experts;
    const ggml_tensor * weights;
    const ggml_tensor * dst;
    int node_count;
};

static bool ggml_metal_fusion_match_moe_reduce(
        const ggml_cgraph * gf, int node_idx, const std::vector<ggml_op> & ops_all,
        ggml_metal_moe_reduce_match * match) {
    if (match == nullptr || node_idx < 0 || node_idx + (int) ops_all.size() > gf->n_nodes) {
        return false;
    }

    const ggml_tensor * mul = gf->nodes[node_idx];
    if (mul->op != GGML_OP_MUL || mul->type != GGML_TYPE_F32) {
        return false;
    }

    // MUL, then one VIEW per expert, then one ADD per additional expert
    const int raw_count     = (int) ops_all.size();
    const int n_expert_used = raw_count / 2;

    if (n_expert_used < 2 || n_expert_used > GGML_METAL_MOE_REDUCE_MAX_EXPERTS ||
        raw_count != 2 * n_expert_used) {
        return false;
    }

    int n_views = 0;
    while (node_idx + 1 + n_views < gf->n_nodes &&
           gf->nodes[node_idx + 1 + n_views]->op == GGML_OP_VIEW) {
        n_views++;
    }

    if (n_views != n_expert_used) {
        return false;
    }

    for (int i = n_expert_used + 1; i < raw_count; ++i) {
        if (gf->nodes[node_idx + i]->op != GGML_OP_ADD) {
            return false;
        }
    }

    int raw_idxs[GGML_METAL_FUSION_MAX];
    for (int i = 0; i < raw_count; ++i) {
        raw_idxs[i] = node_idx + i;
        if (gf->nodes[node_idx + i]->op != ops_all[i]) {
            return false;
        }
    }

    const ggml_tensor * experts = mul->src[0];
    const ggml_tensor * weights = mul->src[1];
    const ggml_tensor * dst     = gf->nodes[node_idx + raw_count - 1];

    if (experts->type != GGML_TYPE_F32 || weights->type != GGML_TYPE_F32 || dst->type != GGML_TYPE_F32) {
        return false;
    }

    const int64_t n_embd   = experts->ne[0];
    const int64_t n_tokens = experts->ne[2];

    // note: n_tokens == 0 (no-output batch) must match so that the packing stays shape-independent
    if (n_embd <= 0 || experts->ne[1] != n_expert_used || experts->ne[3] != 1 ||
        weights->ne[0] != 1 || weights->ne[1] != n_expert_used || weights->ne[2] != n_tokens || weights->ne[3] != 1 ||
        dst->ne[0] != n_embd || dst->ne[1] != n_tokens || dst->ne[2] != 1 || dst->ne[3] != 1) {
        return false;
    }

    if (!ggml_is_contiguous(experts) || !ggml_is_contiguous(weights) || !ggml_is_contiguous(dst)) {
        return false;
    }

    for (int i = 1; i <= n_expert_used; ++i) {
        const ggml_tensor * view = gf->nodes[node_idx + i];
        if (view->view_src != mul || view->src[0] != mul ||
            view->view_offs != (size_t) (i - 1) * mul->nb[1] ||
            view->ne[0] != n_embd || view->ne[1] != n_tokens ||
            view->nb[1] != mul->nb[2]) {
            return false;
        }
    }

    const ggml_tensor * prev_add = nullptr;
    for (int j = 1; j < n_expert_used; ++j) {
        const ggml_tensor * add = gf->nodes[node_idx + n_expert_used + j];
        const ggml_tensor * rhs = gf->nodes[node_idx + j + 1];
        const ggml_tensor * lhs = j == 1 ? gf->nodes[node_idx + 1] : prev_add;
        if (add->src[0] != lhs || add->src[1] != rhs) {
            return false;
        }
        prev_add = add;
    }

    const int outputs[1] = { node_idx + raw_count - 1 };
    if (!ggml_can_fuse_subgraph_ext(gf, raw_idxs, raw_count, ops_all.data(), outputs, 1)) {
        return false;
    }

    match->experts    = experts;
    match->weights    = weights;
    match->dst        = dst;
    match->node_count = raw_count;
    return true;
}

static bool ggml_metal_fusion_check_moe_reduce(
        const ggml_metal_fusion       * fusion,
        const ggml_tensor * const     * nodes,
        const ggml_cgraph             * gf,
        const int                     * node_idxs,
              int                       idx,
              ggml_metal_fusion_mode    mode) {
    GGML_UNUSED(nodes);

    ggml_metal_moe_reduce_match match;
    if (!ggml_metal_fusion_match_moe_reduce(gf, node_idxs[idx], fusion->ops_all, &match)) {
        return false;
    }

    if ((int) fusion->ops.size() != match.experts->ne[1]) {
        return false;
    }

    const int raw_end = node_idxs[idx] + match.node_count - 1;
    if (node_idxs[idx + (int) fusion->ops.size() - 1] != raw_end) {
        return false;
    }

    if (mode == GGML_METAL_FUSION_FULL) {
        if (!match.experts->data || !match.weights->data || !match.dst->data) {
            return false;
        }

        // the fused kernel reads experts and weights while writing dst, so dst must not overlap either input
        if (ggml_metal_fusion_overlap(match.dst, match.experts) || ggml_metal_fusion_overlap(match.dst, match.weights)) {
            return false;
        }
    }

    return true;
}

// q4 local addition 0006: the tail of one token's MoE block with q4's hyper-connection
// combine and the norm of the next mixer (src/graph.c: build_moe, build_hc_combine,
// build_hc_mix), in one kernel (kernel_moe_tail_hc_post_norm_f32_4):
//    0 MUL(experts, weights)  [8 VIEW]  1..7 ADD        the MoE reduce
//    8 MUL(shared, gate)  9 ADD                         the shared expert added
//    [VIEW: inject]  10 UNARY sigmoid  11 SCALE  12 DSV4_HC_POST  13 RMS_NORM
//    [RESHAPE: the norm weights as streams]  14 MUL     the nodes of HC_POST_NORM
// Outputs: the residual (12) and the normed residual (14).
static bool ggml_metal_fusion_check_moe_tail(
        const ggml_metal_fusion       * fusion,
        const ggml_tensor * const     * nodes,
        const ggml_cgraph             * gf,
        const int                     * node_idxs,
              int                       idx,
              ggml_metal_fusion_mode    mode) {
    if (!ggml_metal_moe_tail_enabled() || (ggml_metal_hc_step_mask() & 1) == 0) {
        return false;
    }

    // the reduce: its 16 raw nodes, validated as for GGML_METAL_FUSION_MOE_REDUCE
    static const std::vector<ggml_op> ops_reduce(fusion->ops_all.begin(), fusion->ops_all.begin() + 16);

    ggml_metal_moe_reduce_match match;
    if (!ggml_metal_fusion_match_moe_reduce(gf, node_idxs[idx], ops_reduce, &match)) {
        return false;
    }
    if (match.experts->ne[1] != 8 || match.experts->ne[2] != 1 ||
        node_idxs[idx + 7] != node_idxs[idx] + match.node_count - 1) {
        return false;
    }

    const ggml_tensor * moe  = nodes[7];
    const ggml_tensor * msg  = nodes[8];
    const ggml_tensor * add  = nodes[9];
    const ggml_tensor * sg   = nodes[10];
    const ggml_tensor * sc   = nodes[11];
    const ggml_tensor * post = nodes[12];
    const ggml_tensor * nm   = nodes[13];
    const ggml_tensor * mul  = nodes[14];

    if (moe != match.dst || !ggml_metal_fusion_hc_post_norm_nodes(sg, sc, post, nm, mul)) {
        return false;
    }

    const ggml_tensor * shx = msg->src[0];
    const ggml_tensor * gt  = msg->src[1];
    const ggml_tensor * inj = sg->src[0];
    const ggml_tensor * res = post->src[1];
    const ggml_tensor * w   = mul->src[1];

    // the shared expert's term added to the reduce, and the sum as the block output
    if (add->src[0] != moe || add->src[1] != msg || post->src[0] != add) {
        return false;
    }

    const int64_t n_embd = add->ne[0];
    const ggml_tensor * vecs[] = { moe, shx, msg, add };
    for (const ggml_tensor * t : vecs) {
        if (t->type != GGML_TYPE_F32 || t->ne[0] != n_embd || t->ne[1] != 1 || t->ne[2] != 1 || t->ne[3] != 1 ||
            !ggml_is_contiguous(t)) {
            return false;
        }
    }
    if (gt->type != GGML_TYPE_F32 || ggml_nelements(gt) != 1 || match.experts->ne[0] != n_embd) {
        return false;
    }

    // the views between the nodes are the inject values and the reshape of the norm
    // weights, both views of tensors outside the pattern, so the subgraph check runs on
    // the computed nodes: the reduce was checked above, and from its sum on every
    // intermediate is read only inside the pattern
    if (node_idxs[idx + 14] - node_idxs[idx] + 1 != (int) fusion->ops_all.size() ||
        gf->nodes[node_idxs[idx +  9] + 1] != inj || inj->op != GGML_OP_VIEW ||
        gf->nodes[node_idxs[idx + 13] + 1] != w   || w->op   != GGML_OP_RESHAPE) {
        return false;
    }
    const int outputs[2] = { node_idxs[idx + 14], node_idxs[idx + 12] };
    if (!ggml_can_fuse_subgraph_ext(gf, node_idxs + idx + 7, 8, fusion->ops.data() + 7, outputs, 2)) {
        return false;
    }

    if (mode == GGML_METAL_FUSION_FULL) {
        // float4 loads and stores need 16-byte aligned bases
        const ggml_tensor * al[] = { match.experts, shx, inj, res, w, post, mul };
        for (const ggml_tensor * t : al) {
            if (t->data == nullptr || ((uintptr_t) t->data) % 16 != 0) {
                return false;
            }
        }
        if (match.weights->data == nullptr || gt->data == nullptr) {
            return false;
        }

        // the two outputs are written while the inputs are read
        const ggml_tensor * ins[] = { match.experts, match.weights, shx, gt, inj, res, w };
        for (const ggml_tensor * t : ins) {
            if (ggml_metal_fusion_overlap(post, t) || ggml_metal_fusion_overlap(mul, t)) {
                return false;
            }
        }
        if (ggml_metal_fusion_overlap(post, mul)) {
            return false;
        }
    }

    return true;
}

// true if t is or views a tensor in a buffer marked as weights, such as a bias; the model loader marks its buffers before
// any graph is optimized, and tensors in unmarked or not yet allocated buffers count as non-weights in both phases
// q4 local addition 0010: the QSA selection of the query rows, as q4 builds it (src/graph.c:
// build_attention on the QSA path). The three nodes follow each other in the graph:
//    0 TOP_K(score [n_pool, rows])  1 TOP_K_MASK(keep, 0, score, blocks, extra)
//    2 FLASH_ATTN_EXT(q, k, v, mask = 1) on its sparse path (the n_kv_max hint)
// One kernel (kernel_qsa_select) writes the index lists of the sparse attention kernel from
// the scores; the picks (0) and the mask (1) are not written. Output: the attention (2).
static bool ggml_metal_fusion_check_qsa_select(
        const ggml_metal_fusion       * fusion,
        const ggml_tensor * const     * nodes,
        const ggml_cgraph             * gf,
        const int                     * node_idxs,
              int                       idx,
              ggml_metal_fusion_mode    mode) {
    if (!ggml_metal_qsa_select_enabled()) {
        return false;
    }

    const ggml_tensor * top = nodes[0];
    const ggml_tensor * msk = nodes[1];
    const ggml_tensor * fa  = nodes[2];

    if (top->op != GGML_OP_TOP_K || msk->op != GGML_OP_TOP_K_MASK || fa->op != GGML_OP_FLASH_ATTN_EXT) {
        return false;
    }

    const ggml_tensor * score  = top->src[0];
    const ggml_tensor * keep   = msk->src[0];
    const ggml_tensor * blocks = msk->src[3];
    const ggml_tensor * extra  = msk->src[4];

    // the dataflow: the mask of the picks of these scores, read by the attention alone
    if (score == nullptr || keep == nullptr || blocks == nullptr ||
        msk->src[1] != top || msk->src[2] != score || fa->src[3] != msk || fa->src[5] != nullptr) {
        return false;
    }

    if (score->type != GGML_TYPE_F32 || top->type != GGML_TYPE_I32 || blocks->type != GGML_TYPE_I32 ||
        (extra && extra->type != GGML_TYPE_I32) ||
        (msk->type != GGML_TYPE_F16 && msk->type != GGML_TYPE_F32) || keep->type != msk->type) {
        return false;
    }

    // the stock top-k must be the radix one (its ties are the ones the kernel reproduces),
    // and the attention must take its sparse path
    const int64_t n_pool = score->ne[0];
    const int64_t top_k  = top->ne[0];
    const int64_t n_kv   = msk->ne[0];
    if (!ggml_metal_op_top_k_use_radix(top) || top_k < 1 || top_k > n_pool || n_pool > (1 << 30) ||
        ggml_metal_op_flash_attn_ext_extra_idx(fa) == 0) {
        return false;
    }

    // the lists hold every cell the picks can name, so none is cut short
    int32_t n_kv_max = 0;
    memcpy(&n_kv_max, ((const int32_t *) fa->op_params) + 4, sizeof(n_kv_max));
    if ((int64_t) n_kv_max < blocks->ne[0]*top_k + (extra ? extra->ne[0] : 0)) {
        return false;
    }

    // the cell bitmap fits in threadgroup memory
    if (n_kv < 1 || (n_kv + 31)/32 > OP_QSA_SELECT_MAX_WORDS || keep->ne[0] != n_kv) {
        return false;
    }

    // one row of scores and of picks per row of the mask; `keep` has that row or one for all
    for (int d = 1; d < 4; ++d) {
        if (score->ne[d] != msk->ne[d] || top->ne[d] != msk->ne[d] ||
            (keep->ne[d] != 1 && keep->ne[d] != msk->ne[d]) ||
            (extra && extra->ne[d] != msk->ne[d])) {
            return false;
        }
    }

    // layouts the kernel reads with
    if (score->nb[0] != sizeof(float) || keep->nb[0] != ggml_type_size(keep->type) ||
        blocks->ne[0] < 1 || blocks->ne[0] > 64 || blocks->ne[2] != 1 || blocks->ne[3] != 1 ||
        (extra && extra->ne[0] > (1 << 20))) {
        return false;
    }

    // the picks and the mask are read only inside the group
    const int raw_idxs[3] = { node_idxs[idx], node_idxs[idx + 1], node_idxs[idx + 2] };
    const int outputs[1]  = { node_idxs[idx + 2] };
    if (!ggml_can_fuse_subgraph_ext(gf, raw_idxs, 3, fusion->ops.data(), outputs, 1)) {
        return false;
    }

    if (mode == GGML_METAL_FUSION_FULL) {
        const ggml_tensor * mem[] = { score, keep, blocks, fa };
        for (const ggml_tensor * t : mem) {
            if (t->data == nullptr) {
                return false;
            }
        }
        if (extra && extra->data == nullptr) {
            return false;
        }
    }

    return true;
}

static bool ggml_metal_tensor_is_weight(const struct ggml_tensor * t) {
    const ggml_tensor * base = t->view_src != NULL ? t->view_src : t;

    return base->buffer != NULL && ggml_backend_buffer_get_usage(base->buffer) == GGML_BACKEND_BUFFER_USAGE_WEIGHTS;
}

static const struct ggml_tensor * ggml_metal_mul_mat_add_operand(const struct ggml_tensor * mm, const struct ggml_tensor * add) {
    if (add->op != GGML_OP_ADD || (add->src[0] == mm) == (add->src[1] == mm)) {
        return NULL;
    }

    const ggml_tensor * other = add->src[0] == mm ? add->src[1] : add->src[0];

    const bool ok = other->type == GGML_TYPE_F32 && add->type == GGML_TYPE_F32 && !ggml_metal_tensor_is_weight(other);

    return ok ? other : NULL;
}

static const struct ggml_tensor * ggml_metal_mul_mat_add_residual(const struct ggml_tensor * mm, const struct ggml_tensor * add) {
    const ggml_tensor * res = ggml_metal_mul_mat_add_operand(mm, add);

    const bool ok = res != NULL && ggml_are_same_shape(res, mm) &&
        ggml_is_contiguous(res) && ggml_is_contiguous(mm) && ggml_is_contiguous(add);

    return ok ? res : NULL;
}

// MUL_MAT + ADD of an f32 non-weight: the reorder packs it without reading row counts, so ubatch sizes share one order;
// the encoder fuses only a same-shape residual in the few-row MMA store, which the sum may overlap only in place
static bool ggml_metal_fusion_check_mul_mat_add(
        const ggml_metal_fusion       * fusion,
        const ggml_tensor * const     * nodes,
        const ggml_cgraph             * gf,
        const int                     * node_idxs,
              int                       idx,
              ggml_metal_fusion_mode    mode) {
    GGML_UNUSED(gf);
    GGML_UNUSED(node_idxs);
    GGML_UNUSED(idx);
    GGML_UNUSED(fusion);

    const ggml_tensor * mm  = nodes[0];
    const ggml_tensor * add = nodes[1];

    if (ggml_get_src_scale(mm, 0) != nullptr) {
        return false;
    }

    if (ggml_metal_mul_mat_add_operand(mm, add) == nullptr ||
        !ggml_metal_op_mul_mat_may_use_mma(mm)) {
        return false;
    }

    if (mode == GGML_METAL_FUSION_STRUCTURAL) {
        return true;
    }

    const ggml_tensor * res = ggml_metal_mul_mat_add_residual(mm, add);

    if (res == nullptr || !ggml_metal_op_mul_mat_use_mma(mm)) {
        return false;
    }

    return !ggml_metal_fusion_overlap(add, mm->src[0]) && !ggml_metal_fusion_overlap(add, mm->src[1]) &&
        (add->data == res->data || !ggml_metal_fusion_overlap(add, res));
}

// ---- patterns ------------------------------------------------------------

static const std::vector<ggml_op> ops_norm_mul         = { GGML_OP_NORM, GGML_OP_MUL };
static const std::vector<ggml_op> ops_norm_mul_add     = { GGML_OP_NORM, GGML_OP_MUL, GGML_OP_ADD };
static const std::vector<ggml_op> ops_norm_scale       = { GGML_OP_NORM, GGML_OP_SCALE };
static const std::vector<ggml_op> ops_rms_norm_mul     = { GGML_OP_RMS_NORM, GGML_OP_MUL };
static const std::vector<ggml_op> ops_rms_norm_mul_add = { GGML_OP_RMS_NORM, GGML_OP_MUL, GGML_OP_ADD };
static const std::vector<ggml_op> ops_rms_norm_scale   = { GGML_OP_RMS_NORM, GGML_OP_SCALE };

static const std::vector<ggml_op> ops_add_2 = { GGML_OP_ADD, GGML_OP_ADD };
static const std::vector<ggml_op> ops_add_3 = { GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD };
static const std::vector<ggml_op> ops_add_4 = { GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD };
static const std::vector<ggml_op> ops_add_5 = { GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD };
static const std::vector<ggml_op> ops_add_6 = { GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD };
static const std::vector<ggml_op> ops_add_7 = { GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD };
static const std::vector<ggml_op> ops_snake = { GGML_OP_MUL, GGML_OP_SIN, GGML_OP_SQR, GGML_OP_MUL, GGML_OP_ADD };

static const std::vector<ggml_op> ops_gdn_cache = { GGML_OP_GATED_DELTA_NET, GGML_OP_CPY };

static const std::vector<ggml_op> ops_ssm_conv_silu = { GGML_OP_SSM_CONV, GGML_OP_UNARY };

static const std::vector<ggml_op> ops_moe_reduce_2 = {
    GGML_OP_MUL, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_ADD
};
static const std::vector<ggml_op> ops_moe_reduce_3 = {
    GGML_OP_MUL, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_ADD, GGML_OP_ADD
};
static const std::vector<ggml_op> ops_moe_reduce_4 = {
    GGML_OP_MUL, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW,
    GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD
};
static const std::vector<ggml_op> ops_moe_reduce_5 = {
    GGML_OP_MUL, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW,
    GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD
};
static const std::vector<ggml_op> ops_moe_reduce_6 = {
    GGML_OP_MUL, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW,
    GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD
};
static const std::vector<ggml_op> ops_moe_reduce_7 = {
    GGML_OP_MUL, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW,
    GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD
};
static const std::vector<ggml_op> ops_moe_reduce_8 = {
    GGML_OP_MUL,
    GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW,
    GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD
};

static const std::vector<ggml_op> ops_mul_mat_add = { GGML_OP_MUL_MAT, GGML_OP_ADD };
static const std::vector<ggml_op> ops_silu_mul_mv = { GGML_OP_UNARY, GGML_OP_MUL_MAT };

// q4 local addition 0004 (the nodes are listed at the two checks)
static const std::vector<ggml_op> ops_hc_post_norm = {
    GGML_OP_UNARY, GGML_OP_SCALE, GGML_OP_DSV4_HC_POST, GGML_OP_RMS_NORM, GGML_OP_RESHAPE, GGML_OP_MUL,
};
// q4 local addition 0006: ops_moe_reduce_8, the shared expert's MUL and ADD, the view of
// the inject values, ops_hc_post_norm
static const std::vector<ggml_op> ops_moe_tail_8 = {
    GGML_OP_MUL,
    GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW, GGML_OP_VIEW,
    GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD, GGML_OP_ADD,
    GGML_OP_MUL, GGML_OP_ADD,
    GGML_OP_VIEW,
    GGML_OP_UNARY, GGML_OP_SCALE, GGML_OP_DSV4_HC_POST, GGML_OP_RMS_NORM, GGML_OP_RESHAPE, GGML_OP_MUL,
};
// q4 local addition 0007: the nodes of ggml_metal_fusion_check_ssm_conv_step
static const std::vector<ggml_op> ops_ssm_conv_step = {
    GGML_OP_CONCAT, GGML_OP_VIEW, GGML_OP_CPY, GGML_OP_SSM_CONV, GGML_OP_UNARY,
};
// q4 local addition 0010: the nodes of ggml_metal_fusion_check_qsa_select
static const std::vector<ggml_op> ops_qsa_select = {
    GGML_OP_TOP_K, GGML_OP_TOP_K_MASK, GGML_OP_FLASH_ATTN_EXT,
};
static const std::vector<ggml_op> ops_silu_mv_hc_pre = {
    GGML_OP_UNARY, GGML_OP_MUL_MAT, GGML_OP_RESHAPE, GGML_OP_DSV4_HC_PRE,
};
static const std::vector<ggml_op> ops_gdn_step = {
    GGML_OP_RMS_NORM, GGML_OP_SCALE, GGML_OP_RMS_NORM, GGML_OP_SCALE,
    GGML_OP_ADD, GGML_OP_UNARY, GGML_OP_MUL, GGML_OP_RESHAPE, GGML_OP_UNARY,
    GGML_OP_GATED_DELTA_NET, GGML_OP_VIEW, GGML_OP_CPY, GGML_OP_VIEW,
    GGML_OP_RMS_NORM, GGML_OP_MUL, GGML_OP_UNARY, GGML_OP_MUL
};

static const std::vector<ggml_metal_fusion> ggml_metal_fusions = {
    { GGML_METAL_FUSION_NORM_MUL,     ops_norm_mul,         {}, false, ggml_metal_fusion_check_norm },
    { GGML_METAL_FUSION_NORM_MUL_ADD, ops_norm_mul_add,     {}, false, ggml_metal_fusion_check_norm },
    { GGML_METAL_FUSION_NORM_SCALE,   ops_norm_scale,       {}, false, ggml_metal_fusion_check_norm },
    { GGML_METAL_FUSION_NORM_MUL,     ops_rms_norm_mul,     {}, false, ggml_metal_fusion_check_norm },
    { GGML_METAL_FUSION_NORM_MUL_ADD, ops_rms_norm_mul_add, {}, false, ggml_metal_fusion_check_norm },
    { GGML_METAL_FUSION_NORM_SCALE,   ops_rms_norm_scale,   {}, false, ggml_metal_fusion_check_norm },

    { GGML_METAL_FUSION_ADD_CHAIN, ops_add_2, {}, false, ggml_metal_fusion_check_add_chain },
    { GGML_METAL_FUSION_ADD_CHAIN, ops_add_3, {}, false, ggml_metal_fusion_check_add_chain },
    { GGML_METAL_FUSION_ADD_CHAIN, ops_add_4, {}, false, ggml_metal_fusion_check_add_chain },
    { GGML_METAL_FUSION_ADD_CHAIN, ops_add_5, {}, false, ggml_metal_fusion_check_add_chain },
    { GGML_METAL_FUSION_ADD_CHAIN, ops_add_6, {}, false, ggml_metal_fusion_check_add_chain },
    { GGML_METAL_FUSION_ADD_CHAIN, ops_add_7, {}, false, ggml_metal_fusion_check_add_chain },

    { GGML_METAL_FUSION_SNAKE, ops_snake, {}, false, ggml_metal_fusion_check_snake },

    { GGML_METAL_FUSION_GDN_CACHE, ops_gdn_cache, {}, true, ggml_metal_fusion_check_gdn_cache },

    { GGML_METAL_FUSION_TOPK_MOE, ops_topk_moe,                     {1}, true, ggml_metal_fusion_check_topk_moe },
    { GGML_METAL_FUSION_TOPK_MOE, ops_topk_moe_scale,               {1}, true, ggml_metal_fusion_check_topk_moe },
    { GGML_METAL_FUSION_TOPK_MOE, ops_topk_moe_norm,                {1}, true, ggml_metal_fusion_check_topk_moe },
    { GGML_METAL_FUSION_TOPK_MOE, ops_topk_moe_norm_scale,          {1}, true, ggml_metal_fusion_check_topk_moe },
    { GGML_METAL_FUSION_TOPK_MOE, ops_topk_moe_norm_bias,           {1}, true, ggml_metal_fusion_check_topk_moe },
    { GGML_METAL_FUSION_TOPK_MOE, ops_topk_moe_norm_scale_bias,     {1}, true, ggml_metal_fusion_check_topk_moe },
    { GGML_METAL_FUSION_TOPK_MOE, ops_topk_moe_sp,                  {3}, true, ggml_metal_fusion_check_topk_moe },
    { GGML_METAL_FUSION_TOPK_MOE, ops_topk_moe_sp_scale,            {3}, true, ggml_metal_fusion_check_topk_moe },
    { GGML_METAL_FUSION_TOPK_MOE, ops_topk_moe_sp_norm,             {3}, true, ggml_metal_fusion_check_topk_moe },
    { GGML_METAL_FUSION_TOPK_MOE, ops_topk_moe_sp_norm_scale,       {3}, true, ggml_metal_fusion_check_topk_moe },
    { GGML_METAL_FUSION_TOPK_MOE, ops_topk_moe_sp_norm_bias,        {3}, true, ggml_metal_fusion_check_topk_moe },
    { GGML_METAL_FUSION_TOPK_MOE, ops_topk_moe_sp_norm_scale_bias,  {3}, true, ggml_metal_fusion_check_topk_moe },
    { GGML_METAL_FUSION_TOPK_MOE, ops_topk_moe_sig,                 {2}, true, ggml_metal_fusion_check_topk_moe },
    { GGML_METAL_FUSION_TOPK_MOE, ops_topk_moe_sig_scale,           {2}, true, ggml_metal_fusion_check_topk_moe },
    { GGML_METAL_FUSION_TOPK_MOE, ops_topk_moe_sig_norm,            {2}, true, ggml_metal_fusion_check_topk_moe },
    { GGML_METAL_FUSION_TOPK_MOE, ops_topk_moe_sig_norm_scale,      {2}, true, ggml_metal_fusion_check_topk_moe },
    { GGML_METAL_FUSION_TOPK_MOE, ops_topk_moe_sig_norm_bias,       {2}, true, ggml_metal_fusion_check_topk_moe },
    { GGML_METAL_FUSION_TOPK_MOE, ops_topk_moe_sig_norm_scale_bias, {2}, true, ggml_metal_fusion_check_topk_moe },

    { GGML_METAL_FUSION_MOE_REDUCE, ops_moe_reduce_2, {}, true, ggml_metal_fusion_check_moe_reduce },
    { GGML_METAL_FUSION_MOE_REDUCE, ops_moe_reduce_3, {}, true, ggml_metal_fusion_check_moe_reduce },
    { GGML_METAL_FUSION_MOE_REDUCE, ops_moe_reduce_4, {}, true, ggml_metal_fusion_check_moe_reduce },
    { GGML_METAL_FUSION_MOE_REDUCE, ops_moe_reduce_5, {}, true, ggml_metal_fusion_check_moe_reduce },
    { GGML_METAL_FUSION_MOE_REDUCE, ops_moe_reduce_6, {}, true, ggml_metal_fusion_check_moe_reduce },
    { GGML_METAL_FUSION_MOE_REDUCE, ops_moe_reduce_7, {}, true, ggml_metal_fusion_check_moe_reduce },
    { GGML_METAL_FUSION_MOE_REDUCE, ops_moe_reduce_8, {}, true, ggml_metal_fusion_check_moe_reduce },

    { GGML_METAL_FUSION_SSM_CONV_SILU, ops_ssm_conv_silu, {}, false, ggml_metal_fusion_check_ssm_conv_silu },

    { GGML_METAL_FUSION_MUL_MAT_ADD, ops_mul_mat_add, {}, false, ggml_metal_fusion_check_mul_mat_add },

    { GGML_METAL_FUSION_SILU_MUL_MV, ops_silu_mul_mv, {}, true, ggml_metal_fusion_check_silu_mul_mv },

    { GGML_METAL_FUSION_GDN_STEP, ops_gdn_step, {9}, true, ggml_metal_fusion_check_gdn_step },

    { GGML_METAL_FUSION_HC_POST_NORM,   ops_hc_post_norm,   {2}, true, ggml_metal_fusion_check_hc_post_norm },
    { GGML_METAL_FUSION_SILU_MV_HC_PRE, ops_silu_mv_hc_pre, {},  true, ggml_metal_fusion_check_silu_mv_hc_pre },

    { GGML_METAL_FUSION_MOE_TAIL, ops_moe_tail_8, {12}, true, ggml_metal_fusion_check_moe_tail },

    { GGML_METAL_FUSION_SSM_CONV_STEP, ops_ssm_conv_step, {1}, true, ggml_metal_fusion_check_ssm_conv_step },

    { GGML_METAL_FUSION_QSA_SELECT, ops_qsa_select, {}, true, ggml_metal_fusion_check_qsa_select },
};

// ---- alloc deps -----------------------------------------------------------

static bool ggml_metal_fusion_match_raw_pattern(
        const ggml_cgraph * gf, int node_idx, const std::vector<ggml_op> & ops) {
    if (node_idx < 0 || node_idx + (int) ops.size() > gf->n_nodes) {
        return false;
    }

    for (int i = 0; i < (int) ops.size(); ++i) {
        if (gf->nodes[node_idx + i]->op != ops[i]) {
            return false;
        }
    }

    return true;
}

static void ggml_metal_fusion_add_pattern_alloc_deps(
        void * user_data,
        void (*add_alloc_dep)(void *, ggml_tensor *, ggml_tensor *),
        ggml_cgraph * gf,
        const ggml_metal_fusion * fusion,
        int node_idx) {
    const int last_node = node_idx + (int) fusion->ops_all.size() - 1;

    // keep all external inputs alive until the fused output
    std::set<ggml_tensor *> seen;
    for (int j = 0; j < (int) fusion->ops_all.size(); ++j) {
        ggml_tensor * node = gf->nodes[node_idx + j];
        for (int s = 0; s < GGML_MAX_SRC; ++s) {
            ggml_tensor * src = node->src[s];
            if (src && seen.insert(src).second) {
                add_alloc_dep(user_data, src, gf->nodes[last_node]);
            }
        }
        seen.insert(node);
    }
}

void ggml_metal_fusion_add_alloc_deps(
        void * user_data,
        void (*add_alloc_dep)(void *, ggml_tensor *, ggml_tensor *),
        ggml_cgraph * gf) {
    for (int i = 0; i < gf->n_nodes; ++i) {
        const ggml_metal_fusion * best = nullptr;
        int best_raw = 0;

        for (const ggml_metal_fusion & fusion : ggml_metal_fusions) {
            if ((int) fusion.ops_all.size() <= best_raw) {
                continue;
            }
            if (ggml_metal_fusion_match_raw_pattern(gf, i, fusion.ops_all)) {
                best = &fusion;
                best_raw = (int) fusion.ops_all.size();
            }
        }

        if (best) {
            ggml_metal_fusion_add_pattern_alloc_deps(user_data, add_alloc_dep, gf, best, i);
            i += best_raw - 1;
        }
    }
}

// ---- shared fusion info ---------------------------------------------------

static std::string ggml_metal_fusion_label(const ggml_metal_fusion * fusion) {
    GGML_ASSERT(fusion != nullptr);

    std::string label;
    for (int j = 0; j < (int) fusion->ops.size(); j++) {
        if (j > 0) {
            label += '+';
        }
        label += ggml_op_name(fusion->ops[j]);
    }
    return label;
}

struct ggml_metal_fusion_info {
    std::vector<std::string> labels;
    std::vector<uint64_t>    counts;
    bool enabled;
    bool stats;
    bool labels_set;
    int  debug;
};

struct ggml_metal_fusion_info * ggml_metal_fusion_info_init(bool enabled, int debug) {
    ggml_metal_fusion_info * finfo = new ggml_metal_fusion_info;
    finfo->enabled    = enabled;
    finfo->stats      = debug > 0;
    finfo->labels_set = false;
    finfo->debug      = debug;

    if (finfo->stats) {
        ggml_metal_fusion_info_labels_init(finfo);
    }

    return finfo;
}

void ggml_metal_fusion_info_free(ggml_metal_fusion_info * finfo) {
    delete finfo;
}

bool ggml_metal_fusion_info_enabled(const ggml_metal_fusion_info * finfo) {
    return finfo->enabled;
}

bool ggml_metal_fusion_info_stats(const ggml_metal_fusion_info * finfo) {
    return finfo->stats;
}

int ggml_metal_fusion_info_debug(const ggml_metal_fusion_info * finfo) {
    return finfo->debug;
}

int ggml_metal_fusion_info_n_fusions(const ggml_metal_fusion_info * finfo) {
    return (int) finfo->labels.size();
}

const char * ggml_metal_fusion_info_label(const ggml_metal_fusion_info * finfo, int idx) {
    GGML_ASSERT(idx >= 0 && idx < (int) finfo->labels.size());
    return finfo->labels[idx].c_str();
}

uint64_t ggml_metal_fusion_info_count(const ggml_metal_fusion_info * finfo, int idx) {
    GGML_ASSERT(idx >= 0 && idx < (int) finfo->counts.size());
    return finfo->counts[idx];
}

void ggml_metal_fusion_info_count_fusion(ggml_metal_fusion_info * finfo, const ggml_metal_fusion * fusion) {
    if (!finfo->stats || fusion == nullptr) {
        return;
    }

    const ptrdiff_t idx = fusion - ggml_metal_fusions.data();
    if (idx >= 0 && idx < (ptrdiff_t) finfo->counts.size()) {
        finfo->counts[idx]++;
    }
}

void ggml_metal_fusion_info_set_enabled(ggml_metal_fusion_info * finfo, bool enabled) {
    finfo->enabled = enabled;
}

void ggml_metal_fusion_info_labels_init(ggml_metal_fusion_info * finfo) {
    if (finfo->labels_set) {
        return;
    }

    finfo->labels.clear();
    finfo->counts.assign(ggml_metal_fusions.size(), 0);
    finfo->labels.reserve(ggml_metal_fusions.size());

    for (const ggml_metal_fusion & fusion : ggml_metal_fusions) {
        finfo->labels.emplace_back(ggml_metal_fusion_label(&fusion));
    }

    finfo->labels_set = true;
}

void ggml_metal_fusion_info_stats_init(ggml_metal_fusion_info * finfo) {
    finfo->stats = true;
    ggml_metal_fusion_info_labels_init(finfo);
}

void ggml_metal_fusion_info_stats_reset(ggml_metal_fusion_info * finfo) {
    std::fill(finfo->counts.begin(), finfo->counts.end(), 0);
}

int ggml_metal_fusion_info_stats_get(const ggml_metal_fusion_info * finfo, const char ** labels, uint64_t * counts, int n) {
    const int n_fusions = (int) finfo->labels.size();

    if (labels == nullptr) {
        return n_fusions;
    }

    const int n_fill = std::min(n, n_fusions);
    for (int i = 0; i < n_fill; i++) {
        labels[i] = finfo->labels[i].c_str();
        if (counts != nullptr) {
            counts[i] = finfo->counts[i];
        }
    }

    return n_fill;
}

// ---- memory-range checks -------------------------------------------------

// reject fusions where an external source overlaps any fused output. the fused
// kernels elide intermediate nodes, so only sources that are not part of the
// fused subgraph can cause read/write races with the output.
static bool ggml_metal_fusion_check_memory_ranges(
        const ggml_metal_fusion      * fusion,
        const ggml_tensor * const    * nodes,
        int                            node_count) {
    // some fused kernels write through a tensor that also appears as a source (e.g. the gdn
    // cache cpy), so a source that is the same memory as the output is not an external read
    // source
    auto same_memory = [](const ggml_tensor * a, const ggml_tensor * b) {
        if (a->data && b->data && a->data == b->data) {
            return true;
        }
        for (const ggml_tensor * v = a; v; v = v->view_src) {
            if (v == b) {
                return true;
            }
        }
        for (const ggml_tensor * v = b; v; v = v->view_src) {
            if (v == a) {
                return true;
            }
        }
        return false;
    };

    auto nodes_overlap = [](const ggml_tensor * a, const ggml_tensor * b) {
        if (!a || !b || !a->data || !b->data || !a->buffer || !b->buffer) {
            return false;
        }

        if (a->buffer != b->buffer) {
            return false;
        }

        const int64_t a_start = (int64_t) a->data;
        const int64_t a_end   = a_start + ggml_backend_buft_get_alloc_size(a->buffer->buft, a);
        const int64_t b_start = (int64_t) b->data;
        const int64_t b_end   = b_start + ggml_backend_buft_get_alloc_size(b->buffer->buft, b);

        return (b_start <= a_start && a_start < b_end) ||
               (a_start <= b_start && b_start < a_end);
    };

    auto is_intermediate = [](const ggml_tensor * src, const ggml_tensor * const * nodes, int j) {
        for (int k = 0; k < j; ++k) {
            if (src == nodes[k]) {
                return true;
            }
            for (const ggml_tensor * view_src = src->view_src; view_src; view_src = view_src->view_src) {
                if (view_src == nodes[k]) {
                    return true;
                }
            }
        }
        return false;
    };

    auto check_dst = [&](const ggml_tensor * dst) {
        for (int j = 0; j < node_count; ++j) {
            for (int s = 0; s < GGML_MAX_SRC; ++s) {
                const ggml_tensor * src = nodes[j]->src[s];
                if (!src || src->op == GGML_OP_NONE || same_memory(src, dst)) {
                    continue;
                }

                if (nodes_overlap(dst, src) && !is_intermediate(src, nodes, j)) {
                    return false;
                }
            }
        }
        return true;
    };

    if (!check_dst(nodes[node_count - 1])) {
        return false;
    }

    for (int offset : fusion->outs) {
        GGML_ASSERT(offset >= 0 && offset < node_count);
        if (!check_dst(nodes[offset])) {
            return false;
        }
    }

    return true;
}

// ---- queries -------------------------------------------------------------

// find the longest pattern matching the node sequence starting at idx
// (idx is a position in node_idxs, which maps to graph node indices)
const ggml_metal_fusion * ggml_metal_fusion_next(
        const ggml_cgraph * gf,
        const int * node_idxs,
        int n_idxs,
        int idx,
        ggml_metal_fusion_mode mode,
        int * n_out) {
    const ggml_metal_fusion * res = nullptr;
    int best = 1;

    for (const ggml_metal_fusion & fusion : ggml_metal_fusions) {
        const int n_ops = (int) fusion.ops.size();

        // only look for a longer match than the current best
        if (n_ops <= best) {
            continue;
        }
        if (idx + n_ops > n_idxs) {
            continue;
        }

        const ggml_tensor * nodes[GGML_METAL_FUSION_MAX];

        // the op sequence must match exactly
        bool ok = true;
        for (int j = 0; j < n_ops; j++) {
            nodes[j] = gf->nodes[node_idxs[idx + j]];
            if (nodes[j]->op != fusion.ops[j]) {
                ok = false;
                break;
            }
        }
        if (!ok) {
            continue;
        }

        if (!fusion.unsafe) {
            // common element-wise chain constraints: each node reads the previous one,
            // and all nodes have the same shape
            for (int j = 1; j < n_ops && ok; j++) {
                if (nodes[j]->src[0] != nodes[j - 1] && nodes[j]->src[1] != nodes[j - 1]) {
                    ok = false;
                    break;
                }
                if (!ggml_are_same_shape(nodes[j], nodes[j - 1])) {
                    ok = false;
                    break;
                }
            }
            if (!ok) {
                continue;
            }

            // primary output is the last node; additional outputs come from fusion.outs
            int outputs_buf[GGML_METAL_FUSION_MAX];
            outputs_buf[0] = node_idxs[idx + n_ops - 1];
            for (size_t i = 0; i < fusion.outs.size(); ++i) {
                const int out_offset = fusion.outs[i];
                GGML_ASSERT(out_offset >= 0 && out_offset < n_ops);
                outputs_buf[i + 1] = node_idxs[idx + out_offset];
            }

            const int n_outputs = 1 + (int) fusion.outs.size();

            // structural subgraph checks (op sequence, elidable uses, view containment)
            if (!ggml_can_fuse_subgraph_ext(gf, node_idxs + idx, n_ops, fusion.ops.data(), outputs_buf, n_outputs)) {
                continue;
            }
        }

        // pattern-specific checks (the sole validator for unsafe patterns)
        if (fusion.check && !fusion.check(&fusion, nodes, gf, node_idxs, idx, mode)) {
            continue;
        }

        // the compute phase has allocated tensors and can detect aliasing between
        // external sources and fused outputs; the optimizer phase cannot do this yet
        if (mode == GGML_METAL_FUSION_FULL &&
                !ggml_metal_fusion_check_memory_ranges(&fusion, nodes, n_ops)) {
            continue;
        }

        best = n_ops;
        res = &fusion;
    }

    *n_out = best;

    return res;
}

// optimize phase: maximum number of nodes starting at idx (a raw sequential graph index) that
// could be fused, chaining patterns back-to-back. matching runs on the same filtered (view
// transparent) node sequence that the compute phase uses, so the returned count is the raw index
// span from idx to the last matched node (intermediate views are packed along).
int ggml_metal_fusion_max(const ggml_cgraph * gf, int idx) {
    // a view node cannot start a pattern - pack it alone
    if (ggml_op_is_empty(gf->nodes[idx]->op)) {
        return 1;
    }

    // collect the non-view node indices starting at idx; 0-element tensors are included so
    // that empty graphs pack like their non-empty counterparts (see ggml_metal_fusion_filter_ops)
    int idxs[GGML_METAL_FUSION_MAX];
    int n_idxs = 0;
    for (int i = idx; i < gf->n_nodes && n_idxs < GGML_METAL_FUSION_MAX; i++) {
        if (!ggml_op_is_empty(gf->nodes[i]->op)) {
            idxs[n_idxs++] = i;
        }
    }
    if (n_idxs == 0) {
        return 1;
    }

    int total = 0;
    int i_f = 0;

    while (i_f < n_idxs && total < GGML_METAL_FUSION_MAX) {
        int len = 1;
        const ggml_metal_fusion * fusion = ggml_metal_fusion_next(gf, idxs, n_idxs, i_f, GGML_METAL_FUSION_STRUCTURAL, &len);
        if (!fusion || total + len > GGML_METAL_FUSION_MAX) {
            break;
        }
        // q4 local addition 0003: stop before a pattern whose raw span (views included) would
        // not fit, rather than cutting it below: a cut group lets the reorder put other nodes
        // between its last nodes, and the encoder then no longer sees the pattern
        if (idxs[i_f + len - 1] - idx + 1 > GGML_METAL_FUSION_MAX) {
            break;
        }

        total += len;
        i_f += len;
    }

    if (i_f == 0) {
        return 1;
    }

    // map the matched non-empty nodes back to the raw index span (views are included)
    return std::min(GGML_METAL_FUSION_MAX, idxs[i_f - 1] - idx + 1);
}
