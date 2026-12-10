#include "common.h"

constant bool FC_topk_moe_with_norm [[function_constant(FC_TOPK_MOE + 0)]];
constant int  FC_topk_moe_n_expert  [[function_constant(FC_TOPK_MOE + 1)]];
constant int  FC_topk_moe_top_k     [[function_constant(FC_TOPK_MOE + 2)]];
constant int  FC_topk_moe_gating    [[function_constant(FC_TOPK_MOE + 3)]];
constant bool FC_topk_moe_pbias     [[function_constant(FC_TOPK_MOE + 4)]];

constant int  FC_moe_reduce_n_expert_used [[function_constant(FC_MOE_REDUCE + 0)]];

// bitonic sort implementation following the CUDA kernels as reference
typedef void (argsort_t)(
        constant   ggml_metal_kargs_argsort & args,
        device   const char * src0,
        device      int32_t * dst,
        threadgroup int32_t * shmem_i32 [[threadgroup(0)]],
        uint3   tgpig[[threadgroup_position_in_grid]],
        ushort3 tpitg[[thread_position_in_threadgroup]],
        ushort3   ntg[[threads_per_threadgroup]]);

template<ggml_sort_order order>
kernel void kernel_argsort_f32_i32(
        constant   ggml_metal_kargs_argsort & args,
        device   const char * src0,
        device      int32_t * dst,
        threadgroup int32_t * shmem_i32 [[threadgroup(0)]],
        uint3   tgpig[[threadgroup_position_in_grid]],
        ushort3 tpitg[[thread_position_in_threadgroup]],
        ushort3   ntg[[threads_per_threadgroup]]) {
    // bitonic sort
    const int col = tpitg[0];
    const int ib  = tgpig[0] / args.ne01;

    const int i00 = ib*ntg.x;
    const int i01 = tgpig[0] % args.ne01;
    const int i02 = tgpig[1];
    const int i03 = tgpig[2];

    device const float * src0_row = (device const float *) (src0 + args.nb01*i01 + args.nb02*i02 + args.nb03*i03);

    // initialize indices
    shmem_i32[col] = i00 + col;

    threadgroup_barrier(mem_flags::mem_threadgroup);

    for (int k = 2; k <= ntg.x; k *= 2) {
        for (int j = k / 2; j > 0; j /= 2) {
            int ixj = col ^ j;
            if (ixj > col) {
                if ((col & k) == 0) {
                    if (shmem_i32[col] >= args.ne00 ||
                       (shmem_i32[ixj] <  args.ne00 && (order == GGML_SORT_ORDER_ASC ?
                            src0_row[shmem_i32[col]] > src0_row[shmem_i32[ixj]] :
                            src0_row[shmem_i32[col]] < src0_row[shmem_i32[ixj]]))
                    ) {
                        SWAP(shmem_i32[col], shmem_i32[ixj]);
                    }
                } else {
                    if (shmem_i32[ixj] >= args.ne00 ||
                       (shmem_i32[col] <  args.ne00 && (order == GGML_SORT_ORDER_ASC ?
                            src0_row[shmem_i32[col]] < src0_row[shmem_i32[ixj]] :
                            src0_row[shmem_i32[col]] > src0_row[shmem_i32[ixj]]))
                    ) {
                        SWAP(shmem_i32[col], shmem_i32[ixj]);
                    }
                }
            }

            threadgroup_barrier(mem_flags::mem_threadgroup);
        }
    }

    const int64_t i0 = ib*args.top_k;

    // copy the result to dst without the padding
    if (i0 + col < args.ne0 && col < args.top_k) {
        dst += i0 + args.ne0*i01 + args.ne0*args.ne1*i02 + args.ne0*args.ne1*args.ne2*i03;

        dst[col] = shmem_i32[col];
    }
}

template [[host_name("kernel_argsort_f32_i32_asc")]]  kernel argsort_t kernel_argsort_f32_i32<GGML_SORT_ORDER_ASC>;
template [[host_name("kernel_argsort_f32_i32_desc")]] kernel argsort_t kernel_argsort_f32_i32<GGML_SORT_ORDER_DESC>;

typedef void (argsort_merge_t)(
        constant   ggml_metal_kargs_argsort_merge & args,
        device const char    * src0,
        device const int32_t * tmp,
        device       int32_t * dst,
        uint3   tgpig[[threadgroup_position_in_grid]],
        ushort3 tpitg[[thread_position_in_threadgroup]],
        ushort3   ntg[[threads_per_threadgroup]]);

