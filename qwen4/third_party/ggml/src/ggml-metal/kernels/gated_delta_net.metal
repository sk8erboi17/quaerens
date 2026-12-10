#include "common.h"

constant short FC_gated_delta_net_ne20 [[function_constant(FC_GATED_DELTA_NET + 0)]];
constant short FC_gated_delta_net_ne30 [[function_constant(FC_GATED_DELTA_NET + 1)]];
constant short FC_gated_delta_net_K    [[function_constant(FC_GATED_DELTA_NET + 2)]];
constant bool  FC_gated_delta_net_rep  [[function_constant(FC_GATED_DELTA_NET + 3)]];

#if 1
template<short NSG>
kernel void kernel_gated_delta_net_impl(
        constant ggml_metal_kargs_gated_delta_net & args,
        device const char * q,
        device const char * k,
        device const char * v,
        device const char * g,
        device const char * b,
        device const char * s,
        device       char * dst,
        device       char * dst_fuse,
        device const char * pk,
        device const char * pv,
        device const char * pgb,
        device const char * n_rep,
        uint3 tgpig[[threadgroup_position_in_grid]],
        uint3 tpitg[[thread_position_in_threadgroup]],
        uint3   ntg[[threads_per_threadgroup]])  {
#define S_v FC_gated_delta_net_ne20
#define G   FC_gated_delta_net_ne30
#define K   FC_gated_delta_net_K

    const uint tx = tpitg.x;
    const uint ty = tpitg.y;

    const uint i23 = tgpig.z; // B (n_seqs)
    const uint i21 = tgpig.y; // H (head)
    const uint i20 = tgpig.x*NSG + ty; // row within S_v

    const uint i01 = i21 % args.ne01;
    const uint i11 = i21 % args.ne11;

    const float scale = 1.0f / sqrt((float)S_v);

    // input state layout [S_v, S_v, H, n_seqs] (s0 only): per-seq stride is H*D.
    // state is stored transposed: M[i20][is] = S[is][i20], so row i20 is contiguous
    const uint state_in_base = (i23*args.ne21 + i21)*S_v*S_v + i20*S_v;
    device const float * s_ptr = (device const float *) (s) + state_in_base;

    float ls[NSG];

    FOR_UNROLL (short j = 0; j < NSG; j++) {
        const short is = tx*NSG + j;
        ls[j] = s_ptr[is];
    }

    device float * dst_attn = (device float *) (dst) + (i23*args.ne22*args.ne21 + i21)*S_v + i20;

    device const float * q_ptr = (device const float *) (q + i23*args.nb03 + i01*args.nb01);
    device const float * k_ptr = (device const float *) (k + i23*args.nb13 + i11*args.nb11);
    device const float * v_ptr = (device const float *) (v + i23*args.nb23 + i21*args.nb21);

    device const float * b_ptr = (device const float *) (b) + (i23*args.ne22*args.ne21 + i21);
    device const float * g_ptr = (device const float *) (g) + (i23*args.ne22*args.ne21 + i21)*G;

    // snapshot slot mapping: slot 0 = most recent state, slot s = s tokens back.
    // When n_tokens < K, only slots 0..n_tokens-1 are written; older slots are caller-owned.

    // output state base offset: after attention scores
    const uint attn_size = args.ne22 * args.ne21 * S_v * args.ne23;
    // output state per-slot size: S_v * S_v * H * n_seqs
    const uint state_size_per_snap = S_v * S_v * args.ne21 * args.ne23;
    // per-(seq,head) offset within a slot
    const uint state_out_base = (i23*args.ne21 + i21)*S_v*S_v + i20*S_v;

    // when fused with the cache cpy, write the snapshots straight into the cache buffer using
    // the slot stride; otherwise append them after the attn scores (nb_out == 0)
    const bool fused = args.nb_out > 0;
    const device float * state_out = fused ? (device float *)dst_fuse : (device float *)dst + attn_size;
    const uint slot_stride = fused ? (uint)args.nb_out : state_size_per_snap;

    // replay: pending tokens to run before the new ones (see ggml_gated_delta_net_ext)
    if (FC_gated_delta_net_rep) {
        const int n_r = ((device const int32_t *) n_rep)[i23];

        device const char * pk_ptr  = pk  + i23*args.nb63 + i11*args.nb61;
        device const char * pv_ptr  = pv  + i23*args.nb73 + i21*args.nb71;
        device const char * pgb_ptr = pgb + i23*args.nb83 + i21*args.nb81;

        for (int t = 0; t < n_r; t++) {
            device const float * k_t = (device const float *) (pk_ptr  + t*args.nb62);
            device const float * g_t = (device const float *) (pgb_ptr + t*args.nb82);

            const float v_t    = ((device const float *) (pv_ptr + t*args.nb72))[i20];
            const float beta_t = *(device const float *) (pgb_ptr + (args.n_pend + t)*args.nb82);

            // same update as below, without the attention output
            float s_k = 0.0f;

            if (G == 1) {
                const float g_exp = exp(g_t[0]);

                FOR_UNROLL (short j = 0; j < NSG; j++) {
                    const short is = tx*NSG + j;
                    ls[j] *= g_exp;

                    s_k += ls[j]*k_t[is];
                }
            } else {
                // KDA
                FOR_UNROLL (short j = 0; j < NSG; j++) {
                    const short is = tx*NSG + j;
                    ls[j] *= exp(g_t[is]);

                    s_k += ls[j]*k_t[is];
                }
            }

            s_k = simd_sum(s_k);

            const float d = (v_t - s_k)*beta_t;

            FOR_UNROLL (short j = 0; j < NSG; j++) {
                const short is = tx*NSG + j;
                ls[j] += k_t[is]*d;
            }
        }

        if (args.keep) {
            device float * dst_state = (device float *)state_out + state_out_base;
            FOR_UNROLL (short j = 0; j < NSG; j++) {
                const short is = tx*NSG + j;
                dst_state[is] = ls[j];
            }
        }
    }

    for (short t = 0; t < args.ne22; t++) {
        float s_k = 0.0f;

        if (G == 1) {
            const float g_exp = exp(g_ptr[0]);

            FOR_UNROLL (short j = 0; j < NSG; j++) {
                const short is = tx*NSG + j;
                ls[j] *= g_exp;

                s_k += ls[j]*k_ptr[is];
            }
        } else {
            // KDA
            FOR_UNROLL (short j = 0; j < NSG; j++) {
                const short is = tx*NSG + j;
                ls[j] *= exp(g_ptr[is]);

                s_k += ls[j]*k_ptr[is];
            }
        }

        s_k = simd_sum(s_k);

        const float d = (v_ptr[i20] - s_k)*b_ptr[0];

        float y = 0.0f;

        FOR_UNROLL (short j = 0; j < NSG; j++) {
            const short is = tx*NSG + j;
            ls[j] += k_ptr[is]*d;

            y += ls[j]*q_ptr[is];
        }

        y = simd_sum(y);

        if (tx == 0) {
            dst_attn[t*args.ne21*S_v] = y*scale;
        }

        q_ptr += args.ns02;
        k_ptr += args.ns12;
        v_ptr += args.ns22;

        b_ptr += args.ne21;
        g_ptr += args.ne21*G;

        if (K > 1) {
            const int target_slot = (int)args.ne22 - 1 - (int)t;
            if (target_slot >= 0 && target_slot < (int)K) {
                device float * dst_state = (device float *)state_out + (uint)target_slot * slot_stride + state_out_base;
                FOR_UNROLL (short j = 0; j < NSG; j++) {
                    const short is = tx*NSG + j;
                    dst_state[is] = ls[j];
                }
            }
        }
    }

    // replay with keep: the state output is the state after the replay
    if (K == 1 && !(FC_gated_delta_net_rep && args.keep)) {
        device float * dst_state = (device float *)state_out + state_out_base;
        FOR_UNROLL (short j = 0; j < NSG; j++) {
            const short is = tx*NSG + j;
            dst_state[is] = ls[j];
        }
    }

#undef S_v
#undef G
#undef K
}

