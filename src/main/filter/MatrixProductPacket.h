#ifndef __MATRIX_PRODUCT_PACKET_H__
#define __MATRIX_PRODUCT_PACKET_H__
#include "Filter.h"
#include "AugmentedFractionalPacket.h"
#include "stats/averages.h"
#include "stats/probability.h"
#include "data/slice.h"
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <complex>
#include <cstddef>
#include <numbers>
#include <optional>
#include <span>
#include <string>
#include <unordered_map>
#include <vector>

using namespace std;
using namespace events;
using namespace stats;
using namespace slice;

namespace filter {
    constexpr size_t MATRIX_PRODUCT_DIM          = 16; // m x m unimodular matrices M_j in SL(16, R), m >= 4
    constexpr int MATRIX_PRODUCT_MATRICES_COUNT  = 7;  // n columns in Matrix Product Packet
    constexpr int MATRIX_PRODUCT_UNSOLVABLE      = -1;
    constexpr int MATRIX_PRODUCT_MORE_DATA       = 0;
    constexpr int MATRIX_PRODUCT_SOLVED          = 1;
    constexpr int MATRIX_PRODUCT_SYS_COLUMNS     = MATRIX_PRODUCT_MATRICES_COUNT; // n columns
    constexpr int MATRIX_PRODUCT_SYS_ROWS        = MATRIX_PRODUCT_SYS_COLUMNS + 1; // m_rows = n + 1
    constexpr int MATRIX_PRODUCT_SCALE_WINDOW    = 360; // Ns slow lookback window for scale s
    constexpr int MATRIX_PRODUCT_LOOKBACK_WINDOW = std::max(
        MATRIX_PRODUCT_SYS_ROWS * MATRIX_PRODUCT_SYS_COLUMNS + static_cast<int>(MIN_FILTER_BARS),
        MATRIX_PRODUCT_SCALE_WINDOW
    );
    constexpr double MATRIX_PRODUCT_R2_THRESHOLD = 0.95;

    static_assert(MATRIX_PRODUCT_DIM >= 4, "MATRIX_PRODUCT_DIM must be >= 4 to embed arbitrary SL(2, R) LCT matrices with exact z^T M z = z_0.");

    constexpr double mpt_abs(double v) noexcept {
        return v >= 0.0 ? v : -v;
    }

    constexpr double mpt_pow_uint(double base, size_t exp) noexcept {
        double result = 1.0;
        for (size_t i = 0; i < exp; ++i) {
            result *= base;
        }
        return result;
    }

    constexpr size_t mpt_binom(size_t n, size_t k) noexcept {
        if (k > n) {
            return 0;
        }
        if (k == 0 || k == n) {
            return 1;
        }
        size_t kk = k < (n - k) ? k : (n - k);
        size_t res = 1;
        for (size_t i = 1; i <= kk; ++i) {
            res = (res * (n - kk + i)) / i;
        }
        return res;
    }

    // Binomial vector parameters: Z = [C(m,0) a^m b^0, C(m,1) a^(m-1) b^1, ..., C(m,m) a^0 b^m], m = 16
    constexpr double MATRIX_PRODUCT_A  = 1.0;
    constexpr double MATRIX_PRODUCT_B  = 0.0625; // 1 / 16 = 2^-4
    constexpr double MATRIX_PRODUCT_Z0 = mpt_pow_uint(MATRIX_PRODUCT_A, MATRIX_PRODUCT_DIM);

    constexpr auto generate_matrix_product_z() noexcept {
        array<double, MATRIX_PRODUCT_DIM> z{};
        for (size_t k = 1; k <= MATRIX_PRODUCT_DIM; ++k) {
            z[k - 1] = static_cast<double>(mpt_binom(MATRIX_PRODUCT_DIM, k))
                     * mpt_pow_uint(MATRIX_PRODUCT_A, MATRIX_PRODUCT_DIM - k)
                     * mpt_pow_uint(MATRIX_PRODUCT_B, k);
        }
        return z;
    }

    inline constexpr array<double, MATRIX_PRODUCT_DIM> MATRIX_PRODUCT_Z = generate_matrix_product_z();

