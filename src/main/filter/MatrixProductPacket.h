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
    constexpr size_t MATRIX_PRODUCT_DIM          = 12; // m x m unimodular matrices M_j in SL(12, R)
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

    // Binomial vector parameters: Z = [C(m,0) a^m b^0, C(m,1) a^(m-1) b^1, ..., C(m,m) a^0 b^m], m = 12
    constexpr double MATRIX_PRODUCT_A  = 1.0;
    constexpr double MATRIX_PRODUCT_B  = 0.0625;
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

    // Guardrail 1 (Skew-symmetric & isotropic null-cone avoidance) and Guardrail 2 (O(0.25)-O(3.0) spectral regime)
    constexpr double MATRIX_PRODUCT_MIN_SYM_TO_SKEW_SQ = 1.50;
    constexpr double MATRIX_PRODUCT_MIN_ALIGN_COS      = 0.35;
    constexpr double MATRIX_PRODUCT_OMEGA_MIN          = 0.25;
    constexpr double MATRIX_PRODUCT_OMEGA_MAX          = 3.00;
    constexpr double MATRIX_PRODUCT_MIN_OMEGA_GAP      = 0.30;

    struct MatrixMxM {
        array<array<double, MATRIX_PRODUCT_DIM>, MATRIX_PRODUCT_DIM> m;
    };
    using Matrix12x12 = MatrixMxM;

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

    /// Guardrail 1: Reject skew-symmetric dominance (||S||_F^2 < 1.5 ||K_skew||_F^2) and null-cone cancellation (|cos(z, S z)| < 0.35).
    constexpr bool mpt_passes_skew_guardrail(const MatrixMxM & M, const array<double, MATRIX_PRODUCT_DIM> & z) noexcept {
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

    /// Guardrail 2: Keep |omega_j| = |z^T M_j z / z_0| inside [0.25, 3.0].
    constexpr bool mpt_passes_regime_guardrail(double omega) noexcept {
        const double abs_w = mpt_abs(omega);
        return abs_w >= MATRIX_PRODUCT_OMEGA_MIN && abs_w <= MATRIX_PRODUCT_OMEGA_MAX;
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
        const double omega = mpt_quadratic_form(M, z) / z0;
        return mpt_passes_regime_guardrail(omega);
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
            // Right-multiply K by Givens rotation G_{idx, idx+1}(theta_idx): affects only columns idx and idx+1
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
        // omega_0 = +0.363168
        {
            {0.08 * numbers::pi, -0.08 * numbers::pi, 0.05 * numbers::pi,  0.06 * numbers::pi, -0.05 * numbers::pi, 0.04 * numbers::pi,  0.03 * numbers::pi, -0.04 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi,  0.03 * numbers::pi},
            {0.52, 0.78, 0.95, 1.00, 1.02, 1.04, 1.05, 1.06, 1.06, 1.07, 1.08},
            {0.18, 0.14, 0.11, 0.09, 0.08, 0.07, 0.06, 0.05, 0.04, 0.03, 0.03},
            {0.08, 0.06, 0.05, 0.04, 0.03, 0.03, 0.02, 0.02, 0.02, 0.01}
        },
        // omega_1 = -0.745872
        {
            {0.94 * numbers::pi, -0.08 * numbers::pi, 0.05 * numbers::pi,  0.06 * numbers::pi, -0.05 * numbers::pi, 0.04 * numbers::pi,  0.03 * numbers::pi, -0.04 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi,  0.03 * numbers::pi},
            {1.15, 1.08, 1.02, 1.00, 0.99, 0.98, 0.98, 0.98, 0.97, 0.97, 0.97},
            {0.18, 0.14, 0.11, 0.09, 0.08, 0.07, 0.06, 0.05, 0.04, 0.03, 0.03},
            {0.08, 0.06, 0.05, 0.04, 0.03, 0.03, 0.02, 0.02, 0.02, 0.01}
        },
        // omega_2 = +1.118133
        {
            {0.00 * numbers::pi,  0.05 * numbers::pi, -0.04 * numbers::pi, 0.06 * numbers::pi, -0.05 * numbers::pi, 0.04 * numbers::pi, -0.03 * numbers::pi,  0.04 * numbers::pi, -0.03 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi},
            {1.72, 1.22, 1.06, 1.00, 0.96, 0.94, 0.93, 0.92, 0.92, 0.91, 0.91},
            {0.18, 0.14, 0.11, 0.09, 0.08, 0.07, 0.06, 0.05, 0.04, 0.03, 0.03},
            {0.08, 0.06, 0.05, 0.04, 0.03, 0.03, 0.02, 0.02, 0.02, 0.01}
        },
        // omega_3 = -1.520625
        {
            {0.94 * numbers::pi,  0.10 * numbers::pi,  0.07 * numbers::pi, -0.05 * numbers::pi, 0.04 * numbers::pi, -0.04 * numbers::pi, 0.05 * numbers::pi, -0.03 * numbers::pi, 0.04 * numbers::pi, -0.03 * numbers::pi,  0.02 * numbers::pi},
            {2.35, 1.35, 1.10, 1.00, 0.92, 0.90, 0.89, 0.88, 0.88, 0.87, 0.87},
            {0.18, 0.14, 0.11, 0.09, 0.08, 0.07, 0.06, 0.05, 0.04, 0.03, 0.03},
            {0.08, 0.06, 0.05, 0.04, 0.03, 0.03, 0.02, 0.02, 0.02, 0.01}
        },
        // omega_4 = +1.898218
        {
            {0.08 * numbers::pi,  0.05 * numbers::pi, -0.04 * numbers::pi, 0.06 * numbers::pi, -0.05 * numbers::pi, 0.04 * numbers::pi, -0.03 * numbers::pi,  0.04 * numbers::pi, -0.03 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi},
            {3.65, 1.60, 1.18, 1.00, 0.86, 0.84, 0.83, 0.82, 0.82, 0.81, 0.81},
            {-0.15, 0.12, -0.10, 0.08, -0.06, 0.05, -0.04, 0.04, -0.03, 0.03, -0.02},
            {-0.06, 0.05, -0.04, 0.03, -0.03, 0.02, -0.02, 0.02, -0.01, 0.01}
        },
        // omega_5 = -2.329864
        {
            {0.94 * numbers::pi, -0.08 * numbers::pi, 0.05 * numbers::pi,  0.06 * numbers::pi, -0.05 * numbers::pi, 0.04 * numbers::pi,  0.03 * numbers::pi, -0.04 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi,  0.03 * numbers::pi},
            {3.65, 1.60, 1.18, 1.00, 0.86, 0.84, 0.83, 0.82, 0.82, 0.81, 0.81},
            {0.18, 0.14, 0.11, 0.09, 0.08, 0.07, 0.06, 0.05, 0.04, 0.03, 0.03},
            {0.08, 0.06, 0.05, 0.04, 0.03, 0.03, 0.02, 0.02, 0.02, 0.01}
        },
        // omega_6 = +2.671686
        {
            {0.00 * numbers::pi, -0.08 * numbers::pi, 0.05 * numbers::pi,  0.06 * numbers::pi, -0.05 * numbers::pi, 0.04 * numbers::pi,  0.03 * numbers::pi, -0.04 * numbers::pi, 0.03 * numbers::pi, -0.02 * numbers::pi,  0.03 * numbers::pi},
            {4.25, 1.72, 1.20, 1.00, 0.84, 0.82, 0.81, 0.80, 0.80, 0.79, 0.79},
            {0.18, 0.14, 0.11, 0.09, 0.08, 0.07, 0.06, 0.05, 0.04, 0.03, 0.03},
            {0.08, 0.06, 0.05, 0.04, 0.03, 0.03, 0.02, 0.02, 0.02, 0.01}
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

    constexpr auto generate_matrix_product_kappas() {
        array<double, MATRIX_PRODUCT_MATRICES_COUNT> kappas{};
        for (size_t j = 0; j < static_cast<size_t>(MATRIX_PRODUCT_MATRICES_COUNT); ++j) {
            kappas[j] = mpt_quadratic_form(MATRIX_PRODUCT_MATRICES[j], MATRIX_PRODUCT_Z);
        }
        return kappas;
    }

    constexpr auto generate_matrix_product_omegas() {
        array<double, MATRIX_PRODUCT_MATRICES_COUNT> omegas{};
        for (size_t j = 0; j < static_cast<size_t>(MATRIX_PRODUCT_MATRICES_COUNT); ++j) {
            omegas[j] = mpt_quadratic_form(MATRIX_PRODUCT_MATRICES[j], MATRIX_PRODUCT_Z) / MATRIX_PRODUCT_Z0;
        }
        return omegas;
    }

    constexpr auto generate_matrix_product_norms() {
        array<double, MATRIX_PRODUCT_MATRICES_COUNT> norms{};
        for (size_t j = 0; j < static_cast<size_t>(MATRIX_PRODUCT_MATRICES_COUNT); ++j) {
            const double omega = mpt_quadratic_form(MATRIX_PRODUCT_MATRICES[j], MATRIX_PRODUCT_Z) / MATRIX_PRODUCT_Z0;
            norms[j] = ce_sqrt(mpt_abs(omega) / (2.0 * numbers::pi));
        }
        return norms;
    }

    inline constexpr array<double, MATRIX_PRODUCT_MATRICES_COUNT> MATRIX_PRODUCT_KAPPAS = generate_matrix_product_kappas();
    inline constexpr array<double, MATRIX_PRODUCT_MATRICES_COUNT> MATRIX_PRODUCT_OMEGAS = generate_matrix_product_omegas();
    inline constexpr array<double, MATRIX_PRODUCT_MATRICES_COUNT> MATRIX_PRODUCT_NORMS  = generate_matrix_product_norms();

    constexpr bool validate_matrix_product_dictionary() noexcept {
        if (MATRIX_PRODUCT_A == 0.0 || MATRIX_PRODUCT_Z0 == 0.0 || mpt_abs(MATRIX_PRODUCT_A) == mpt_abs(MATRIX_PRODUCT_B)) {
            return false;
        }
        for (size_t j = 0; j < static_cast<size_t>(MATRIX_PRODUCT_MATRICES_COUNT); ++j) {
            if (!mpt_passes_guardrails(MATRIX_PRODUCT_MATRICES[j], MATRIX_PRODUCT_Z, MATRIX_PRODUCT_Z0)) {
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

    static_assert(validate_matrix_product_dictionary(), "MATRIX_PRODUCT_MATRICES must be unimodular in SL(12, R) and satisfy both MPT guardrails.");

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