typedef decltype(kernel_gated_delta_net_impl<4>) kernel_gated_delta_net_t;

template [[host_name("kernel_gated_delta_net_f32_1")]] kernel kernel_gated_delta_net_t kernel_gated_delta_net_impl<1>;
template [[host_name("kernel_gated_delta_net_f32_2")]] kernel kernel_gated_delta_net_t kernel_gated_delta_net_impl<2>;
template [[host_name("kernel_gated_delta_net_f32_4")]] kernel kernel_gated_delta_net_t kernel_gated_delta_net_impl<4>;

#else
// a simplified version of the above
// no performance improvement, so keep the above version for now

template<typename T, short NSG>
kernel void kernel_gated_delta_net_impl(
        constant ggml_metal_kargs_gated_delta_net & args,
        device const char * q,
        device const char * k,
        device const char * v,
        device const char * g,
        device const char * b,
        device const char * s,
        device       char * dst,
        device       char * dst_fuse,
        uint3 tgpig[[threadgroup_position_in_grid]],
        uint3 tpitg[[thread_position_in_threadgroup]],
        uint3   ntg[[threads_per_threadgroup]])  {
#define S_v FC_gated_delta_net_ne20
#define G   FC_gated_delta_net_ne30

    const uint tx = tpitg.x;
    const uint ty = tpitg.y;

    const uint i23 = tgpig.z; // B
    const uint i21 = tgpig.y; // H
    const uint i20 = tgpig.x*NSG + ty;

    const uint i01 = i21 % args.ne01;
    const uint i11 = i21 % args.ne11;

    const float scale = 1.0f / sqrt((float)S_v);

    device const float * s_ptr = (device const float *) (s) + (i23*args.ne21 + i21)*S_v*S_v + i20;

    float lsf[NSG];

    FOR_UNROLL (short j = 0; j < NSG; j++) {
        const short is = tx*NSG + j;
        lsf[j] = s_ptr[is*S_v];
    }

    thread T * ls = (thread T *) (lsf);

    device float * dst_attn = (device float *) (dst) + (i23*args.ne22*args.ne21 + i21)*S_v + i20;

    device const float * q_ptr = (device const float *) (q + i23*args.nb03 + i01*args.nb01);
    device const float * k_ptr = (device const float *) (k + i23*args.nb13 + i11*args.nb11);
    device const float * v_ptr = (device const float *) (v + i23*args.nb23 + i21*args.nb21);

    device const float * b_ptr  = (device const float *) (b) + (i23*args.ne22*args.ne21 + i21);
    device const float * g_ptr  = (device const float *) (g) + (i23*args.ne22*args.ne21 + i21)*G;

    for (short t = 0; t < args.ne22; t++) {
        device const T * qt_ptr = (device const T *) (q_ptr);
        device const T * kt_ptr = (device const T *) (k_ptr);
        device const T * gt_ptr = (device const T *) (g_ptr);

        if (G == 1) {
            *ls *= exp(g_ptr[0]);
        } else {
            // KDA
            *ls *= exp(gt_ptr[tx]);
        }

        const float s_k = simd_sum(dot(*ls, kt_ptr[tx]));

        const float d = (v_ptr[i20] - s_k)*b_ptr[0];

        *ls += kt_ptr[tx]*d;

        const float y = simd_sum(dot(*ls, qt_ptr[tx]));

        if (tx == 0) {
            *dst_attn = y*scale;
        }

        q_ptr += args.ns02;
        k_ptr += args.ns12;
        v_ptr += args.ns22;

        b_ptr += args.ne21;
        g_ptr += args.ne21*G;

        dst_attn += args.ne21*S_v;
    }

    // when fused with the cache cpy, write the snapshots straight into the cache buffer using
    // the slot stride; otherwise append them after the attn scores (nb_out == 0)
    const bool fused = args.nb_out > 0;
    const device float * state_out = fused ? (device float *)dst_fuse : (device float *)dst + args.ne23*args.ne22*args.ne21*S_v;
    const uint slot_stride = fused ? (uint)args.nb_out : S_v*S_v;

    device float * dst_state  = (device float *)state_out + (i23*args.ne21 + i21)*slot_stride + i20;
    device T     * dstt_state = (device T     *) (dst_state);

    FOR_UNROLL (short j = 0; j < NSG; j++) {
        const short is = tx*NSG + j;
        dst_state[is*S_v] = lsf[j];
    }

#undef S_v
#undef G
}