    // Guardrail 1 (Symplectic minor, skew-symmetric & null-cone avoidance) and Guardrail 2 (Spectral & Weyl passband)
    constexpr double MATRIX_PRODUCT_MIN_MINOR2         = 0.25;
    constexpr double MATRIX_PRODUCT_MIN_SYM_TO_SKEW_SQ = 1.50;
    constexpr double MATRIX_PRODUCT_MIN_ALIGN_COS      = 0.35;
    constexpr double MATRIX_PRODUCT_OMEGA_MIN          = 0.25;
    constexpr double MATRIX_PRODUCT_OMEGA_MAX          = 3.00;
    constexpr double MATRIX_PRODUCT_MIN_OMEGA_GAP      = 0.30;
    constexpr double MATRIX_PRODUCT_MIN_WEYL_SHIFT     = 0.10;

    struct MatrixMxM {
        array<array<double, MATRIX_PRODUCT_DIM>, MATRIX_PRODUCT_DIM> m;
    };
    using Matrix16x16 = MatrixMxM;

    /// Induced unimodular SL(2, R) canonical phase-space block \widehat{L}(M) = [alpha, beta; gamma, delta].
    struct CanonicalSL2Block {
        double alpha;
        double beta;
        double gamma;
        double delta;
    };

    constexpr MatrixMxM mpt_identity() noexcept {
        MatrixMxM I{};
        for (size_t i = 0; i < MATRIX_PRODUCT_DIM; ++i) {
            I.m[i][i] = 1.0;
        }
        return I;
    }

    constexpr MatrixMxM mpt_mul(const MatrixMxM & A, const MatrixMxM & B) noexcept {
        MatrixMxM C{};
        for (size_t i = 0; i < MATRIX_PRODUCT_DIM; ++i) {
            for (size_t j = 0; j < MATRIX_PRODUCT_DIM; ++j) {
                double sum = 0.0;
                for (size_t k = 0; k < MATRIX_PRODUCT_DIM; ++k) {
                    sum += A.m[i][k] * B.m[k][j];
                }
                C.m[i][j] = sum;
            }
        }
        return C;
    }

    /// Partial-pivoting LU determinant in O(m^3) for compile-time and runtime SL(m, R) unimodularity checks.
    constexpr double mpt_det(const MatrixMxM & M) noexcept {
        MatrixMxM A = M;
        double sign = 1.0;
        for (size_t k = 0; k < MATRIX_PRODUCT_DIM; ++k) {
            size_t piv = k;
            double best = mpt_abs(A.m[k][k]);
            for (size_t i = k + 1; i < MATRIX_PRODUCT_DIM; ++i) {
                const double cand = mpt_abs(A.m[i][k]);
                if (cand > best) {
                    best = cand;
                    piv = i;
                }
            }
            if (best == 0.0) {
                return 0.0;
            }
            if (piv != k) {
                const auto tmp = A.m[k];
                A.m[k] = A.m[piv];
                A.m[piv] = tmp;
                sign = -sign;
            }
            const double akk = A.m[k][k];
            for (size_t i = k + 1; i < MATRIX_PRODUCT_DIM; ++i) {
                const double factor = A.m[i][k] / akk;
                for (size_t j = k + 1; j < MATRIX_PRODUCT_DIM; ++j) {
                    A.m[i][j] -= factor * A.m[k][j];
                }
            }
        }
        double det = sign;
        for (size_t k = 0; k < MATRIX_PRODUCT_DIM; ++k) {
            det *= A.m[k][k];
        }
        return det;
    }

    /// Leading 2x2 symplectic minor \Delta_2(M) = M_{00} M_{11} - M_{01} M_{10}.
    constexpr double mpt_leading_minor2(const MatrixMxM & M) noexcept {
        return M.m[0][0] * M.m[1][1] - M.m[0][1] * M.m[1][0];
    }

    /// Induced unimodular SL(2, R) canonical block \widehat{L}(M) = \Delta_2(M)^{-1/2} M_{[0..1, 0..1]}.
    constexpr CanonicalSL2Block mpt_canonical_sl2(const MatrixMxM & M) noexcept {
        const double d2 = mpt_leading_minor2(M);
        if (d2 <= 0.0) {
            return {0.0, 0.0, 0.0, 0.0};
        }
        const double inv_rt = 1.0 / ce_sqrt(d2);
        return {
            M.m[0][0] * inv_rt,
            M.m[0][1] * inv_rt,
            M.m[1][0] * inv_rt,
            M.m[1][1] * inv_rt
        };
    }