template<ggml_sort_order order>
kernel void kernel_argsort_merge_f32_i32(
        constant   ggml_metal_kargs_argsort_merge & args,
        device const char    * src0,
        device const int32_t * tmp,
        device       int32_t * dst,
        uint3   tgpig[[threadgroup_position_in_grid]],
        ushort3 tpitg[[thread_position_in_threadgroup]],
        ushort3   ntg[[threads_per_threadgroup]]) {

    const int im  = tgpig[0] / args.ne01;
    const int i01 = tgpig[0] % args.ne01;
    const int i02 = tgpig[1];
    const int i03 = tgpig[2];

    const int start = im * (2 * args.len);

    const int len0 = MIN(args.len, MAX(0, args.ne0 - (int)(start)));
    const int len1 = MIN(args.len, MAX(0, args.ne0 - (int)(start + args.len)));

    const int total = len0 + len1;

    device const int32_t * tmp0 = tmp + start
        + i01*args.ne0
        + i02*args.ne0*args.ne01
        + i03*args.ne0*args.ne01*args.ne02;

    device const int32_t * tmp1 = tmp0 + args.len;

    dst += start
        + i01*args.top_k
        + i02*args.top_k*args.ne01
        + i03*args.top_k*args.ne01*args.ne02;

    device const float * src0_row = (device const float *)(src0
        + args.nb01*i01
        + args.nb02*i02
        + args.nb03*i03);

    if (total == 0) {
        return;
    }

    const int chunk = (total + ntg.x - 1) / ntg.x;

    const int k0 = tpitg.x * chunk;
    const int k1 = MIN(MIN(k0 + chunk, total), args.top_k);

    if (k0 >= args.top_k) {
        return;
    }

    if (k0 >= total) {
        return;
    }

    int low  = k0 > len1 ? k0 - len1 : 0;
    int high = MIN(k0, len0);

    // binary-search partition (i, j) such that i + j = k
    while (low < high) {
        const int mid = (low + high) >> 1;

        const int32_t idx0 = tmp0[mid];
        const int32_t idx1 = tmp1[k0 - mid - 1];

        const float val0 = src0_row[idx0];
        const float val1 = src0_row[idx1];

        bool take_left;
        if (order == GGML_SORT_ORDER_ASC) {
            take_left = (val0 <= val1);
        } else {
            take_left = (val0 >= val1);
        }

        if (take_left) {
            low = mid + 1;
        } else {
            high = mid;
        }
    }

    int i = low;
    int j = k0 - i;

    // keep the merge fronts into registers
    int32_t idx0 = 0;
    float   val0 = 0.0f;
    if (i < len0) {
        idx0 = tmp0[i];
        val0 = src0_row[idx0];
    }

    int32_t idx1 = 0;
    float   val1 = 0.0f;
    if (j < len1) {
        idx1 = tmp1[j];
        val1 = src0_row[idx1];
    }

    for (int k = k0; k < k1; ++k) {
        int32_t out_idx;

        if (i >= len0) {
            while (k < k1) {
                dst[k++] = tmp1[j++];
            }
            break;
        } else if (j >= len1) {
            while (k < k1) {
                dst[k++] = tmp0[i++];
            }
            break;
        } else {
            bool take_left;

            if (order == GGML_SORT_ORDER_ASC) {
                take_left = (val0 <= val1);
            } else {
                take_left = (val0 >= val1);
            }

            if (take_left) {
                out_idx = idx0;
                ++i;
                if (i < len0) {
                    idx0 = tmp0[i];
                    val0 = src0_row[idx0];
                }
            } else {
                out_idx = idx1;
                ++j;
                if (j < len1) {
                    idx1 = tmp1[j];
                    val1 = src0_row[idx1];
                }
            }
        }

        dst[k] = out_idx;
    }
}

template [[host_name("kernel_argsort_merge_f32_i32_asc")]]  kernel argsort_merge_t kernel_argsort_merge_f32_i32<GGML_SORT_ORDER_ASC>;
template [[host_name("kernel_argsort_merge_f32_i32_desc")]] kernel argsort_merge_t kernel_argsort_merge_f32_i32<GGML_SORT_ORDER_DESC>;

static inline uint ggml_top_k_f2ui(float x) {
    uint y = as_type<uint>(x);
    if ((y & 0x80000000u) != 0u) {
        y ^= 0xFFFFFFFFu; // negative floats: flip all bits
    } else {
        y |= 0x80000000u; // positive floats: set the sign bit
    }
    return y;
}