typedef decltype(kernel_gated_delta_net_impl<float4, 4>) kernel_gated_delta_net_t;

template [[host_name("kernel_gated_delta_net_f32_1")]] kernel kernel_gated_delta_net_t kernel_gated_delta_net_impl<float,  1>;
template [[host_name("kernel_gated_delta_net_f32_2")]] kernel kernel_gated_delta_net_t kernel_gated_delta_net_impl<float2, 2>;
template [[host_name("kernel_gated_delta_net_f32_4")]] kernel kernel_gated_delta_net_t kernel_gated_delta_net_impl<float4, 4>;
#endif

// q4 local addition 0003: the gated delta-net step of one token, from the q/k
// norms to the gated output norm, in one kernel (GGML_METAL_FUSION_GDN_STEP).
// Each part repeats the arithmetic of the kernel that runs it unfused, with
// the same lanes in every reduction: kernel_rms_norm_fuse_impl<float4> (norm +
// scale, norm + mul; rows of 128 run on one simdgroup, one float4 per lane),
// kernel_bin_fuse_*_4 (add, mul), kernel_unary_impl (softplus and sigmoid,
// float4 where the unfused op has rows of 4n values, float for beta) and
// kernel_gated_delta_net_impl<4> (a row of the state per simdgroup, 4
// values per lane). Every op's result goes through threadgroup memory and a
// barrier, as it goes through device memory between the unfused kernels, so
// fast math cannot contract or reassociate across ops. Inside one op fast math
// still may: the stock norm kernels compile to x*(scale*args.scale) (norm +
// scale) and to (x*scale)*f0 (norm + mul), measured on their outputs, and the
// code below is written to give exactly those (tools/dispatch_bench check).
// One threadgroup per value head: 32 simdgroups, each running 4 rows of the
// recurrence in turn.