    /// Compute c_{\beta_M} = 1 / \sqrt{2 \pi i \beta_M} using the principal branch of the complex square root for \beta_M != 0.
    constexpr complex<double> mpt_c_lct(double beta) noexcept {
        if (beta == 0.0) {
            return complex<double>(0.0, 0.0);
        }
        const double abs_b = mpt_abs(beta);
        const double sgn_b = beta >= 0.0 ? 1.0 : -1.0;
        const double denom = 2.0 * ce_sqrt(numbers::pi * abs_b);
        return complex<double>(1.0 / denom, -sgn_b / denom);
    }

    constexpr double mpt_quadratic_form(const MatrixMxM & M, const array<double, MATRIX_PRODUCT_DIM> & z) noexcept {
        double total = 0.0;
        for (size_t i = 0; i < MATRIX_PRODUCT_DIM; ++i) {
            double mz_i = 0.0;
            for (size_t j = 0; j < MATRIX_PRODUCT_DIM; ++j) {
                mz_i += M.m[i][j] * z[j];
            }
            total += z[i] * mz_i;
        }
        return total;
    }

    /// Heisenberg-Weyl phase-space displacement \xi_M = (z^T M z) / z_0 - 1.
    constexpr double mpt_weyl_shift(
        const MatrixMxM & M,
        const array<double, MATRIX_PRODUCT_DIM> & z = MATRIX_PRODUCT_Z,
        double z0 = MATRIX_PRODUCT_Z0
    ) noexcept {
        return (mpt_quadratic_form(M, z) / z0) - 1.0;
    }

    /// Exact closed-form unimodular embedding \iota : SL(2, R) -> SL(m, R) (m >= 4) satisfying:
    ///   1. det(\iota(L)) = a_L * d_L - b_L * c_L = 1,
    ///   2. \widehat{L}(\iota(L)) = L, and
    ///   3. z^T \iota(L) z = z_0  (\xi_{\iota(L)} = 0),
    /// proving that every Linear Canonical Transform \mathcal{L}_L is an exact subclass member \mathcal{M}_{(\iota(L), z)}.
    constexpr MatrixMxM mpt_embed_lct(
        double a_L,
        double b_L,
        double c_L,
        double d_L,
        const array<double, MATRIX_PRODUCT_DIM> & z = MATRIX_PRODUCT_Z,
        double z0 = MATRIX_PRODUCT_Z0
    ) noexcept {
        MatrixMxM M = mpt_identity();
        M.m[0][0] = a_L;
        M.m[0][1] = b_L;
        M.m[1][0] = c_L;
        M.m[1][1] = d_L;

        const double q_head = a_L * z[0] * z[0] + (b_L + c_L) * z[0] * z[1] + d_L * z[1] * z[1];
        double tail_diag_sum = 0.0;
        for (size_t k = 2; k < MATRIX_PRODUCT_DIM; ++k) {
            tail_diag_sum += z[k] * z[k];
        }
        const double denom = z[2] * z[3];
        if (mpt_abs(denom) > 0.0) {
            M.m[2][3] = (z0 - q_head - tail_diag_sum) / denom;
        }
        return M;
    }

    /// Guardrail 1: Require positive symplectic minor (\Delta_2 >= 0.25), symmetric dominance (||S||_F^2 >= 1.5 ||K_skew||_F^2),
    /// and null-cone avoidance (|cos(z, S z)| >= 0.35).
    constexpr bool mpt_passes_skew_guardrail(const MatrixMxM & M, const array<double, MATRIX_PRODUCT_DIM> & z) noexcept {
        if (mpt_leading_minor2(M) < MATRIX_PRODUCT_MIN_MINOR2) {
            return false;
        }

        double sym_sq = 0.0;
        double skew_sq = 0.0;
        double z_norm_sq = 0.0;
        double sz_norm_sq = 0.0;

        for (size_t i = 0; i < MATRIX_PRODUCT_DIM; ++i) {
            z_norm_sq += z[i] * z[i];
            double sz_i = 0.0;
            for (size_t j = 0; j < MATRIX_PRODUCT_DIM; ++j) {
                const double s_ij = 0.5 * (M.m[i][j] + M.m[j][i]);
                const double k_ij = 0.5 * (M.m[i][j] - M.m[j][i]);
                sym_sq += s_ij * s_ij;
                skew_sq += k_ij * k_ij;
                sz_i += s_ij * z[j];
            }
            sz_norm_sq += sz_i * sz_i;
        }

        if (z_norm_sq <= 0.0 || sz_norm_sq <= 0.0 || sym_sq < MATRIX_PRODUCT_MIN_SYM_TO_SKEW_SQ * skew_sq) {
            return false;
        }

        const double kappa = mpt_quadratic_form(M, z);
        const double denom = ce_sqrt(z_norm_sq * sz_norm_sq);
        if (denom <= 0.0) {
            return false;
        }
        return (mpt_abs(kappa) / denom) >= MATRIX_PRODUCT_MIN_ALIGN_COS;
    }