kernel void kernel_top_k_f32_i32(
        constant   ggml_metal_kargs_top_k & args,
        device   const char * src0,
        device      int32_t * dst,
        threadgroup atomic_uint * histo     [[threadgroup(0)]],
        threadgroup        uint * sh_bucket [[threadgroup(1)]],
        threadgroup        uint * sh_above  [[threadgroup(2)]],
        uint3   tgpig[[threadgroup_position_in_grid]],
        ushort3 tpitg[[thread_position_in_threadgroup]],
        ushort3   ntg[[threads_per_threadgroup]]) {

    const uint ncols = args.ne00;
    const uint top_k = args.top_k;
    const uint i01   = tgpig[0];
    const uint i02   = tgpig[1];
    const uint i03   = tgpig[2];

    device const float * src0_row = (device const float *) (src0 + args.nb01*i01 + args.nb02*i02 + args.nb03*i03);

    device int32_t * dst_row = dst + top_k*(i01 + args.ne01*i02 + args.ne01*args.ne02*i03);

    const uint tid = tpitg.x;
    const uint ntg_x = ntg.x;

    uint prefix  = 0;     // fixed high bits of the threshold key
    uint desired = top_k; // count still needed from the candidate range

    for (int shift = 24; shift >= 0; shift -= 8) {
        for (uint i = tid; i < 256; i += ntg_x) {
            atomic_store_explicit(&histo[i], 0u, memory_order_relaxed);
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);

        const uint hi_mask   = (shift + 8 >= 32) ? 0u : (0xFFFFFFFFu << uint(shift + 8));
        const uint prefix_hi = prefix & hi_mask;

        for (uint i = tid; i < ncols; i += ntg_x) {
            const uint key = ggml_top_k_f2ui(src0_row[i]);
            if ((key & hi_mask) == prefix_hi) {
                atomic_fetch_add_explicit(&histo[(key >> uint(shift)) & 0xFFu], 1u, memory_order_relaxed);
            }
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);

        // top-down scan for the bucket holding the k-th value: each lane of the first
        // simdgroup sums 8 bins, the lane whose range reaches desired scans its own bins
        if (tid < 32) {
            const uint top = 255 - 8*tid;

            uint c[8];
            uint sum = 0;
            for (uint j = 0; j < 8; ++j) {
                c[j] = atomic_load_explicit(&histo[top - j], memory_order_relaxed);
                sum += c[j];
            }
            uint acc = simd_prefix_exclusive_sum(sum);

            const simd_vote::vote_t hit = simd_vote::vote_t(simd_ballot(acc + sum >= desired));
            if (tid == (uint) ctz(hit)) {
                uint b = top;
                for (uint j = 0; j < 8; ++j) {
                    if (acc + c[j] >= desired) {
                        b = top - j;
                        break;
                    }
                    acc += c[j];
                }
                *sh_bucket = b;
                *sh_above  = acc;
            }
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);

        prefix  |= *sh_bucket << uint(shift);
        desired -= *sh_above;

        // ensure every thread has consumed sh_bucket/sh_above before the next pass
        threadgroup_barrier(mem_flags::mem_threadgroup);
    }

    // deterministic compaction: rank the kept elements by column order, so the
    // result does not depend on the thread scheduling
    const uint threshold = prefix;

    // each warp scans a contiguous chunk of the row, and the lanes of the warp
    // interleave within the chunk with stride 32 to keep the accesses coalesced
    const uint lane  = tid & 31u;
    const uint wg    = tid >> 5u;
    const uint nw    = ntg_x >> 5u;
    const uint wlo   = wg*((ncols + nw - 1) / nw);
    const uint whi   = MIN(wlo + (ncols + nw - 1) / nw, ncols);
    const uint wlen  = wlo < whi ? whi - wlo : 0;
    const uint nstep = (wlen + 31) >> 5;

    uint ca = 0; // elements above the threshold in this lane's substream
    uint ct = 0; // elements tied with the threshold in this lane's substream
    for (uint i = wlo + lane; i < whi; i += 32u) {
        const uint key = ggml_top_k_f2ui(src0_row[i]);
        ca += (key >  threshold) ? 1u : 0u;
        ct += (key == threshold) ? 1u : 0u;
    }

    // per-warp totals into the now unused histogram, so that the first warp can
    // compute the exclusive base of each warp with a scan across its lanes
    const uint wca = simd_sum(ca);
    const uint wct = simd_sum(ct);
    if (lane == 0) {
        atomic_store_explicit(&histo[wg],      wca, memory_order_relaxed);
        atomic_store_explicit(&histo[32 + wg], wct, memory_order_relaxed);
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);

    if (tid < 32) {
        const bool valid = tid < nw;
        const uint sa = valid ? atomic_load_explicit(&histo[tid],      memory_order_relaxed) : 0u;
        const uint st = valid ? atomic_load_explicit(&histo[32 + tid], memory_order_relaxed) : 0u;
        const uint ea = simd_prefix_exclusive_sum(sa);
        const uint et = simd_prefix_exclusive_sum(st);
        if (valid) {
            atomic_store_explicit(&histo[tid],      ea, memory_order_relaxed);
            atomic_store_explicit(&histo[32 + tid], et, memory_order_relaxed);
        }
        const uint ta = simd_sum(sa);
        const uint tt = simd_sum(st);
        if (tid == 0) {
            *sh_bucket = ta; // total above the threshold
            *sh_above  = tt; // total tied with the threshold
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);

    const uint above_total = *sh_bucket;
    const uint tie_total   = *sh_above;
    const uint base_wa = atomic_load_explicit(&histo[wg],      memory_order_relaxed);
    const uint base_wt = above_total + atomic_load_explicit(&histo[32 + wg], memory_order_relaxed);

    // the lanes write their kept elements at lane-major ranks, which does not
    // depend on the thread scheduling. with more tied candidates than remaining
    // slots, the ties are instead ranked in column order with a per-step
    // cross-lane scan, so that the lowest tied indices are the ones kept
    const uint excl_a = simd_prefix_exclusive_sum(ca);
    const uint excl_t = simd_prefix_exclusive_sum(ct);

    if (tie_total <= top_k - above_total) {
        uint na = 0;
        uint nt = 0;
        for (uint i = wlo + lane; i < whi; i += 32u) {
            const uint key = ggml_top_k_f2ui(src0_row[i]);
            if (key > threshold) {
                dst_row[base_wa + excl_a + na] = (int32_t) i;
                ++na;
            } else if (key == threshold) {
                dst_row[base_wt + excl_t + nt] = (int32_t) i;
                ++nt;
            }
        }
    } else {
        uint na = 0;
        for (uint i = wlo + lane; i < whi; i += 32u) {
            if (ggml_top_k_f2ui(src0_row[i]) > threshold) {
                dst_row[base_wa + excl_a + na] = (int32_t) i;
                ++na;
            }
        }

        uint tt = 0; // tied elements in the earlier steps of this warp
        for (uint s = 0; s < nstep; ++s) {
            const uint i   = wlo + 32u*s + lane;
            const bool ok  = i < whi;
            const bool t   = ok && ggml_top_k_f2ui(src0_row[i]) == threshold;
            const uint pos = base_wt + tt + simd_prefix_exclusive_sum((uint) t);
            if (t && pos < top_k) {
                dst_row[pos] = (int32_t) i;
            }
            tt += simd_sum((uint) t);
        }
    }
}

// ---- q4 local addition 0008 (third_party/ggml/VENDORED.txt) --------------------
// kernel_top_k_f32_i32 on one row of many columns, over all the cores of the GPU. The
// stock kernel is one threadgroup, so its 6 passes over the row run on one core. Here
// the row is cut into the chunks of the stock kernel (one per warp of its threadgroup),
// a chunk is a threadgroup, and a pass is a dispatch:
//   4 x kernel_top_k_mt_hist_f32     the radix-8 histogram of each chunk; a pass first
//                                    sums the chunk histograms of the pass before it and
//                                    scans them for the bucket of the k-th value
//   kernel_top_k_mt_count_f32        the threshold key; the elements above it and tied
//                                    with it in each chunk
//   kernel_top_k_mt_write_f32_i32    the indices, at the ranks the stock kernel gives them
// Integer work only: the result is the stock kernel's, index for index.
//
// scratch (uint): H[4][n_tg][256] the chunk histograms of the passes, S[5][2] the key
// prefix and the count still needed after each scan, C[n_tg][2] the elements above the
// threshold and tied with it in each chunk

// sum the chunk histograms of a pass into histo and scan it top-down for the bucket
// holding the desired-th value (the scan of kernel_top_k_f32_i32); sets *sh_bucket and
// *sh_above, visible after the barrier this ends with
static inline void ggml_top_k_mt_scan(
        device const uint * H,
        uint n_tg,
        uint desired,
        uint tid,
        uint ntg_x,
        threadgroup atomic_uint * histo,
        threadgroup        uint * sh_bucket,
        threadgroup        uint * sh_above) {
    for (uint i = tid; i < 256; i += ntg_x) {
        uint s = 0;
        for (uint g = 0; g < n_tg; ++g) {
            s += H[g*256 + i];
        }
        atomic_store_explicit(&histo[i], s, memory_order_relaxed);
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);

    if (tid < 32) {
        const uint top = 255 - 8*tid;

        uint c[8];
        uint sum = 0;
        for (uint j = 0; j < 8; ++j) {
            c[j] = atomic_load_explicit(&histo[top - j], memory_order_relaxed);
            sum += c[j];
        }
        uint acc = simd_prefix_exclusive_sum(sum);

        const simd_vote::vote_t hit = simd_vote::vote_t(simd_ballot(acc + sum >= desired));
        if (tid == (uint) ctz(hit)) {
            uint b = top;
            for (uint j = 0; j < 8; ++j) {
                if (acc + c[j] >= desired) {
                    b = top - j;
                    break;
                }
                acc += c[j];
            }
            *sh_bucket = b;
            *sh_above  = acc;
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);
}

kernel void kernel_top_k_mt_hist_f32(
        constant ggml_metal_kargs_top_k_mt & args,
        device const float * src0,
        device        uint * scratch,
        threadgroup atomic_uint * histo     [[threadgroup(0)]],
        threadgroup        uint * sh_bucket [[threadgroup(1)]],
        threadgroup        uint * sh_above  [[threadgroup(2)]],
        uint3   tgpig[[threadgroup_position_in_grid]],
        ushort3 tpitg[[thread_position_in_threadgroup]],
        ushort3   ntg[[threads_per_threadgroup]]) {
    const uint ncols = args.ne00;
    const uint n_tg  = args.n_tg;
    const uint pass  = args.pass;
    const uint tg    = tgpig.x;
    const uint tid   = tpitg.x;
    const uint ntg_x = ntg.x;

    device uint * H = scratch;
    device uint * S = scratch + 4*n_tg*256;

    const uint shift = 24 - 8*pass;

    uint prefix  = 0;          // fixed high bits of the threshold key
    uint desired = args.top_k; // count still needed from the candidate range

    if (pass > 0) {
        if (pass > 1) {
            prefix  = S[2*(pass - 1) + 0];
            desired = S[2*(pass - 1) + 1];
        }

        ggml_top_k_mt_scan(H + (pass - 1)*n_tg*256, n_tg, desired, tid, ntg_x, histo, sh_bucket, sh_above);

        prefix  |= *sh_bucket << (shift + 8);
        desired -= *sh_above;

        if (tg == 0 && tid == 0) {
            S[2*pass + 0] = prefix;
            S[2*pass + 1] = desired;
        }

        // every thread has consumed the scan before histo is used again
        threadgroup_barrier(mem_flags::mem_threadgroup);
    }

    for (uint i = tid; i < 256; i += ntg_x) {
        atomic_store_explicit(&histo[i], 0u, memory_order_relaxed);
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);

    const uint hi_mask   = (shift + 8 >= 32) ? 0u : (0xFFFFFFFFu << (shift + 8));
    const uint prefix_hi = prefix & hi_mask;

    const uint lo = tg*args.cs;
    const uint hi = MIN(lo + args.cs, ncols);

    for (uint i = lo + tid; i < hi; i += ntg_x) {
        const uint key = ggml_top_k_f2ui(src0[i]);
        if ((key & hi_mask) == prefix_hi) {
            atomic_fetch_add_explicit(&histo[(key >> shift) & 0xFFu], 1u, memory_order_relaxed);
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);

    for (uint i = tid; i < 256; i += ntg_x) {
        H[(pass*n_tg + tg)*256 + i] = atomic_load_explicit(&histo[i], memory_order_relaxed);
    }
}

kernel void kernel_top_k_mt_count_f32(
        constant ggml_metal_kargs_top_k_mt & args,
        device const float * src0,
        device        uint * scratch,
        threadgroup atomic_uint * histo     [[threadgroup(0)]],
        threadgroup        uint * sh_bucket [[threadgroup(1)]],
        threadgroup        uint * sh_above  [[threadgroup(2)]],
        uint3   tgpig[[threadgroup_position_in_grid]],
        ushort3 tpitg[[thread_position_in_threadgroup]],
        ushort3   ntg[[threads_per_threadgroup]]) {
    const uint ncols = args.ne00;
    const uint n_tg  = args.n_tg;
    const uint tg    = tgpig.x;
    const uint tid   = tpitg.x;
    const uint ntg_x = ntg.x;

    device uint * H = scratch;
    device uint * S = scratch + 4*n_tg*256;
    device uint * C = S + 2*5;

    ggml_top_k_mt_scan(H + 3*n_tg*256, n_tg, S[2*3 + 1], tid, ntg_x, histo, sh_bucket, sh_above);

    const uint threshold = S[2*3 + 0] | *sh_bucket;

    if (tg == 0 && tid == 0) {
        S[2*4 + 0] = threshold;
        S[2*4 + 1] = S[2*3 + 1] - *sh_above;
    }

    // every thread has consumed the scan before histo is used again
    threadgroup_barrier(mem_flags::mem_threadgroup);

    if (tid < 2) {
        atomic_store_explicit(&histo[tid], 0u, memory_order_relaxed);
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);

    const uint lo = tg*args.cs;
    const uint hi = MIN(lo + args.cs, ncols);

    uint ca = 0; // elements above the threshold
    uint ct = 0; // elements tied with the threshold
    for (uint i = lo + tid; i < hi; i += ntg_x) {
        const uint key = ggml_top_k_f2ui(src0[i]);
        ca += (key >  threshold) ? 1u : 0u;
        ct += (key == threshold) ? 1u : 0u;
    }

    const uint wca = simd_sum(ca);
    const uint wct = simd_sum(ct);
    if ((tid & 31u) == 0) {
        atomic_fetch_add_explicit(&histo[0], wca, memory_order_relaxed);
        atomic_fetch_add_explicit(&histo[1], wct, memory_order_relaxed);
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);

    if (tid == 0) {
        C[2*tg + 0] = atomic_load_explicit(&histo[0], memory_order_relaxed);
        C[2*tg + 1] = atomic_load_explicit(&histo[1], memory_order_relaxed);
    }
}

// The stock kernel ranks the kept elements of a chunk lane-major: lane l of its warp
// takes the columns wlo + l + 32*s, s = 0, 1, .., in order. Here the steps s of a lane
// are split over the simdgroups of the threadgroup in contiguous runs, so a thread
// adds the kept elements of its lane in the simdgroups before it.
kernel void kernel_top_k_mt_write_f32_i32(
        constant ggml_metal_kargs_top_k_mt & args,
        device const float * src0,
        device const  uint * scratch,
        device     int32_t * dst,
        threadgroup uint * cnt [[threadgroup(0)]], // per thread: above, tied
        threadgroup uint * sgt [[threadgroup(1)]], // per simdgroup: tied
        threadgroup uint * sh  [[threadgroup(2)]], // the chunk's bases, the totals
        uint3   tgpig[[threadgroup_position_in_grid]],
        ushort3 tpitg[[thread_position_in_threadgroup]],
        ushort3   ntg[[threads_per_threadgroup]]) {
    const uint ncols = args.ne00;
    const uint top_k = args.top_k;
    const uint n_tg  = args.n_tg;
    const uint tg    = tgpig.x;
    const uint tid   = tpitg.x;
    const uint ntg_x = ntg.x;

    device const uint * S = scratch + 4*n_tg*256;
    device const uint * C = S + 2*5;

    const uint threshold = S[2*4 + 0];

    // the exclusive base of this chunk and the totals, with a scan across the lanes of
    // the first simdgroup (n_tg <= 32)
    if (tid < 32) {
        const bool valid = tid < n_tg;
        const uint sa = valid ? C[2*tid + 0] : 0u;
        const uint st = valid ? C[2*tid + 1] : 0u;
        const uint ea = simd_prefix_exclusive_sum(sa);
        const uint et = simd_prefix_exclusive_sum(st);
        const uint ta = simd_sum(sa);
        const uint tt = simd_sum(st);
        if (tid == tg) {
            sh[0] = ea;
            sh[1] = et;
        }
        if (tid == 0) {
            sh[2] = ta; // total above the threshold
            sh[3] = tt; // total tied with the threshold
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);

    const uint above_total = sh[2];
    const uint tie_total   = sh[3];
    const uint base_wa     = sh[0];
    const uint base_wt     = above_total + sh[1];

    const uint lane = tid & 31u;
    const uint sub  = tid >> 5u;
    const uint nsub = ntg_x >> 5u;

    const uint wlo   = tg*args.cs;
    const uint whi   = MIN(wlo + args.cs, ncols);
    const uint wlen  = wlo < whi ? whi - wlo : 0;
    const uint nstep = (wlen + 31) >> 5;
    const uint spt   = (nstep + nsub - 1)/nsub; // steps per thread
    const uint s0    = sub*spt;

    uint ca = 0; // elements above the threshold in this thread's steps
    uint ct = 0; // elements tied with the threshold in this thread's steps
    for (uint j = 0; j < spt; ++j) {
        const uint i = wlo + 32u*(s0 + j) + lane;
        if (i < whi) {
            const uint key = ggml_top_k_f2ui(src0[i]);
            ca += (key >  threshold) ? 1u : 0u;
            ct += (key == threshold) ? 1u : 0u;
        }
    }

    cnt[2*tid + 0] = ca;
    cnt[2*tid + 1] = ct;

    const uint sct = simd_sum(ct);
    if (lane == 0) {
        sgt[sub] = sct;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);

    uint la = 0; // this lane, the whole chunk
    uint lt = 0;
    uint pa = 0; // this lane, the simdgroups before this one
    uint pt = 0;
    uint tt = 0; // all lanes, the simdgroups before this one: the tied elements in the earlier steps
    for (uint s = 0; s < nsub; ++s) {
        const uint a = cnt[2*(32u*s + lane) + 0];
        const uint t = cnt[2*(32u*s + lane) + 1];
        la += a;
        lt += t;
        if (s < sub) {
            pa += a;
            pt += t;
            tt += sgt[s];
        }
    }

    const uint excl_a = simd_prefix_exclusive_sum(la);
    const uint excl_t = simd_prefix_exclusive_sum(lt);

    // as in the stock kernel: lane-major ranks, and with more tied candidates than
    // remaining slots the ties in column order, so that the lowest tied indices are kept
    if (tie_total <= top_k - above_total) {
        uint na = 0;
        uint nt = 0;
        for (uint j = 0; j < spt; ++j) {
            const uint i = wlo + 32u*(s0 + j) + lane;
            if (i < whi) {
                const uint key = ggml_top_k_f2ui(src0[i]);
                if (key > threshold) {
                    dst[base_wa + excl_a + pa + na] = (int32_t) i;
                    ++na;
                } else if (key == threshold) {
                    dst[base_wt + excl_t + pt + nt] = (int32_t) i;
                    ++nt;
                }
            }
        }
    } else {
        uint na = 0;
        for (uint j = 0; j < spt; ++j) {
            const uint i   = wlo + 32u*(s0 + j) + lane;
            const bool ok  = i < whi;
            const uint key = ok ? ggml_top_k_f2ui(src0[i]) : 0u;
            if (ok && key > threshold) {
                dst[base_wa + excl_a + pa + na] = (int32_t) i;
                ++na;
            }
            const bool t   = ok && key == threshold;
            const uint pos = base_wt + tt + simd_prefix_exclusive_sum((uint) t);
            if (t && pos < top_k) {
                dst[pos] = (int32_t) i;
            }
            tt += simd_sum((uint) t);
        }
    }
}
// ---- end of q4 local addition 0008 ------------------------------------------

// ---- q4 local addition 0011 (third_party/ggml/VENDORED.txt) --------------------
// TOP_K with k = 1 on one long row. The radix select of kernel_top_k_f32_i32 then gives
// the lowest column among those whose key is the largest, and that needs no histogram:
// two dispatches instead of the six of addition 0008, over the same chunks.
//   kernel_top_k_mt_max_f32    the largest key of each chunk and the lowest column with it
//   kernel_top_k_mt_pick_i32   the same over the chunks
// Integer work only (the keys of ggml_top_k_f2ui): the result is the stock kernel's.
//
// scratch (uint): C[n_tg][2], where addition 0008 keeps its counts: a chunk's key and column

kernel void kernel_top_k_mt_max_f32(
        constant ggml_metal_kargs_top_k_mt & args,
        device const float * src0,
        device        uint * scratch,
        threadgroup uint * wkey [[threadgroup(0)]],
        threadgroup uint * wcol [[threadgroup(1)]],
        uint3   tgpig[[threadgroup_position_in_grid]],
        ushort3 tpitg[[thread_position_in_threadgroup]],
        ushort3   ntg[[threads_per_threadgroup]]) {
    const uint ncols = args.ne00;
    const uint n_tg  = args.n_tg;
    const uint tg    = tgpig.x;
    const uint tid   = tpitg.x;
    const uint ntg_x = ntg.x;

    device uint * C = scratch + 4*n_tg*256 + 2*5;

    const uint lo = tg*args.cs;
    const uint hi = MIN(lo + args.cs, ncols);

    // 0xFFFFFFFF is no column: any column replaces it, whatever its key. the columns of a
    // thread ascend, so among equal keys it keeps the lowest
    uint key = 0u;
    uint col = 0xFFFFFFFFu;
    for (uint i = lo + tid; i < hi; i += ntg_x) {
        const uint k = ggml_top_k_f2ui(src0[i]);
        if (k > key || col == 0xFFFFFFFFu) {
            key = k;
            col = i;
        }
    }

    // over the warp, then over the warps of the threadgroup
    const uint wk = simd_max(key);
    const uint wc = simd_min(key == wk ? col : 0xFFFFFFFFu);
    if ((tid & 31u) == 0u) {
        wkey[tid >> 5u] = wk;
        wcol[tid >> 5u] = wc;
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);

    if (tid < 32) {
        uint k = 0u;
        uint c = 0xFFFFFFFFu;
        if (tid < (ntg_x >> 5u)) {
            k = wkey[tid];
            c = wcol[tid];
        }
        const uint gk = simd_max(k);
        const uint gc = simd_min(k == gk ? c : 0xFFFFFFFFu);
        if (tid == 0) {
            C[2*tg + 0] = gk;
            C[2*tg + 1] = gc;
        }
    }
}

// one threadgroup of 32 threads, a chunk a thread
kernel void kernel_top_k_mt_pick_i32(
        constant ggml_metal_kargs_top_k_mt & args,
        device const uint * scratch,
        device     int32_t * dst,
        ushort3 tpitg[[thread_position_in_threadgroup]]) {
    const uint n_tg = args.n_tg;
    const uint tid  = tpitg.x;

    device const uint * C = scratch + 4*n_tg*256 + 2*5;

    uint k = 0u;
    uint c = 0xFFFFFFFFu;
    if (tid < n_tg) {
        k = C[2*tid + 0];
        c = C[2*tid + 1];
    }
    const uint gk = simd_max(k);
    const uint gc = simd_min(k == gk ? c : 0xFFFFFFFFu);
    if (tid == 0) {
        dst[0] = (int32_t) gc;
    }
}
// ---- end of q4 local addition 0011 ------------------------------------------

// fused SOFT_MAX or sqrt(softplus) + top-k + GET_ROWS (+ optional norm/scale) for MoE routing.
// One SIMDgroup handles one token row; n_expert is limited to 1024 by the host.
kernel void kernel_topk_moe_f32(
        constant   ggml_metal_kargs_topk_moe & args,
        device const char * src0,
        device       float * weights,
        device      int32_t * ids,
        device const float * probs_bias,
        uint3   tgpig[[threadgroup_position_in_grid]],
        ushort  tiisg[[thread_index_in_simdgroup]]) {
    const int row = (int) tgpig.x;
    if (row >= args.ne01) {
        return;
    }

    const int n_expert   = FC_topk_moe_n_expert;
    const int top_k      = FC_topk_moe_top_k;
    const int lane       = (int) tiisg;
    const int n_per_lane = (n_expert + 31) / 32;

    device const float * logits_row = (device const float *) (src0 + row * args.nb01);
    device       float * weights_row = weights + row * top_k;
    device      int32_t * ids_row   = ids + row * (args.nb1_ids / sizeof(int32_t));

    float wt[32];
    float output_weights[32];
    FOR_UNROLL (int i = 0; i < 32; ++i) {
        wt[i]            = -INFINITY;
        output_weights[i] = 0.0f;
    }

    for (int i = lane; i < n_expert; i += 32) {
        const float v = logits_row[i];
        wt[i / 32] = isnan(v) ? -FLT_MAX : v;
    }

    if (FC_topk_moe_gating == 1) {
        FOR_UNROLL (int i = 0; i < n_per_lane; ++i) {
            const float v = wt[i];
            wt[i] = sqrt(v > 20.0f ? v : log(1.0f + exp(v)));
        }
    } else if (FC_topk_moe_gating == 2) {
        FOR_UNROLL (int i = 0; i < n_per_lane; ++i) {
            wt[i] = 1.0f / (1.0f + exp(-wt[i]));
        }
    } else {
        // softmax over the expert logits
        float max_val = -INFINITY;
        FOR_UNROLL (int i = 0; i < n_per_lane; ++i) {
            max_val = max(max_val, wt[i]);
        }
        max_val = simd_max(max_val);

        float sum_val = 0.0f;
        FOR_UNROLL (int i = 0; i < n_per_lane; ++i) {
            wt[i] = exp(wt[i] - max_val);
            sum_val += wt[i];
        }
        sum_val = simd_sum(sum_val);

        const float inv_sum = 1.0f / sum_val;
        FOR_UNROLL (int i = 0; i < n_per_lane; ++i) {
            wt[i] *= inv_sum;
        }
    }

    // the ranking keys add the selection bias, the output weights stay unbiased
    float sel[32];
    if (FC_topk_moe_pbias) {
        FOR_UNROLL (int i = 0; i < n_per_lane; ++i) {
            const int expert = lane + i * 32;
            sel[i] = expert < n_expert ? wt[i] + probs_bias[expert] : -INFINITY;
        }
    }

    float wt_sum = 0.0f;

    for (int k = 0; k < top_k; ++k) {
        float best_val  = -INFINITY;
        float best_key  = -INFINITY;
        int   best_expert = -1;

        FOR_UNROLL (int i = 0; i < n_per_lane; ++i) {
            const int   expert = lane + i * 32;
            const float key    = FC_topk_moe_pbias ? sel[i] : wt[i];
            if (expert < n_expert && (key > best_key || (key == best_key && expert < best_expert))) {
                best_val    = wt[i];
                best_key    = key;
                best_expert = expert;
            }
        }

        FOR_UNROLL (int mask = 16; mask > 0; mask >>= 1) {
            const float val    = simd_shuffle_xor(best_val, mask);
            const float key    = simd_shuffle_xor(best_key, mask);
            const int   expert = simd_shuffle_xor(best_expert, mask);
            if (key > best_key || (key == best_key && expert < best_expert)) {
                best_val    = val;
                best_key    = key;
                best_expert = expert;
            }
        }

        if ((best_expert & 31) == lane) {
            wt[best_expert / 32] = -INFINITY;
            if (FC_topk_moe_pbias) {
                sel[best_expert / 32] = -INFINITY;
            }
        }

        if ((k & 31) == lane) {
            output_weights[k / 32] = best_val;
        }

        if ((best_expert & 31) == lane) {
            ids_row[k] = best_expert;
            if (FC_topk_moe_with_norm) {
                wt_sum += best_val;
            }
        }
    }

    if (FC_topk_moe_with_norm) {
        wt_sum = simd_sum(wt_sum);
        wt_sum = max(wt_sum, args.clamp) + args.bias;
        const float inv = 1.0f / wt_sum;
        FOR_UNROLL (int i = 0; i < n_per_lane; ++i) {
            output_weights[i] *= inv;
        }
    }

    FOR_UNROLL (int i = 0; i < n_per_lane; ++i) {
        const int idx = i * 32 + lane;
        if (idx < top_k) {
            weights_row[idx] = output_weights[i] * args.scale;
        }
    }
}

// fused MoE expert weighting + reduction: weighted = sum(experts[e] * weights[e]).
// The host guarantees all tensors are contiguous F32.
kernel void kernel_moe_reduce_f32(
        constant   ggml_metal_kargs_moe_reduce & args,
        device const float * experts,
        device const float * weights,
        device       float * dst,
        uint3   tgpig[[threadgroup_position_in_grid]],
        ushort3 tpitg[[thread_position_in_threadgroup]],
        ushort3   ntg[[threads_per_threadgroup]]) {
    const int64_t token = tgpig.x;
    const int64_t col   = (int64_t) tgpig.y * ntg.x + tpitg.x;
    if (token >= args.ne02 || col >= args.ne00) {
        return;
    }

    const int n_expert_used = FC_moe_reduce_n_expert_used;

    const int64_t base = token * (int64_t) n_expert_used * args.ne00 + col;
    float sum = 0.0f;
    FOR_UNROLL (int e = 0; e < n_expert_used; ++e) {
        sum += experts[base + e * args.ne00] * weights[token * n_expert_used + e];
    }
    dst[token * args.ne00 + col] = sum;
}

// ---- q4 local addition 0010 (third_party/ggml/VENDORED.txt) --------------------
// The QSA selection of a query row in one kernel (GGML_METAL_FUSION_QSA_SELECT): what
// TOP_K, TOP_K_MASK and the index gather of sparse flash attention do in four dispatches
// (radix select; mask fill; mask scatter; a scan of the whole mask row). From the block
// scores of the row it writes the list that kernel_flash_attn_ext_vec_idx would read off
// the mask: the cells of the picked blocks and the extra cells whose `keep` value is
// finite, in ascending order, cut at n_kv_max and padded with -1. The mask is not written;
// the attention kernel reads `keep` at the listed cells, which is what the mask holds there.
//
// One threadgroup per row, integer work only:
//   1. the threshold key of the top_k-th score: the passes of kernel_top_k_f32_i32;
//   2. the picks: every key above the threshold, and the tied ones the stock kernel keeps
//      (all of them, or the lowest columns when there are more than slots left). A thread
//      owns a contiguous run of columns, so the rank of a tied column is a prefix sum;
//   3. a bitmap of the cells: a pick with a score above -inf sets the bits of its member
//      cells (kernel_top_k_mask's tests), and so do the extra cells;
//   4. the list: a thread owns a contiguous run of bitmap words, the population counts
//      (Hacker's Delight 5-1) give its first rank by a prefix sum, and it writes its set
//      bits in order, lowest first (x & (x - 1) turns off the rightmost 1-bit, 2-1).
//
// threadgroup memory: bits[n_words], histo[256], sh[2 + 2*32]

template <typename T>
kernel void kernel_qsa_select(
        constant ggml_metal_kargs_qsa_select & args,
        device const char * score,
        device const char * blocks,
        device const char * extra,
        device const char * keep,
        device       int  * idx,
        threadgroup atomic_uint * bits  [[threadgroup(0)]],
        threadgroup atomic_uint * histo [[threadgroup(1)]],
        threadgroup        uint * sh    [[threadgroup(2)]],
        uint3   tgpig[[threadgroup_position_in_grid]],
        ushort3 tpitg[[thread_position_in_threadgroup]],
        ushort3   ntg[[threads_per_threadgroup]]) {
    const uint tid  = tpitg.x;
    const uint nt   = ntg.x;
    const uint lane = tid & 31u;
    const uint sg   = tid >> 5u;
    const uint nsg  = nt >> 5u;

    const int i1 = tgpig.x;
    const int i2 = tgpig.y;
    const int i3 = tgpig.z;

    device const float * s  = (device const float *) (score + i1*args.nbs1 + i2*args.nbs2 + i3*args.nbs3);
    device const T     * kp = (device const T *) (keep + (i1 % args.m1)*args.nbm1 + (i2 % args.m2)*args.nbm2 + (i3 % args.m3)*args.nbm3);
    device       int   * pidx = idx + (((int64_t) i3*args.ne32 + i2)*args.ne31 + i1)*args.n_kv_max_padded;

    const uint ncols   = args.n_pool;
    const uint top_k   = args.top_k;
    const uint n_words = args.n_words;

    for (uint w = tid; w < n_words; w += nt) {
        atomic_store_explicit(&bits[w], 0u, memory_order_relaxed);
    }

    // 1. the threshold key, as kernel_top_k_f32_i32 finds it
    uint prefix  = 0;     // fixed high bits of the threshold key
    uint desired = top_k; // count still needed from the candidate range

    for (int shift = 24; shift >= 0; shift -= 8) {
        for (uint i = tid; i < 256; i += nt) {
            atomic_store_explicit(&histo[i], 0u, memory_order_relaxed);
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);

        const uint hi_mask   = (shift + 8 >= 32) ? 0u : (0xFFFFFFFFu << uint(shift + 8));
        const uint prefix_hi = prefix & hi_mask;

        for (uint i = tid; i < ncols; i += nt) {
            const uint key = ggml_top_k_f2ui(s[i]);
            if ((key & hi_mask) == prefix_hi) {
                atomic_fetch_add_explicit(&histo[(key >> uint(shift)) & 0xFFu], 1u, memory_order_relaxed);
            }
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);

        if (tid < 32) {
            const uint top = 255 - 8*tid;

            uint c[8];
            uint sum = 0;
            for (uint j = 0; j < 8; ++j) {
                c[j] = atomic_load_explicit(&histo[top - j], memory_order_relaxed);
                sum += c[j];
            }
            uint acc = simd_prefix_exclusive_sum(sum);

            const simd_vote::vote_t hit = simd_vote::vote_t(simd_ballot(acc + sum >= desired));
            if (tid == (uint) ctz(hit)) {
                uint b = top;
                for (uint j = 0; j < 8; ++j) {
                    if (acc + c[j] >= desired) {
                        b = top - j;
                        break;
                    }
                    acc += c[j];
                }
                sh[0] = b;
                sh[1] = acc;
            }
        }
        threadgroup_barrier(mem_flags::mem_threadgroup);

        prefix  |= sh[0] << uint(shift);
        desired -= sh[1];

        // every thread has read sh[0] and sh[1] before the next pass writes them
        threadgroup_barrier(mem_flags::mem_threadgroup);
    }

    const uint threshold = prefix;

    // 2. the columns of this thread: a contiguous run
    const uint per = (ncols + nt - 1)/nt;
    const uint c0  = min(tid*per, ncols);
    const uint c1  = min(c0 + per, ncols);

    uint ca = 0; // keys above the threshold in the run
    uint ct = 0; // keys tied with it
    for (uint i = c0; i < c1; ++i) {
        const uint key = ggml_top_k_f2ui(s[i]);
        ca += (key >  threshold) ? 1u : 0u;
        ct += (key == threshold) ? 1u : 0u;
    }

    {
        const uint sca = simd_sum(ca);
        const uint sct = simd_sum(ct);
        if (lane == 0) {
            sh[2 + sg]      = sca;
            sh[2 + 32 + sg] = sct;
        }
    }
    const uint ect = simd_prefix_exclusive_sum(ct); // tied keys of the lanes before this one
    threadgroup_barrier(mem_flags::mem_threadgroup);

    uint above_total = 0;
    uint tie_total   = 0;
    uint tie_rank    = ect; // tied keys in the columns before this thread's
    for (uint g = 0; g < nsg; ++g) {
        const uint t = sh[2 + 32 + g];
        above_total += sh[2 + g];
        tie_total   += t;
        tie_rank    += (g < sg) ? t : 0u;
    }

    // the stock kernel keeps every tied key when they fit, the lowest columns otherwise
    const uint slots    = top_k - above_total;
    const bool all_ties = tie_total <= slots;

    // 3. the cells of the live picks and the extra cells
    for (uint i = c0; i < c1; ++i) {
        const float v   = s[i];
        const uint  key = ggml_top_k_f2ui(v);

        bool kept = key > threshold;
        if (key == threshold) {
            kept = all_ties || tie_rank < slots;
            ++tie_rank;
        }

        if (!kept || i >= (uint) args.n_pick || !(v > -INFINITY)) {
            continue;
        }

        for (int k = 0; k < args.n_blk; ++k) {
            const int32_t c = *(device const int32_t *) (blocks + k*args.nbb0 + i*args.nbb1);
            if (c >= 0 && c < args.n_kv && isfinite((float) kp[c])) {
                atomic_fetch_or_explicit(&bits[c >> 5], 1u << uint(c & 31), memory_order_relaxed);
            }
        }
    }

    for (int j = tid; j < args.n_extra; j += nt) {
        const int32_t c = *(device const int32_t *) (extra + j*args.nbe0 + i1*args.nbe1 + i2*args.nbe2 + i3*args.nbe3);
        if (c >= 0 && c < args.n_kv && isfinite((float) kp[c])) {
            atomic_fetch_or_explicit(&bits[c >> 5], 1u << uint(c & 31), memory_order_relaxed);
        }
    }
    threadgroup_barrier(mem_flags::mem_threadgroup);

    // 4. the list: the set bits in ascending order
    const uint perw = (n_words + nt - 1)/nt;
    const uint w0   = min(tid*perw, n_words);
    const uint w1   = min(w0 + perw, n_words);

    uint cnt = 0;
    for (uint w = w0; w < w1; ++w) {
        cnt += popcount(atomic_load_explicit(&bits[w], memory_order_relaxed));
    }

    {
        const uint scnt = simd_sum(cnt);
        if (lane == 0) {
            sh[2 + sg] = scnt;
        }
    }
    const uint ecnt = simd_prefix_exclusive_sum(cnt);
    threadgroup_barrier(mem_flags::mem_threadgroup);

    uint total = 0;
    uint pos   = ecnt;
    for (uint g = 0; g < nsg; ++g) {
        const uint t = sh[2 + g];
        total += t;
        pos   += (g < sg) ? t : 0u;
    }

    // if the hint is violated, keep only the first n_kv_max entries (as the stock kernel)
    const uint n_max = args.n_kv_max;
    for (uint w = w0; w < w1 && pos < n_max; ++w) {
        uint x = atomic_load_explicit(&bits[w], memory_order_relaxed);
        while (x != 0u && pos < n_max) {
            pidx[pos] = (int) (w*32u + ctz(x));
            ++pos;
            x &= x - 1u;
        }
    }

    // pad the tail of the list with -1
    const uint count = min(total, n_max);
    for (uint i = count + tid; i < (uint) args.n_kv_max_padded; i += nt) {
        pidx[i] = -1;
    }
}

typedef decltype(kernel_qsa_select<half>)  kernel_qsa_select_h_t;
typedef decltype(kernel_qsa_select<float>) kernel_qsa_select_f_t;

template [[host_name("kernel_qsa_select_f16")]] kernel kernel_qsa_select_h_t kernel_qsa_select<half>;
template [[host_name("kernel_qsa_select_f32")]] kernel kernel_qsa_select_f_t kernel_qsa_select<float>;
// ---- end of q4 local addition 0010 ------------------------------------------
