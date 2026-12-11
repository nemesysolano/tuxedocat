#ifndef __PRIME_RATIO_TRANSFORM_H__
#define __PRIME_RATIO_TRANSFORM_H__
#include "Filter.h"
#include "GeneralFractionalPacket.h"
#include "MatrixProductPacket.h"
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
    constexpr size_t PRIME_RATIO_DIM          = 20;                     // m = 20 unimodular matrices M_j in SL(20, R), m >= 4
    constexpr size_t PRIME_RATIO_SEQUENCE_LEN = PRIME_RATIO_DIM + 4;    // P_{m+3} = {p_0, ..., p_{m+3}} has m + 4 = 24 primes
    constexpr int PRIME_RATIO_MATRICES_COUNT  = 9;                      // n = 9 columns in Prime Ratio Packet
    constexpr int PRIME_RATIO_UNSOLVABLE      = -1;
    constexpr int PRIME_RATIO_MORE_DATA       = 0;
    constexpr int PRIME_RATIO_SOLVED          = 1;
    constexpr int PRIME_RATIO_SYS_COLUMNS     = PRIME_RATIO_MATRICES_COUNT;     // n = 9 columns
    constexpr int PRIME_RATIO_SYS_ROWS        = PRIME_RATIO_SYS_COLUMNS + 2;    // m_rows = n + 2 = 11 (df_res = 2)
    constexpr int PRIME_RATIO_SCALE_WINDOW    = 360;                            // Ns slow lookback window for scale s
    constexpr int PRIME_RATIO_LOOKBACK_WINDOW = std::max(
        PRIME_RATIO_SYS_ROWS * PRIME_RATIO_SYS_COLUMNS + static_cast<int>(MIN_FILTER_BARS),
        PRIME_RATIO_SCALE_WINDOW
    );
    constexpr double PRIME_RATIO_R2_THRESHOLD = R2_THRESHOLD;

    static_assert(PRIME_RATIO_DIM >= 4, "PRIME_RATIO_DIM must be >= 4 to embed arbitrary SL(2, R) LCT matrices with exact Rayleigh quotient 1.");

    constexpr bool prt_is_prime(size_t n) noexcept {
        if (n < 2) {
            return false;
        }
        if (n == 2 || n == 3) {
            return true;
        }
        if (n % 2 == 0 || n % 3 == 0) {
            return false;
        }
        for (size_t d = 5; d * d <= n; d += 6) {
            if (n % d == 0 || n % (d + 2) == 0) {
                return false;
            }
        }
        return true;
    }

    /// Generate the first m + 4 prime numbers P_{m+3} = {p_0, p_1, ..., p_{m+3}} at compile time.
    constexpr auto generate_prime_ratio_primes() noexcept {
        array<size_t, PRIME_RATIO_SEQUENCE_LEN> primes{};
        size_t count = 0;
        size_t candidate = 2;
        while (count < PRIME_RATIO_SEQUENCE_LEN) {
            if (prt_is_prime(candidate)) {
                primes[count++] = candidate;
            }
            ++candidate;
        }
        return primes;
    }

    inline constexpr array<size_t, PRIME_RATIO_SEQUENCE_LEN> PRIME_RATIO_PRIMES = generate_prime_ratio_primes();

    /// Generate full (m + 1)-element prime-ratio sequence:
    /// Y = {y_0, ..., y_m}, where y_i = C(m, i) * (p_i / p_{i+1})^i * (p_{i+2} / p_{i+3})^(m - i).
    constexpr auto generate_prime_ratio_full_y() noexcept {
        array<double, PRIME_RATIO_DIM + 1> Y{};
        for (size_t i = 0; i <= PRIME_RATIO_DIM; ++i) {
            const double r_left  = static_cast<double>(PRIME_RATIO_PRIMES[i])     / static_cast<double>(PRIME_RATIO_PRIMES[i + 1]);
            const double r_right = static_cast<double>(PRIME_RATIO_PRIMES[i + 2]) / static_cast<double>(PRIME_RATIO_PRIMES[i + 3]);
            Y[i] = static_cast<double>(mpt_binom(PRIME_RATIO_DIM, i))
                 * mpt_pow_uint(r_left, i)
                 * mpt_pow_uint(r_right, PRIME_RATIO_DIM - i);
        }
        return Y;
    }

    /// Extract positive m-dimensional prime-ratio coordinate vector y = [y_1, ..., y_m]^T in R_{>0}^m.
    constexpr auto generate_prime_ratio_y() noexcept {
        const auto Y = generate_prime_ratio_full_y();
        array<double, PRIME_RATIO_DIM> y{};
        for (size_t i = 1; i <= PRIME_RATIO_DIM; ++i) {
            y[i - 1] = Y[i];
        }
        return y;
    }

    /// Overflow-safe Euclidean norm ||y||_2 via max-magnitude scaling.
    constexpr double prt_norm(const array<double, PRIME_RATIO_DIM> & y) noexcept {
        double max_abs = 0.0;
        for (size_t i = 0; i < PRIME_RATIO_DIM; ++i) {
            const double a = mpt_abs(y[i]);
            if (a > max_abs) {
                max_abs = a;
            }
        }
        if (max_abs <= 0.0) {
            return 0.0;
        }
        double scaled_sum_sq = 0.0;
        for (size_t i = 0; i < PRIME_RATIO_DIM; ++i) {
            const double u = y[i] / max_abs;
            scaled_sum_sq += u * u;
        }
        return max_abs * ce_sqrt(scaled_sum_sq);
    }

    constexpr array<double, PRIME_RATIO_DIM> prt_unit_vector(const array<double, PRIME_RATIO_DIM> & y) noexcept {
        array<double, PRIME_RATIO_DIM> u{};
        const double norm = prt_norm(y);
        if (norm <= 0.0) {
            return u;
        }
        for (size_t i = 0; i < PRIME_RATIO_DIM; ++i) {
            u[i] = y[i] / norm;
        }
        return u;
    }

    inline constexpr array<double, PRIME_RATIO_DIM + 1> PRIME_RATIO_FULL_Y = generate_prime_ratio_full_y();
    inline constexpr double PRIME_RATIO_Y0                                 = PRIME_RATIO_FULL_Y[0];
    inline constexpr array<double, PRIME_RATIO_DIM> PRIME_RATIO_Y          = generate_prime_ratio_y();
    inline constexpr double PRIME_RATIO_Y_NORM                             = prt_norm(PRIME_RATIO_Y);
    inline constexpr double PRIME_RATIO_Y_NORM_SQ                          = PRIME_RATIO_Y_NORM * PRIME_RATIO_Y_NORM;
    inline constexpr array<double, PRIME_RATIO_DIM> PRIME_RATIO_UNIT_Y     = prt_unit_vector(PRIME_RATIO_Y);

    // Guardrail 1 (Symplectic minor, skew-symmetric & null-cone avoidance) and Guardrail 2 (Spectral & Rayleigh-Weyl passband)
    constexpr double PRIME_RATIO_MIN_MINOR2         = 0.25;
    constexpr double PRIME_RATIO_MIN_SYM_TO_SKEW_SQ = 1.50;
    constexpr double PRIME_RATIO_MIN_ALIGN_COS      = 0.35;
    constexpr double PRIME_RATIO_OMEGA_MIN          = 0.25;
    constexpr double PRIME_RATIO_OMEGA_MAX          = 3.00;
    constexpr double PRIME_RATIO_MIN_OMEGA_GAP      = 0.30;
    constexpr double PRIME_RATIO_MIN_WEYL_SHIFT     = 0.10;

    struct PrimeRatioMatrix {
        array<array<double, PRIME_RATIO_DIM>, PRIME_RATIO_DIM> m;
    };
    using Matrix20x20 = PrimeRatioMatrix;

    constexpr PrimeRatioMatrix prt_identity() noexcept {
        PrimeRatioMatrix I{};
        for (size_t i = 0; i < PRIME_RATIO_DIM; ++i) {
            I.m[i][i] = 1.0;
        }
        return I;
    }

    constexpr PrimeRatioMatrix prt_mul(const PrimeRatioMatrix & A, const PrimeRatioMatrix & B) noexcept {
        PrimeRatioMatrix C{};
        for (size_t i = 0; i < PRIME_RATIO_DIM; ++i) {
            for (size_t j = 0; j < PRIME_RATIO_DIM; ++j) {
                double sum = 0.0;
                for (size_t k = 0; k < PRIME_RATIO_DIM; ++k) {
                    sum += A.m[i][k] * B.m[k][j];
                }
                C.m[i][j] = sum;
            }
        }
        return C;
    }

    /// Partial-pivoting LU determinant in O(m^3) for compile-time and runtime SL(m, R) unimodularity checks.
    constexpr double prt_det(const PrimeRatioMatrix & M) noexcept {
        PrimeRatioMatrix A = M;
        double sign = 1.0;
        for (size_t k = 0; k < PRIME_RATIO_DIM; ++k) {
            size_t piv = k;
            double best = mpt_abs(A.m[k][k]);
            for (size_t i = k + 1; i < PRIME_RATIO_DIM; ++i) {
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
            for (size_t i = k + 1; i < PRIME_RATIO_DIM; ++i) {
                const double factor = A.m[i][k] / akk;
                for (size_t j = k + 1; j < PRIME_RATIO_DIM; ++j) {
                    A.m[i][j] -= factor * A.m[k][j];
                }
            }
        }
        double det = sign;
        for (size_t k = 0; k < PRIME_RATIO_DIM; ++k) {
            det *= A.m[k][k];
        }
        return det;
    }

    /// Leading 2x2 symplectic minor \Delta_2(M) = M_{00} M_{11} - M_{01} M_{10}.
    constexpr double prt_leading_minor2(const PrimeRatioMatrix & M) noexcept {
        return M.m[0][0] * M.m[1][1] - M.m[0][1] * M.m[1][0];
    }

    /// Induced unimodular SL(2, R) canonical block \widehat{L}(M) = \Delta_2(M)^{-1/2} M_{[0..1, 0..1]}.
    constexpr CanonicalSL2Block prt_canonical_sl2(const PrimeRatioMatrix & M) noexcept {
        const double d2 = prt_leading_minor2(M);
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

    constexpr double prt_quadratic_form(
        const PrimeRatioMatrix & M,
        const array<double, PRIME_RATIO_DIM> & y = PRIME_RATIO_Y
    ) noexcept {
        double total = 0.0;
        for (size_t i = 0; i < PRIME_RATIO_DIM; ++i) {
            double my_i = 0.0;
            for (size_t j = 0; j < PRIME_RATIO_DIM; ++j) {
                my_i += M.m[i][j] * y[j];
            }
            total += y[i] * my_i;
        }
        return total;
    }

    /// Overflow-safe degree-0 scale-invariant Rayleigh quotient \rho_{(M, y)} = (y^T M y) / (y^T y) = \hat{y}^T M \hat{y}.
    constexpr double prt_rayleigh_quotient(
        const PrimeRatioMatrix & M,
        const array<double, PRIME_RATIO_DIM> & y = PRIME_RATIO_Y
    ) noexcept {
        const double norm = prt_norm(y);
        if (norm <= 0.0) {
            return 0.0;
        }
        const auto u = prt_unit_vector(y);
        return prt_quadratic_form(M, u);
    }

    /// Rayleigh-normalized Heisenberg-Weyl phase-space displacement \xi_{(M, y)} = (y^T M y) / (y^T y) - 1.
    constexpr double prt_weyl_shift(
        const PrimeRatioMatrix & M,
        const array<double, PRIME_RATIO_DIM> & y = PRIME_RATIO_Y
    ) noexcept {
        return prt_rayleigh_quotient(M, y) - 1.0;
    }

    /// Basepoint-preserving closed-form unimodular embedding \iota_y : SL(2, R) -> SL(m, R) (m >= 4) satisfying:
    ///   1. det(\iota_y(L)) = a_L * d_L - b_L * c_L = 1  and  \iota_y(I_2) = I_m,
    ///   2. \widehat{L}(\iota_y(L)) = L, and
    ///   3. (y^T \iota_y(L) y) / (y^T y) = 1  (\xi_{(\iota_y(L), y)} = 0) with exact cancellation of interior prime-ratio squares,
    /// proving that every Linear Canonical Transform \mathcal{L}_L is an exact subclass member \mathcal{P}_{(\iota_y(L), y)}.
    constexpr PrimeRatioMatrix prt_embed_lct(
        double a_L,
        double b_L,
        double c_L,
        double d_L,
        const array<double, PRIME_RATIO_DIM> & y = PRIME_RATIO_Y
    ) noexcept {
        PrimeRatioMatrix M = prt_identity();
        M.m[0][0] = a_L;
        M.m[0][1] = b_L;
        M.m[1][0] = c_L;
        M.m[1][1] = d_L;

        double s = 0.0;
        for (size_t k = 0; k < 4; ++k) {
            const double ak = mpt_abs(y[k]);
            if (ak > s) {
                s = ak;
            }
        }
        if (s > 0.0) {
            const double u0 = y[0] / s;
            const double u1 = y[1] / s;
            const double u2 = y[2] / s;
            const double u3 = y[3] / s;
            const double delta_head = (a_L - 1.0) * u0 * u0
                                    + (b_L + c_L) * u0 * u1
                                    + (d_L - 1.0) * u1 * u1;
            const double denom = u2 * u3;
            if (mpt_abs(denom) > 0.0) {
                M.m[2][3] = -delta_head / denom;
            }
        }
        return M;
    }

    /// Guardrail 1: Require positive symplectic minor (\Delta_2 >= 0.25), symmetric dominance (||S||_F^2 >= 1.5 ||K_skew||_F^2),
    /// and null-cone avoidance (|cos(y, S y)| >= 0.35) evaluated via unit vector \hat{y} = y / ||y||_2.
    constexpr bool prt_passes_skew_guardrail(
        const PrimeRatioMatrix & M,
        const array<double, PRIME_RATIO_DIM> & y = PRIME_RATIO_Y
    ) noexcept {
        if (prt_leading_minor2(M) < PRIME_RATIO_MIN_MINOR2) {
            return false;
        }
        const double norm = prt_norm(y);
        if (norm <= 0.0) {
            return false;
        }
        const auto u = prt_unit_vector(y);

        double sym_sq = 0.0;
        double skew_sq = 0.0;
        double su_norm_sq = 0.0;

        for (size_t i = 0; i < PRIME_RATIO_DIM; ++i) {
            double su_i = 0.0;
            for (size_t j = 0; j < PRIME_RATIO_DIM; ++j) {
                const double s_ij = 0.5 * (M.m[i][j] + M.m[j][i]);
                const double k_ij = 0.5 * (M.m[i][j] - M.m[j][i]);
                sym_sq += s_ij * s_ij;
                skew_sq += k_ij * k_ij;
                su_i += s_ij * u[j];
            }
            su_norm_sq += su_i * su_i;
        }

        if (su_norm_sq <= 0.0 || sym_sq < PRIME_RATIO_MIN_SYM_TO_SKEW_SQ * skew_sq) {
            return false;
        }

        const double rho = prt_quadratic_form(M, u);
        const double su_norm = ce_sqrt(su_norm_sq);
        return su_norm > 0.0 && (mpt_abs(rho) / su_norm) >= PRIME_RATIO_MIN_ALIGN_COS;
    }

    /// Guardrail 2: Keep canonical frequency |\nu_j| = 1 / |\beta_{M_j}| inside [0.25, 3.0] with non-degenerate Rayleigh-Weyl shift |\xi_{(M_j, y)}| >= 0.10.
    constexpr bool prt_passes_regime_guardrail(double nu, double xi) noexcept {
        const double abs_nu = mpt_abs(nu);
        return abs_nu >= PRIME_RATIO_OMEGA_MIN
            && abs_nu <= PRIME_RATIO_OMEGA_MAX
            && mpt_abs(xi) >= PRIME_RATIO_MIN_WEYL_SHIFT;
    }

    constexpr bool prt_passes_guardrails(
        const PrimeRatioMatrix & M,
        const array<double, PRIME_RATIO_DIM> & y = PRIME_RATIO_Y
    ) noexcept {
        if (prt_norm(y) <= 0.0 || mpt_abs(prt_det(M) - 1.0) > 1e-10) {
            return false;
        }
        if (!prt_passes_skew_guardrail(M, y)) {
            return false;
        }
        const CanonicalSL2Block L = prt_canonical_sl2(M);
        if (mpt_abs(L.beta) <= 1e-15) {
            return false;
        }
        const double nu = -1.0 / L.beta;
        const double xi = prt_weyl_shift(M, y);
        return prt_passes_regime_guardrail(nu, xi);
    }

    struct PrimeRatioIwasawaParams {
        array<double, PRIME_RATIO_DIM - 1> thetas;
        array<double, PRIME_RATIO_DIM - 1> scales;
        array<double, PRIME_RATIO_DIM - 1> super1;
        array<double, PRIME_RATIO_DIM - 2> super2;
    };

    /// Construct unimodular M = K * A * N in SL(20, R) via chained Givens rotations K in SO(20),
    /// unimodular diagonal A = diag(s_0, ..., s_{m-2}, (prod s_i)^(-1)), and unit upper-triangular shear N.
    constexpr PrimeRatioMatrix prt_from_iwasawa_slm(const PrimeRatioIwasawaParams & p) noexcept {
        PrimeRatioMatrix K = prt_identity();
        for (size_t idx = 0; idx + 1 < PRIME_RATIO_DIM; ++idx) {
            double s = 0.0, c = 0.0;
            ce_sincos(p.thetas[idx], s, c);
            for (size_t r = 0; r <= idx + 1; ++r) {
                const double k0 = K.m[r][idx];
                const double k1 = K.m[r][idx + 1];
                K.m[r][idx]     =  k0 * c - k1 * s;
                K.m[r][idx + 1] =  k0 * s + k1 * c;
            }
        }

        array<double, PRIME_RATIO_DIM> s_all{};
        double prod_s = 1.0;
        for (size_t i = 0; i + 1 < PRIME_RATIO_DIM; ++i) {
            s_all[i] = p.scales[i];
            prod_s *= p.scales[i];
        }
        s_all[PRIME_RATIO_DIM - 1] = 1.0 / prod_s;

        // Exploit 3-band upper-triangular sparsity of A * N for O(m^2) compile-time evaluation
        PrimeRatioMatrix M{};
        for (size_t r = 0; r < PRIME_RATIO_DIM; ++r) {
            for (size_t j = 0; j < PRIME_RATIO_DIM; ++j) {
                double sum = 0.0;
                if (j >= 2) {
                    sum += K.m[r][j - 2] * (s_all[j - 2] * p.super2[j - 2]);
                }
                if (j >= 1) {
                    sum += K.m[r][j - 1] * (s_all[j - 1] * p.super1[j - 1]);
                }
                sum += K.m[r][j] * s_all[j];
                M.m[r][j] = sum;
            }
        }
        return M;
    }

    /// Interior-coupled 9-atom SL(20, R) Iwasawa KAN dictionary tailored to the 20D Prime-Ratio vector y:
    ///   - Leading 2x2 coordinates (0, 1) govern the canonical SL(2, R) chirp/scale block \widehat{L}(M_j) (\Delta_2 \approx 1),
    ///   - Interior twin-prime plateau coordinates (indices 8..11 corresponding to y_9, y_{10}, y_{11}, y_{12}, carrying 91.1% of ||y||_2^2)
    ///     govern \xi_{(M_j, y)} = (y^T M_j y)/(y^T y) - 1 across all four (\pm\nu_j, \pm\xi_j) phase-space quadrants.
    inline constexpr array<PrimeRatioIwasawaParams, PRIME_RATIO_MATRICES_COUNT> PRIME_RATIO_IWASAWA_SPECS = {{
        // j = 0: nu_0 = +0.3149, xi_0 = -1.5943
        {
            {-0.375 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.03 * numbers::pi, 0.03 * numbers::pi, -0.86 * numbers::pi, 0.03 * numbers::pi, -0.84 * numbers::pi, 0.03 * numbers::pi, -0.03 * numbers::pi, 0.02 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.015 * numbers::pi, 0.015 * numbers::pi, -0.01 * numbers::pi},
            {0.34, 4.00, 0.96, 0.95, 0.95, 0.95, 0.90, 0.94, 0.80, 0.84, 0.78, 0.82, 0.94, 0.96, 1.22, 1.22, 1.22, 1.22, 1.22},
            {-0.12, 0.10, -0.06, 0.06, -0.06, 0.07, -0.08, 0.09,  0.12, -0.10,  0.12, -0.10, 0.08, -0.06, 0.05, -0.04, 0.03, -0.02, 0.01},
            {0.05, 0.04, 0.03, 0.03, 0.03, 0.04, 0.05, 0.06, 0.07, 0.07, 0.07, 0.06, 0.05, 0.04, 0.03, 0.02, 0.01, 0.01}
        },
        // j = 1: nu_1 = -0.6561, xi_1 = -0.3807
        {
            { 0.324 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, 0.03 * numbers::pi, -0.03 * numbers::pi, 0.04 * numbers::pi, -0.05 * numbers::pi, 0.07 * numbers::pi, -0.08 * numbers::pi, 0.07 * numbers::pi, -0.06 * numbers::pi, 0.04 * numbers::pi, -0.03 * numbers::pi, 0.02 * numbers::pi, -0.02 * numbers::pi, 0.015 * numbers::pi, -0.015 * numbers::pi, 0.01 * numbers::pi},
            {0.56, 1.72, 1.06, 1.06, 1.06, 1.05, 0.94, 1.04, 0.56, 0.62, 0.58, 0.56, 1.08, 1.10, 1.45, 1.45, 1.45, 1.45, 1.45},
            { 0.12, 0.10,  0.06, 0.06,  0.06, 0.07,  0.08, 0.09, -0.10,  0.12, -0.10,  0.12, 0.08,  0.06, 0.05,  0.04, 0.03,  0.02, 0.01},
            {0.05, 0.04, 0.03, 0.03, 0.03, 0.04, 0.05, 0.06, 0.07, 0.07, 0.07, 0.06, 0.05, 0.04, 0.03, 0.02, 0.01, 0.01}
        },
        // j = 2: nu_2 = +0.9970, xi_2 = +0.2661
        {
            {-0.290 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.03 * numbers::pi, 0.03 * numbers::pi, -0.04 * numbers::pi, 0.05 * numbers::pi, -0.06 * numbers::pi, 0.07 * numbers::pi, -0.06 * numbers::pi, 0.05 * numbers::pi, -0.04 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.015 * numbers::pi, 0.015 * numbers::pi, -0.01 * numbers::pi},
            {0.94, 1.34, 0.98, 0.98, 0.98, 1.00, 1.10, 0.98, 1.42, 1.34, 1.12, 1.08, 0.96, 0.92, 0.83, 0.83, 0.83, 0.83, 0.83},
            {-0.12, 0.10, -0.06, 0.06, -0.06, 0.07, -0.08, 0.09,  0.12, -0.10,  0.12, -0.10, 0.08, -0.06, 0.05, -0.04, 0.03, -0.02, 0.01},
            {0.05, 0.04, 0.03, 0.03, 0.03, 0.04, 0.05, 0.06, 0.07, 0.07, 0.07, 0.06, 0.05, 0.04, 0.03, 0.02, 0.01, 0.01}
        },
        // j = 3: nu_3 = -1.3259, xi_3 = -0.1688
        {
            { 0.241 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, 0.03 * numbers::pi, -0.03 * numbers::pi, 0.04 * numbers::pi, -0.05 * numbers::pi, 0.06 * numbers::pi, -0.07 * numbers::pi, 0.06 * numbers::pi, -0.05 * numbers::pi, 0.04 * numbers::pi, -0.03 * numbers::pi, 0.02 * numbers::pi, -0.02 * numbers::pi, 0.015 * numbers::pi, -0.015 * numbers::pi, 0.01 * numbers::pi},
            {0.98, 0.92, 1.04, 1.04, 1.04, 1.02, 0.96, 1.02, 0.66, 0.76, 0.92, 0.90, 1.04, 1.06, 1.17, 1.17, 1.17, 1.17, 1.17},
            { 0.12, 0.10,  0.06, 0.06,  0.06, 0.07,  0.08, 0.09, -0.10,  0.12, -0.10,  0.12, 0.08,  0.06, 0.05,  0.04, 0.03,  0.02, 0.01},
            {0.05, 0.04, 0.03, 0.03, 0.03, 0.04, 0.05, 0.06, 0.07, 0.07, 0.07, 0.06, 0.05, 0.04, 0.03, 0.02, 0.01, 0.01}
        },
        // j = 4: nu_4 = +1.6566, xi_4 = +0.6216
        {
            {-0.218 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.03 * numbers::pi, 0.03 * numbers::pi, -0.04 * numbers::pi, 0.05 * numbers::pi, -0.06 * numbers::pi, 0.06 * numbers::pi, -0.06 * numbers::pi, 0.05 * numbers::pi, -0.04 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.015 * numbers::pi, 0.015 * numbers::pi, -0.01 * numbers::pi},
            {1.34, 0.78, 0.95, 0.95, 0.96, 0.98, 1.12, 0.96, 1.38, 1.54, 1.78, 1.84, 1.14, 0.88, 0.68, 0.68, 0.68, 0.68, 0.68},
            {-0.12, 0.10, -0.06, 0.06, -0.06, 0.07, -0.08, 0.09,  0.12, -0.10,  0.12, -0.10, 0.08, -0.06, 0.05, -0.04, 0.03, -0.02, 0.01},
            {0.05, 0.04, 0.03, 0.03, 0.03, 0.04, 0.05, 0.06, 0.07, 0.07, 0.07, 0.06, 0.05, 0.04, 0.03, 0.02, 0.01, 0.01}
        },
        // j = 5: nu_5 = -1.9891, xi_5 = +0.4048
        {
            { 0.175 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, 0.03 * numbers::pi, -0.03 * numbers::pi, 0.04 * numbers::pi, -0.05 * numbers::pi, 0.05 * numbers::pi, -0.06 * numbers::pi, 0.05 * numbers::pi, -0.05 * numbers::pi, 0.04 * numbers::pi, -0.03 * numbers::pi, 0.02 * numbers::pi, -0.02 * numbers::pi, 0.015 * numbers::pi, -0.015 * numbers::pi, 0.01 * numbers::pi},
            {1.42, 0.64, 0.96, 0.96, 0.98, 1.00, 1.16, 0.98, 1.54, 1.22, 1.34, 1.44, 1.08, 0.92, 0.78, 0.78, 0.78, 0.78, 0.78},
            { 0.12, 0.10,  0.06, 0.06,  0.06, 0.07,  0.08, 0.09, -0.10,  0.12, -0.10,  0.12, 0.08,  0.06, 0.05,  0.04, 0.03,  0.02, 0.01},
            {0.05, 0.04, 0.03, 0.03, 0.03, 0.04, 0.05, 0.06, 0.07, 0.07, 0.07, 0.06, 0.05, 0.04, 0.03, 0.02, 0.01, 0.01}
        },
        // j = 6: nu_6 = +2.3112, xi_6 = +0.9131
        {
            {-0.1365 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.03 * numbers::pi, 0.03 * numbers::pi, -0.04 * numbers::pi, 0.04 * numbers::pi, -0.05 * numbers::pi, 0.06 * numbers::pi, -0.05 * numbers::pi, 0.05 * numbers::pi, -0.04 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.015 * numbers::pi, 0.015 * numbers::pi, -0.01 * numbers::pi},
            {1.60, 0.60, 0.92, 0.92, 0.94, 0.96, 1.20, 0.94, 1.88, 1.74, 1.90, 2.00, 1.20, 0.84, 0.63, 0.63, 0.63, 0.63, 0.63},
            {-0.12, 0.10, -0.06, 0.06, -0.06, 0.07, -0.08, 0.09,  0.12, -0.10,  0.12, -0.10, 0.08, -0.06, 0.05, -0.04, 0.03, -0.02, 0.01},
            {0.05, 0.04, 0.03, 0.03, 0.03, 0.04, 0.05, 0.06, 0.07, 0.07, 0.07, 0.06, 0.05, 0.04, 0.03, 0.02, 0.01, 0.01}
        },
        // j = 7: nu_7 = -2.6288, xi_7 = -0.2542
        {
            { 0.102 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, 0.03 * numbers::pi, -0.03 * numbers::pi, 0.04 * numbers::pi, -0.04 * numbers::pi, 0.06 * numbers::pi, -0.07 * numbers::pi, 0.06 * numbers::pi, -0.05 * numbers::pi, 0.04 * numbers::pi, -0.03 * numbers::pi, 0.02 * numbers::pi, -0.02 * numbers::pi, 0.015 * numbers::pi, -0.015 * numbers::pi, 0.01 * numbers::pi},
            {1.72, 0.52, 1.06, 1.06, 1.05, 1.04, 0.92, 1.04, 0.72, 0.74, 0.66, 0.68, 1.08, 1.12, 1.27, 1.27, 1.27, 1.27, 1.27},
            { 0.12, 0.10,  0.06, 0.06,  0.06, 0.07,  0.08, 0.09, -0.10,  0.12, -0.10,  0.12, 0.08,  0.06, 0.05,  0.04, 0.03,  0.02, 0.01},
            {0.05, 0.04, 0.03, 0.03, 0.03, 0.04, 0.05, 0.06, 0.07, 0.07, 0.07, 0.06, 0.05, 0.04, 0.03, 0.02, 0.01, 0.01}
        },
        // j = 8: nu_8 = +2.9532, xi_8 = +1.1112
        {
            {-0.070 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.03 * numbers::pi, 0.03 * numbers::pi, -0.04 * numbers::pi, 0.04 * numbers::pi, -0.05 * numbers::pi, 0.05 * numbers::pi, -0.05 * numbers::pi, 0.04 * numbers::pi, -0.03 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi, 0.02 * numbers::pi, -0.015 * numbers::pi, 0.015 * numbers::pi, -0.01 * numbers::pi},
            {1.84, 0.50, 0.90, 0.90, 0.92, 0.94, 1.24, 0.92, 2.04, 1.92, 2.12, 2.22, 1.26, 0.82, 0.59, 0.59, 0.59, 0.59, 0.59},
            {-0.12, 0.10, -0.06, 0.06, -0.06, 0.07, -0.08, 0.09,  0.12, -0.10,  0.12, -0.10, 0.08, -0.06, 0.05, -0.04, 0.03, -0.02, 0.01},
            {0.05, 0.04, 0.03, 0.03, 0.03, 0.04, 0.05, 0.06, 0.07, 0.07, 0.07, 0.06, 0.05, 0.04, 0.03, 0.02, 0.01, 0.01}
        },
    }};

    constexpr auto generate_prime_ratio_dictionary() noexcept {
        array<PrimeRatioMatrix, PRIME_RATIO_MATRICES_COUNT> selected{};
        for (size_t col = 0; col < static_cast<size_t>(PRIME_RATIO_MATRICES_COUNT); ++col) {
            selected[col] = prt_from_iwasawa_slm(PRIME_RATIO_IWASAWA_SPECS[col]);
        }
        return selected;
    }

    inline constexpr array<PrimeRatioMatrix, PRIME_RATIO_MATRICES_COUNT> PRIME_RATIO_MATRICES =
        generate_prime_ratio_dictionary();

    constexpr auto generate_prime_ratio_canonical_blocks() noexcept {
        array<CanonicalSL2Block, PRIME_RATIO_MATRICES_COUNT> blocks{};
        for (size_t j = 0; j < static_cast<size_t>(PRIME_RATIO_MATRICES_COUNT); ++j) {
            blocks[j] = prt_canonical_sl2(PRIME_RATIO_MATRICES[j]);
        }
        return blocks;
    }

    constexpr auto generate_prime_ratio_rhos() noexcept {
        array<double, PRIME_RATIO_MATRICES_COUNT> rhos{};
        for (size_t j = 0; j < static_cast<size_t>(PRIME_RATIO_MATRICES_COUNT); ++j) {
            rhos[j] = prt_rayleigh_quotient(PRIME_RATIO_MATRICES[j], PRIME_RATIO_Y);
        }
        return rhos;
    }

    /// Canonical frequency scales \nu_j = -1 / \beta_{M_j}.
    constexpr auto generate_prime_ratio_omegas() noexcept {
        array<double, PRIME_RATIO_MATRICES_COUNT> omegas{};
        for (size_t j = 0; j < static_cast<size_t>(PRIME_RATIO_MATRICES_COUNT); ++j) {
            const CanonicalSL2Block L = prt_canonical_sl2(PRIME_RATIO_MATRICES[j]);
            omegas[j] = -1.0 / L.beta;
        }
        return omegas;
    }

    constexpr auto generate_prime_ratio_weyl_shifts() noexcept {
        array<double, PRIME_RATIO_MATRICES_COUNT> shifts{};
        for (size_t j = 0; j < static_cast<size_t>(PRIME_RATIO_MATRICES_COUNT); ++j) {
            shifts[j] = prt_weyl_shift(PRIME_RATIO_MATRICES[j], PRIME_RATIO_Y);
        }
        return shifts;
    }

    constexpr auto generate_prime_ratio_c_prefactors() noexcept {
        array<complex<double>, PRIME_RATIO_MATRICES_COUNT> prefs{};
        for (size_t j = 0; j < static_cast<size_t>(PRIME_RATIO_MATRICES_COUNT); ++j) {
            const CanonicalSL2Block L = prt_canonical_sl2(PRIME_RATIO_MATRICES[j]);
            prefs[j] = mpt_c_lct(L.beta);
        }
        return prefs;
    }

    inline constexpr array<CanonicalSL2Block, PRIME_RATIO_MATRICES_COUNT> PRIME_RATIO_CANONICAL_BLOCKS =
        generate_prime_ratio_canonical_blocks();
    inline constexpr array<double, PRIME_RATIO_MATRICES_COUNT> PRIME_RATIO_RHOS =
        generate_prime_ratio_rhos();
    inline constexpr array<double, PRIME_RATIO_MATRICES_COUNT> PRIME_RATIO_OMEGAS =
        generate_prime_ratio_omegas();
    inline constexpr array<double, PRIME_RATIO_MATRICES_COUNT> PRIME_RATIO_WEYL_SHIFTS =
        generate_prime_ratio_weyl_shifts();
    inline constexpr array<complex<double>, PRIME_RATIO_MATRICES_COUNT> PRIME_RATIO_C_PREFACTORS =
        generate_prime_ratio_c_prefactors();

    constexpr bool validate_prime_ratio_dictionary() noexcept {
        if (PRIME_RATIO_Y0 <= 0.0 || PRIME_RATIO_Y_NORM <= 0.0) {
            return false;
        }
        for (size_t i = 0; i < PRIME_RATIO_DIM; ++i) {
            if (PRIME_RATIO_Y[i] <= 0.0) {
                return false;
            }
        }
        for (size_t j = 0; j < static_cast<size_t>(PRIME_RATIO_MATRICES_COUNT); ++j) {
            if (!prt_passes_guardrails(PRIME_RATIO_MATRICES[j], PRIME_RATIO_Y)) {
                return false;
            }
            const CanonicalSL2Block L = PRIME_RATIO_CANONICAL_BLOCKS[j];
            if (mpt_abs((L.alpha * L.delta - L.beta * L.gamma) - 1.0) > 1e-12) {
                return false;
            }
            const double expected_sign = (j % 2 == 0) ? 1.0 : -1.0;
            if (PRIME_RATIO_OMEGAS[j] * expected_sign <= 0.0) {
                return false;
            }
            if (j > 0 && (mpt_abs(PRIME_RATIO_OMEGAS[j]) - mpt_abs(PRIME_RATIO_OMEGAS[j - 1])) < PRIME_RATIO_MIN_OMEGA_GAP) {
                return false;
            }
        }
        return true;
    }

    static_assert(validate_prime_ratio_dictionary(), "PRIME_RATIO_MATRICES must be unimodular in SL(20, R) and satisfy both Rayleigh-normalized PRT guardrails.");

    class PrimeRatioTransformCoeff {
        private:
            vector<complex<double>> values_;
            double r_squared_;

        public:
            PrimeRatioTransformCoeff(): PrimeRatioTransformCoeff(Eigen::Matrix<complex<double>, PRIME_RATIO_SYS_COLUMNS, 1>::Zero(), 0.0) {}
            PrimeRatioTransformCoeff(const Eigen::Matrix<complex<double>, PRIME_RATIO_SYS_COLUMNS, 1> & eigen_coefficients, double r_squared);

            [[nodiscard]] double r_squared() const noexcept { return r_squared_; }
            [[nodiscard]] const vector<complex<double>> & values() const noexcept { return values_; }

            inline void map_eigen_coefficients(
                const Eigen::Matrix<complex<double>, PRIME_RATIO_SYS_COLUMNS, 1> & eigen_coefficients,
                double r_squared
            ) {
                values_.assign(eigen_coefficients.begin(), eigen_coefficients.end());
                r_squared_ = r_squared;
            }

            inline bool valid() const noexcept {
                if (values_.size() != static_cast<size_t>(PRIME_RATIO_SYS_COLUMNS)) {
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
    using PrimeRatioPacketCoeff = PrimeRatioTransformCoeff;

    class PrimeRatioTransformArgs {
        private:
            string symbol_;
            Eigen::Matrix<complex<double>, PRIME_RATIO_SYS_ROWS, PRIME_RATIO_SYS_COLUMNS> X_;
            Eigen::Matrix<complex<double>, PRIME_RATIO_SYS_ROWS, 1> y_;
            double scale_;
        public:
            inline PrimeRatioTransformArgs(
                const string & symbol,
                const Eigen::Matrix<complex<double>, PRIME_RATIO_SYS_ROWS, PRIME_RATIO_SYS_COLUMNS> & X,
                const Eigen::Matrix<complex<double>, PRIME_RATIO_SYS_ROWS, 1> & y,
                double scale
            ): symbol_(symbol), X_(X), y_(y), scale_(scale) {}
            [[nodiscard]] const Eigen::Matrix<complex<double>, PRIME_RATIO_SYS_ROWS, PRIME_RATIO_SYS_COLUMNS> & X() const noexcept { return X_; }
            [[nodiscard]] const string & symbol() const noexcept { return symbol_; }
            [[nodiscard]] const Eigen::Matrix<complex<double>, PRIME_RATIO_SYS_ROWS, 1> & y() const noexcept { return y_; }
            [[nodiscard]] double scale() const noexcept { return scale_; }
    };
    using PrimeRatioPacketArgs = PrimeRatioTransformArgs;

    class PrimeRatioTransform: public Filter {
        protected:
            unordered_map<string, size_t> initialized_rows_;
            Eigen::MatrixXcd eigen_X_;
            Eigen::Matrix<complex<double>, PRIME_RATIO_SYS_ROWS, 1> eigen_y_;
            Eigen::Matrix<complex<double>, PRIME_RATIO_SYS_COLUMNS, 1> eigen_coefficients_;
            PrimeRatioTransformCoeff coeff_;
            int min_lookback_;
            unordered_map<string, vector<double>> r_;
            unordered_map<string, vector<double>> μ_;
            unordered_map<string, vector<double>> σ_;
            unordered_map<string, Eigen::Matrix<complex<double>, PRIME_RATIO_SYS_COLUMNS, 1>> prev_coefficients_;

            virtual int solve_system(const PrimeRatioTransformArgs & args);
            template <typename ArgsFn, typename CdfFn, typename PredFn>
            vector<events::Signal> run_process_signals(
                const vector<events::Signal> & signals,
                ArgsFn && make_args,
                CdfFn && eval_cdf,
                PredFn && eval_pred_return
            );
        public:
            PrimeRatioTransform();
    };
    using PrimeRatioPacket = PrimeRatioTransform;

    class GaussianPrimeRatioTransform: public PrimeRatioTransform {
        public:
            using PrimeRatioTransform::PrimeRatioTransform;
            vector<events::Signal> process_signals(const vector<events::Signal> & signals) override;
    };
    using GaussianPrimeRatioPacket = GaussianPrimeRatioTransform;
    using GuassianPrimeRatioTransform = GaussianPrimeRatioTransform;
    using GuassianPrimeRatioPacket = GaussianPrimeRatioTransform;

    complex<double> gaussian_prt(const PrimeRatioMatrix & M, const array<double, PRIME_RATIO_DIM> & y, double x, double μ, double σ);
    complex<double> gaussian_prt(size_t matrix_index, double x, double μ, double σ);
    optional<PrimeRatioTransformArgs> gaussian_prime_ratio_args(const Signal & signal, const vector<double> & r_, const vector<double> & μ_, const vector<double> & σ_);

    class HyperbolicPrimeRatioTransform: public PrimeRatioTransform {
        public:
            using PrimeRatioTransform::PrimeRatioTransform;
            vector<events::Signal> process_signals(const vector<events::Signal> & signals) override;
    };
    using HyperbolicPrimeRatioPacket = HyperbolicPrimeRatioTransform;

    complex<double> hyperbolic_prt(const PrimeRatioMatrix & M, const array<double, PRIME_RATIO_DIM> & y, double x, double μ, double σ, double α, double β);
    complex<double> hyperbolic_prt(size_t matrix_index, double x, double μ, double σ, double α, double β);
    optional<PrimeRatioTransformArgs> hyperbolic_prime_ratio_args(const Signal & signal, const vector<double> & r_, const vector<double> & μ_, const vector<double> & σ_);
}

#endif