    /// Guardrail 2: Keep canonical frequency |\nu_j| = 1 / |\beta_{M_j}| inside [0.25, 3.0] with non-degenerate Weyl shift |\xi_{M_j}| >= 0.10.
    constexpr bool mpt_passes_regime_guardrail(double nu, double xi) noexcept {
        const double abs_nu = mpt_abs(nu);
        return abs_nu >= MATRIX_PRODUCT_OMEGA_MIN
            && abs_nu <= MATRIX_PRODUCT_OMEGA_MAX
            && mpt_abs(xi) >= MATRIX_PRODUCT_MIN_WEYL_SHIFT;
    }

    constexpr bool mpt_passes_guardrails(
        const MatrixMxM & M,
        const array<double, MATRIX_PRODUCT_DIM> & z = MATRIX_PRODUCT_Z,
        double z0 = MATRIX_PRODUCT_Z0
    ) noexcept {
        if (z0 == 0.0 || mpt_abs(mpt_det(M) - 1.0) > 1e-10) {
            return false;
        }
        if (!mpt_passes_skew_guardrail(M, z)) {
            return false;
        }
        const CanonicalSL2Block L = mpt_canonical_sl2(M);
        if (mpt_abs(L.beta) <= 1e-15) {
            return false;
        }
        const double nu = -1.0 / L.beta;
        const double xi = mpt_weyl_shift(M, z, z0);
        return mpt_passes_regime_guardrail(nu, xi);
    }

    struct IwasawaSLMParams {
        array<double, MATRIX_PRODUCT_DIM - 1> thetas;
        array<double, MATRIX_PRODUCT_DIM - 1> scales;
        array<double, MATRIX_PRODUCT_DIM - 1> super1;
        array<double, MATRIX_PRODUCT_DIM - 2> super2;
    };

    /// Construct unimodular M = K * A * N in SL(m, R) via chained Givens rotations K in SO(m),
    /// unimodular diagonal A = diag(s_0, ..., s_{m-2}, (prod s_i)^(-1)), and unit upper-triangular shear N.
    constexpr MatrixMxM mpt_from_iwasawa_slm(const IwasawaSLMParams & p) noexcept {
        MatrixMxM K = mpt_identity();
        for (size_t idx = 0; idx + 1 < MATRIX_PRODUCT_DIM; ++idx) {
            double s = 0.0, c = 0.0;
            ce_sincos(p.thetas[idx], s, c);
            for (size_t r = 0; r < MATRIX_PRODUCT_DIM; ++r) {
                const double k0 = K.m[r][idx];
                const double k1 = K.m[r][idx + 1];
                K.m[r][idx]     =  k0 * c - k1 * s;
                K.m[r][idx + 1] =  k0 * s + k1 * c;
            }
        }

        array<double, MATRIX_PRODUCT_DIM> s_all{};
        double prod_s = 1.0;
        for (size_t i = 0; i + 1 < MATRIX_PRODUCT_DIM; ++i) {
            s_all[i] = p.scales[i];
            prod_s *= p.scales[i];
        }
        s_all[MATRIX_PRODUCT_DIM - 1] = 1.0 / prod_s;

        MatrixMxM AN{};
        for (size_t i = 0; i < MATRIX_PRODUCT_DIM; ++i) {
            AN.m[i][i] = s_all[i];
            if (i + 1 < MATRIX_PRODUCT_DIM) {
                AN.m[i][i + 1] = s_all[i] * p.super1[i];
            }
            if (i + 2 < MATRIX_PRODUCT_DIM) {
                AN.m[i][i + 2] = s_all[i] * p.super2[i];
            }
        }
        return mpt_mul(K, AN);
    }