// ggml_metal_log1p (unary.metal), copied: kernels in other files cannot call it
template <typename T>
inline T gdn_step_log1p(T x) {
    const T y = x / (T(2.0f) + x);
    const T y2 = y * y;
    T p = T(1.0f / 13.0f);
    p = p * y2 + T(1.0f / 11.0f);
    p = p * y2 + T(1.0f / 9.0f);
    p = p * y2 + T(1.0f / 7.0f);
    p = p * y2 + T(1.0f / 5.0f);
    p = p * y2 + T(1.0f / 3.0f);
    p = p * y2 + T(1.0f);
    const T s = T(2.0f) * y * p;
    const T l = precise::log(T(1.0f) + x);
    const auto in_series = (x >= T(-0.5f)) & (x <= T(1.0f));
    const auto tiny = fabs(x) < T(2.5e-38f);
    const T r = select(l, s, in_series);
    return select(r, x, tiny);
}

template <short NSG>
kernel void kernel_gdn_step_impl(
        constant ggml_metal_kargs_gdn_step & args,
        device const char * q,      // [S_v, Hk]: the q heads of the conv output
        device const char * k,      // [S_v, Hk]
        device const char * v,      // [S_v, Hv]
        device const char * alpha,  // [Hv]
        device const char * dt,     // [Hv]
        device const char * a,      // [Hv]
        device const char * beta,   // [Hv], before its sigmoid
        device const char * s,      // [S_v, S_v, Hv] state in
        device       char * s_out,  // [S_v, S_v, Hv] state out (may be s)
        device const char * w,      // [S_v] output norm weight
        device const char * z,      // [S_v, Hv] output gate, before its sigmoid
        device       char * dst,    // [S_v, Hv]
        threadgroup  char * shmem [[threadgroup(0)]],
        uint3   tgpig[[threadgroup_position_in_grid]],
        ushort  sgitg[[simdgroup_index_in_threadgroup]],
        ushort  tiisg[[thread_index_in_simdgroup]]) {
#define S_v FC_gated_delta_net_ne20
    static_assert(NSG == 4, "rows of 128: one float4 per lane in the norms");
    constexpr short S = 32*NSG;

    const int h  = tgpig.x;          // value head (i21 in kernel_gated_delta_net_impl)
    const int hk = h % args.hk;      // its q and k head (i01, i11)

    threadgroup float4 * tq  = (threadgroup float4 *) shmem;   // q normed and scaled
    threadgroup float4 * tk  = tq + S/4;                       // k normed and scaled
    threadgroup float4 * tz  = tk + S/4;                       // sigmoid(z)
    threadgroup float4 * tw  = tz + S/4;                       // norm(o)*w
    threadgroup float4 * tg  = tw + S/4;                       // [0] alpha + dt, [1] softplus, [2] gate (4 heads)
    threadgroup float  * to  = (threadgroup float *) (tg + 4); // attention output of the head
    threadgroup float  * tb  = to + S;                         // [0] sigmoid(beta)

    // 1. the ops that read only kernel inputs
    if (sgitg < 2) {
        // RMS_NORM + SCALE (kernel_rms_norm_fuse_impl<float4, 2>, FC_norm_use_scale)
        const bool is_q = sgitg == 0;
        device const float4 * x = (device const float4 *) (is_q ? q + hk*args.nb_q1 : k + hk*args.nb_k1);

        float sumf = 0.0f;
        sumf += dot(x[tiisg], x[tiisg]);
        sumf = simd_sum(sumf);
        // the kernel's second stage: one simdgroup, so lane 0 holds the only partial
        sumf = simd_sum(tiisg == 0 ? sumf : 0.0f);

        const float mean  = sumf/args.ne00;
        const float scale = 1.0f/sqrt(mean + (is_q ? args.eps_q : args.eps_k));

        // the stock kernel's (x*scale)*args.scale compiles to x*(scale*args.scale) (the
        // product hoisted out of its loop): written so here (dispatch_bench check)
        (is_q ? tq : tk)[tiisg] = x[tiisg]*(scale*(is_q ? args.scale_q : args.scale_k));
    } else if (sgitg == 2) {
        if (tiisg == 0) {
            // ADD (kernel_bin_fuse _4), on the 4 heads around h
            tg[0] = ((device const float4 *) alpha)[h/4] + ((device const float4 *) dt)[h/4];
        }
    } else if (sgitg == 3) {
        if (tiisg == 0) {
            // UNARY sigmoid, float (beta has rows of one value)
            const float x = ((device const float *) beta)[h];
            tb[0] = 1 / (1 + exp(-x));
        }
    } else if (sgitg == 4) {
        // UNARY sigmoid, float4
        const float4 x = ((device const float4 *) (z + h*args.nb_z1))[tiisg];
        tz[tiisg] = 1 / (1 + exp(-x));
    }

    threadgroup_barrier(mem_flags::mem_threadgroup);

    if (sgitg == 2 && tiisg == 0) {
        // UNARY softplus, float4
        const float4 x = tg[0];
        tg[1] = select(gdn_step_log1p(precise::exp(x)), x, x > float4(20.0f));
    }

    threadgroup_barrier(mem_flags::mem_threadgroup);

    if (sgitg == 2 && tiisg == 0) {
        // MUL (kernel_bin_fuse _4): the gate
        tg[2] = tg[1] * ((device const float4 *) a)[h/4];
    }

    threadgroup_barrier(mem_flags::mem_threadgroup);

    // 2. the recurrence: kernel_gated_delta_net_impl<4> for G == 1, one
    //    token, no replay, one state snapshot; rows sgitg, sgitg + 32, ...
    {
        const uint tx = tiisg;

        const float scale = 1.0f / sqrt((float)S_v);

        threadgroup const float * q_ptr = (threadgroup const float *) tq;
        threadgroup const float * k_ptr = (threadgroup const float *) tk;
        device const float * v_ptr = (device const float *) (v + h*args.nb_v1);
        const float g    = ((threadgroup const float *) (tg + 2))[h % 4];
        const float b_h  = tb[0];

        FOR_UNROLL (short r = 0; r < NSG; r++) {
            const uint i20 = r*32 + sgitg;

            device const float * s_ptr = (device const float *) (s)     + (h*S_v + i20)*S_v;
            device       float * o_ptr = (device       float *) (s_out) + (h*S_v + i20)*S_v;

            float ls[NSG];

            FOR_UNROLL (short j = 0; j < NSG; j++) {
                const short is = tx*NSG + j;
                ls[j] = s_ptr[is];
            }

            float s_k = 0.0f;

            const float g_exp = exp(g);

            FOR_UNROLL (short j = 0; j < NSG; j++) {
                const short is = tx*NSG + j;
                ls[j] *= g_exp;

                s_k += ls[j]*k_ptr[is];
            }

            s_k = simd_sum(s_k);

            const float d = (v_ptr[i20] - s_k)*b_h;

            float y = 0.0f;

            FOR_UNROLL (short j = 0; j < NSG; j++) {
                const short is = tx*NSG + j;
                ls[j] += k_ptr[is]*d;

                y += ls[j]*q_ptr[is];
            }

            y = simd_sum(y);

            if (tx == 0) {
                to[i20] = y*scale;
            }

            FOR_UNROLL (short j = 0; j < NSG; j++) {
                const short is = tx*NSG + j;
                o_ptr[is] = ls[j];
            }
        }
    }

    threadgroup_barrier(mem_flags::mem_threadgroup);

    if (sgitg == 0) {
        // RMS_NORM + MUL (kernel_rms_norm_fuse_impl<float4, 2>)
        threadgroup const float4 * x = (threadgroup const float4 *) to;

        float sumf = 0.0f;
        sumf += dot(x[tiisg], x[tiisg]);
        sumf = simd_sum(sumf);
        sumf = simd_sum(tiisg == 0 ? sumf : 0.0f);

        const float mean  = sumf/args.ne00;
        const float scale = 1.0f/sqrt(mean + args.eps_o);

        // the stock kernel computes (x*scale)*f0; here fast math would compute (x*f0)*scale,
        // so the product by f0 comes after a barrier (dispatch_bench check)
        tw[tiisg] = x[tiisg]*scale;
    }

    threadgroup_barrier(mem_flags::mem_threadgroup);

    if (sgitg == 0) {
        // ... *f0 of the RMS_NORM + MUL kernel
        tw[tiisg] = tw[tiisg]*((device const float4 *) w)[tiisg];
    }

    threadgroup_barrier(mem_flags::mem_threadgroup);

    if (sgitg == 0) {
        // MUL (kernel_bin_fuse _4): the gated output
        ((device float4 *) dst)[h*(S/4) + tiisg] = tw[tiisg] * tz[tiisg];
    }
#undef S_v
}

typedef decltype(kernel_gdn_step_impl<4>) kernel_gdn_step_t;

template [[host_name("kernel_gdn_step_f32_4")]] kernel kernel_gdn_step_t kernel_gdn_step_impl<4>;