    inline constexpr array<IwasawaSLMParams, MATRIX_PRODUCT_MATRICES_COUNT> MATRIX_PRODUCT_IWASAWA_SPECS = {{
        // j = 0: nu_0 = +0.3994, xi_0 = -1.7760
        {
            {-0.36 * numbers::pi,  0.05 * numbers::pi, -0.04 * numbers::pi, 0.05 * numbers::pi, -0.04 * numbers::pi, 0.03 * numbers::pi, -0.03 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.015 * numbers::pi, 0.015 * numbers::pi, -0.01 * numbers::pi},
            {0.42, 3.20, 1.22, 1.08, 1.00, 0.96, 0.95, 0.95, 0.94, 0.94, 0.94, 0.94, 0.94, 0.94, 0.94},
            {-0.14, 0.12, -0.10, 0.09, -0.08, 0.07, -0.06, 0.05, -0.04, 0.03, -0.03, 0.02, -0.02, 0.01, -0.01},
            {0.06, 0.05, 0.04, 0.04, 0.03, 0.03, 0.02, 0.02, 0.01, 0.01, 0.01, 0.01, 0.005, 0.005}
        },
        // j = 1: nu_1 = -0.7530, xi_1 = -0.1374
        {
            { 0.31 * numbers::pi,  0.05 * numbers::pi, -0.04 * numbers::pi, 0.05 * numbers::pi, -0.04 * numbers::pi, 0.03 * numbers::pi, -0.03 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.015 * numbers::pi, 0.015 * numbers::pi, -0.01 * numbers::pi},
            {0.58, 1.40, 0.82, 0.90, 0.98, 1.01, 1.01, 1.01, 1.01, 1.01, 1.01, 1.01, 1.01, 1.01, 1.01},
            { 0.14, 0.12,  0.10, 0.09,  0.08, 0.07,  0.06, 0.05,  0.04, 0.03,  0.03, 0.02,  0.02, 0.01,  0.01},
            {0.06, 0.05, 0.04, 0.04, 0.03, 0.03, 0.02, 0.02, 0.01, 0.01, 0.01, 0.01, 0.005, 0.005}
        },
        // j = 2: nu_2 = +1.1572, xi_2 = +0.1554
        {
            {-0.26 * numbers::pi,  0.05 * numbers::pi, -0.04 * numbers::pi, 0.05 * numbers::pi, -0.04 * numbers::pi, 0.03 * numbers::pi, -0.03 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.015 * numbers::pi, 0.015 * numbers::pi, -0.01 * numbers::pi},
            {1.56, 1.78, 1.35, 1.12, 1.00, 0.94, 0.93, 0.93, 0.93, 0.92, 0.92, 0.92, 0.92, 0.92, 0.92},
            {-0.14, 0.12, -0.10, 0.09, -0.08, 0.07, -0.06, 0.05, -0.04, 0.03, -0.03, 0.02, -0.02, 0.01, -0.01},
            {0.06, 0.05, 0.04, 0.04, 0.03, 0.03, 0.02, 0.02, 0.01, 0.01, 0.01, 0.01, 0.005, 0.005}
        },
        // j = 3: nu_3 = -1.498, xi_3 = -0.19
        {
            { 0.21 * numbers::pi,  0.05 * numbers::pi, -0.04 * numbers::pi, 0.05 * numbers::pi, -0.04 * numbers::pi, 0.03 * numbers::pi, -0.03 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.015 * numbers::pi, 0.015 * numbers::pi, -0.01 * numbers::pi},
            {0.88, 0.68, 0.68, 0.85, 0.96, 1.02, 1.02, 1.03, 1.03, 1.03, 1.03, 1.03, 1.03, 1.03, 1.03},
            { 0.14, 0.12,  0.10, 0.09,  0.08, 0.07,  0.06, 0.05,  0.04, 0.03,  0.03, 0.02,  0.02, 0.01,  0.01},
            {0.06, 0.05, 0.04, 0.04, 0.03, 0.03, 0.02, 0.02, 0.01, 0.01, 0.01, 0.01, 0.005, 0.005}
        },
        // j = 4: nu_4 = +1.841, xi_4 = +1.13
        {
            {-0.18 * numbers::pi,  0.05 * numbers::pi, -0.04 * numbers::pi, 0.05 * numbers::pi, -0.04 * numbers::pi, 0.03 * numbers::pi, -0.03 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.015 * numbers::pi, 0.015 * numbers::pi, -0.01 * numbers::pi},
            {2.15, 1.04, 1.20, 1.06, 1.00, 0.94, 0.93, 0.93, 0.92, 0.92, 0.92, 0.92, 0.92, 0.92, 0.92},
            {-0.14, 0.12, -0.10, 0.09, -0.08, 0.07, -0.06, 0.05, -0.04, 0.03, -0.03, 0.02, -0.02, 0.01, -0.01},
            {0.06, 0.05, 0.04, 0.04, 0.03, 0.03, 0.02, 0.02, 0.01, 0.01, 0.01, 0.01, 0.005, 0.005}
        },
        // j = 5: nu_5 = -2.164, xi_5 = +0.43
        {
            { 0.14 * numbers::pi,  0.05 * numbers::pi, -0.04 * numbers::pi, 0.05 * numbers::pi, -0.04 * numbers::pi, 0.03 * numbers::pi, -0.03 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.015 * numbers::pi, 0.015 * numbers::pi, -0.01 * numbers::pi},
            {1.58, 0.55, 0.76, 0.88, 0.96, 1.01, 1.02, 1.02, 1.02, 1.02, 1.03, 1.03, 1.03, 1.03, 1.03},
            { 0.14, 0.12,  0.10, 0.09,  0.08, 0.07,  0.06, 0.05,  0.04, 0.03,  0.03, 0.02,  0.02, 0.01,  0.01},
            {0.06, 0.05, 0.04, 0.04, 0.03, 0.03, 0.02, 0.02, 0.01, 0.01, 0.01, 0.01, 0.005, 0.005}
        },
        // j = 6: nu_6 = +2.644, xi_6 = +1.2301
        {
            {-0.075 * numbers::pi,  0.05 * numbers::pi, -0.04 * numbers::pi, 0.05 * numbers::pi, -0.04 * numbers::pi, 0.03 * numbers::pi, -0.03 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.015 * numbers::pi, 0.015 * numbers::pi, -0.01 * numbers::pi},
            {2.10, 0.62, 1.25, 1.08, 1.00, 0.92, 0.91, 0.91, 0.90, 0.90, 0.90, 0.90, 0.90, 0.90, 0.90},
            {-0.14, 0.12, -0.10, 0.09, -0.08, 0.07, -0.06, 0.05, -0.04, 0.03, -0.03, 0.02, -0.02, 0.01, -0.01},
            {0.06, 0.05, 0.04, 0.04, 0.03, 0.03, 0.02, 0.02, 0.01, 0.01, 0.01, 0.01, 0.005, 0.005}
        },
    }};

    constexpr auto generate_matrix_product_dictionary() noexcept {
        array<MatrixMxM, MATRIX_PRODUCT_MATRICES_COUNT> selected{};
        for (size_t col = 0; col < static_cast<size_t>(MATRIX_PRODUCT_MATRICES_COUNT); ++col) {
            selected[col] = mpt_from_iwasawa_slm(MATRIX_PRODUCT_IWASAWA_SPECS[col]);
        }
        return selected;
    }

    inline constexpr array<MatrixMxM, MATRIX_PRODUCT_MATRICES_COUNT> MATRIX_PRODUCT_MATRICES =
        generate_matrix_product_dictionary();

    constexpr auto generate_matrix_product_canonical_blocks() noexcept {
        array<CanonicalSL2Block, MATRIX_PRODUCT_MATRICES_COUNT> blocks{};
        for (size_t j = 0; j < static_cast<size_t>(MATRIX_PRODUCT_MATRICES_COUNT); ++j) {
            blocks[j] = mpt_canonical_sl2(MATRIX_PRODUCT_MATRICES[j]);
        }
        return blocks;
    }

    constexpr auto generate_matrix_product_kappas() noexcept {
        array<double, MATRIX_PRODUCT_MATRICES_COUNT> kappas{};
        for (size_t j = 0; j < static_cast<size_t>(MATRIX_PRODUCT_MATRICES_COUNT); ++j) {
            kappas[j] = mpt_quadratic_form(MATRIX_PRODUCT_MATRICES[j], MATRIX_PRODUCT_Z);
        }
        return kappas;
    }

    /// Canonical frequency scales \nu_j = -1 / \beta_{M_j}.
    constexpr auto generate_matrix_product_omegas() noexcept {
        array<double, MATRIX_PRODUCT_MATRICES_COUNT> omegas{};
        for (size_t j = 0; j < static_cast<size_t>(MATRIX_PRODUCT_MATRICES_COUNT); ++j) {
            const CanonicalSL2Block L = mpt_canonical_sl2(MATRIX_PRODUCT_MATRICES[j]);
            omegas[j] = -1.0 / L.beta;
        }
        return omegas;
    }

    constexpr auto generate_matrix_product_weyl_shifts() noexcept {
        array<double, MATRIX_PRODUCT_MATRICES_COUNT> shifts{};
        for (size_t j = 0; j < static_cast<size_t>(MATRIX_PRODUCT_MATRICES_COUNT); ++j) {
            shifts[j] = mpt_weyl_shift(MATRIX_PRODUCT_MATRICES[j], MATRIX_PRODUCT_Z, MATRIX_PRODUCT_Z0);
        }
        return shifts;
    }

    constexpr auto generate_matrix_product_c_prefactors() noexcept {
        array<complex<double>, MATRIX_PRODUCT_MATRICES_COUNT> prefs{};
        for (size_t j = 0; j < static_cast<size_t>(MATRIX_PRODUCT_MATRICES_COUNT); ++j) {
            const CanonicalSL2Block L = mpt_canonical_sl2(MATRIX_PRODUCT_MATRICES[j]);
            prefs[j] = mpt_c_lct(L.beta);
        }
        return prefs;
    }

    inline constexpr array<CanonicalSL2Block, MATRIX_PRODUCT_MATRICES_COUNT> MATRIX_PRODUCT_CANONICAL_BLOCKS =
        generate_matrix_product_canonical_blocks();
    inline constexpr array<double, MATRIX_PRODUCT_MATRICES_COUNT> MATRIX_PRODUCT_KAPPAS =
        generate_matrix_product_kappas();
    inline constexpr array<double, MATRIX_PRODUCT_MATRICES_COUNT> MATRIX_PRODUCT_OMEGAS =
        generate_matrix_product_omegas();
    inline constexpr array<double, MATRIX_PRODUCT_MATRICES_COUNT> MATRIX_PRODUCT_WEYL_SHIFTS =
        generate_matrix_product_weyl_shifts();
    inline constexpr array<complex<double>, MATRIX_PRODUCT_MATRICES_COUNT> MATRIX_PRODUCT_C_PREFACTORS =
        generate_matrix_product_c_prefactors();

    constexpr bool validate_matrix_product_dictionary() noexcept {
        if (MATRIX_PRODUCT_A == 0.0 || MATRIX_PRODUCT_B == 0.0 || MATRIX_PRODUCT_Z0 == 0.0 || mpt_abs(MATRIX_PRODUCT_A) == mpt_abs(MATRIX_PRODUCT_B)) {
            return false;
        }
        for (size_t j = 0; j < static_cast<size_t>(MATRIX_PRODUCT_MATRICES_COUNT); ++j) {
            if (!mpt_passes_guardrails(MATRIX_PRODUCT_MATRICES[j], MATRIX_PRODUCT_Z, MATRIX_PRODUCT_Z0)) {
                return false;
            }
            const CanonicalSL2Block L = MATRIX_PRODUCT_CANONICAL_BLOCKS[j];
            if (mpt_abs((L.alpha * L.delta - L.beta * L.gamma) - 1.0) > 1e-12) {
                return false;
            }
            const double expected_sign = (j % 2 == 0) ? 1.0 : -1.0;
            if (MATRIX_PRODUCT_OMEGAS[j] * expected_sign <= 0.0) {
                return false;
            }
            if (j > 0 && (mpt_abs(MATRIX_PRODUCT_OMEGAS[j]) - mpt_abs(MATRIX_PRODUCT_OMEGAS[j - 1])) < MATRIX_PRODUCT_MIN_OMEGA_GAP) {
                return false;
            }
        }
        return true;
    }

    static_assert(validate_matrix_product_dictionary(), "MATRIX_PRODUCT_MATRICES must be unimodular in SL(16, R) and satisfy both generalized MPT guardrails.");

    class MatrixProductPacketCoeff {
        private:
            vector<complex<double>> values_;
            double r_squared_;

        public:
            MatrixProductPacketCoeff(): MatrixProductPacketCoeff(Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_COLUMNS, 1>::Zero(), 0.0) {}
            MatrixProductPacketCoeff(const Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_COLUMNS, 1> & eigen_coefficients, double r_squared);

            [[nodiscard]] double r_squared() const noexcept { return r_squared_; }
            [[nodiscard]] const vector<complex<double>> & values() const noexcept { return values_; }

            inline void map_eigen_coefficients(
                const Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_COLUMNS, 1> & eigen_coefficients,
                double r_squared
            ) {
                values_.assign(eigen_coefficients.begin(), eigen_coefficients.end());
                r_squared_ = r_squared;
            }

            inline bool valid() const noexcept {
                if (values_.size() != static_cast<size_t>(MATRIX_PRODUCT_SYS_COLUMNS)) {
                    return false;
                }
                for (const complex<double> & entry : values_) {
                    if (!isfinite(entry.real()) || !isfinite(entry.imag())) {
                        return false;
                    }
                }
                return true;
            }
    };

    class MatrixProductPacketArgs {
        private:
            string symbol_;
            Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_ROWS, MATRIX_PRODUCT_SYS_COLUMNS> X_;
            Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_ROWS, 1> y_;
            double scale_;
        public:
            inline MatrixProductPacketArgs(
                const string & symbol,
                const Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_ROWS, MATRIX_PRODUCT_SYS_COLUMNS> & X,
                const Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_ROWS, 1> & y,
                double scale
            ): symbol_(symbol), X_(X), y_(y), scale_(scale) {}
            [[nodiscard]] const Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_ROWS, MATRIX_PRODUCT_SYS_COLUMNS> & X() const noexcept { return X_; }
            [[nodiscard]] const string & symbol() const noexcept { return symbol_; }
            [[nodiscard]] const Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_ROWS, 1> & y() const noexcept { return y_; }
            [[nodiscard]] double scale() const noexcept { return scale_; }
    };

    class MatrixProductPacket: public Filter {
        protected:
            unordered_map<string, size_t> initialized_rows_;
            Eigen::MatrixXcd eigen_X_;
            Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_ROWS, 1> eigen_y_;
            Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_COLUMNS, 1> eigen_coefficients_;
            MatrixProductPacketCoeff coeff_;
            int min_lookback_;
            unordered_map<string, vector<double>> r_;
            unordered_map<string, vector<double>> μ_;
            unordered_map<string, vector<double>> σ_;

            virtual int solve_system(const MatrixProductPacketArgs & args);
            template <typename ArgsFn, typename CdfFn>
            vector<events::Signal> run_process_signals(
                const vector<events::Signal> & signals,
                ArgsFn && make_args,
                CdfFn && eval_cdf
            );
        public:
            MatrixProductPacket();
    };

    class GaussianMatrixProductPacket: public MatrixProductPacket {
        public:
            using MatrixProductPacket::MatrixProductPacket;
            vector<events::Signal> process_signals(const vector<events::Signal> & signals) override;
    };
    using GuassianMatrixProductPacket = GaussianMatrixProductPacket;

    complex<double> gaussian_mpt(const MatrixMxM & M, const array<double, MATRIX_PRODUCT_DIM> & z, double z0, double x, double μ, double σ);
    complex<double> gaussian_mpt(size_t matrix_index, double x, double μ, double σ);
    optional<MatrixProductPacketArgs> gaussian_matrix_product_args(const Signal & signal, const vector<double> & r_, const vector<double> & μ_, const vector<double> & σ_);

    class HyperbolicMatrixProductPacket: public MatrixProductPacket {
        public:
            using MatrixProductPacket::MatrixProductPacket;
            vector<events::Signal> process_signals(const vector<events::Signal> & signals) override;
    };

    complex<double> hyperbolic_mpt(const MatrixMxM & M, const array<double, MATRIX_PRODUCT_DIM> & z, double z0, double x, double μ, double σ, double α, double β);
    complex<double> hyperbolic_mpt(size_t matrix_index, double x, double μ, double σ, double α, double β);
    optional<MatrixProductPacketArgs> hyperbolic_matrix_product_args(const Signal & signal, const vector<double> & r_, const vector<double> & μ_, const vector<double> & σ_);
}

#endif
