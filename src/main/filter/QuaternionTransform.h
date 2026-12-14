#ifndef __QUATERNION_TRANSFORM_H__
#define __QUATERNION_TRANSFORM_H__

#include "Filter.h"
#include "GeneralFractionalPacket.h"
#include "MatrixProductPacket.h"
#include "PrimeRatioTransform.h"
#include "PDEAndMatrixTransform.h"
#include "stats/averages.h"
#include "stats/probability.h"
#include "data/slice.h"
#include <Eigen/Core>
#include <algorithm>
#include <array>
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

    // =========================================================================
    // Quaternion Algebra over H (QuaternionTransform.md)
    // =========================================================================

    /// Element q = a + b*i + c*j + d*k in the quaternion division ring H.
    struct Quaternion {
        double a = 0.0;
        double b = 0.0;
        double c = 0.0;
        double d = 0.0;

        constexpr Quaternion() noexcept = default;
        constexpr Quaternion(double a_, double b_, double c_, double d_) noexcept
            : a(a_), b(b_), c(c_), d(d_) {}
        constexpr explicit Quaternion(double scalar) noexcept
            : a(scalar), b(0.0), c(0.0), d(0.0) {}

        [[nodiscard]] constexpr Quaternion conj() const noexcept {
            return Quaternion(a, -b, -c, -d);
        }

        [[nodiscard]] constexpr double norm_sq() const noexcept {
            return a * a + b * b + c * c + d * d;
        }

        [[nodiscard]] double norm() const noexcept {
            return sqrt(norm_sq());
        }

        [[nodiscard]] constexpr double vec_norm_sq() const noexcept {
            return b * b + c * c + d * d;
        }

        [[nodiscard]] bool is_finite() const noexcept {
            return isfinite(a) && isfinite(b) && isfinite(c) && isfinite(d);
        }

        [[nodiscard]] constexpr Quaternion inv() const noexcept {
            const double n2 = norm_sq();
            if (n2 <= 0.0) {
                return Quaternion(0.0, 0.0, 0.0, 0.0);
            }
            const double inv_n2 = 1.0 / n2;
            return Quaternion(a * inv_n2, -b * inv_n2, -c * inv_n2, -d * inv_n2);
        }

        [[nodiscard]] constexpr Quaternion operator-() const noexcept {
            return Quaternion(-a, -b, -c, -d);
        }

        [[nodiscard]] constexpr Quaternion operator+(const Quaternion & rhs) const noexcept {
            return Quaternion(a + rhs.a, b + rhs.b, c + rhs.c, d + rhs.d);
        }

        [[nodiscard]] constexpr Quaternion operator-(const Quaternion & rhs) const noexcept {
            return Quaternion(a - rhs.a, b - rhs.b, c - rhs.c, d - rhs.d);
        }

        [[nodiscard]] constexpr Quaternion operator*(double s) const noexcept {
            return Quaternion(a * s, b * s, c * s, d * s);
        }

        /// Non-commutative Hamilton product q1 * q2.
        [[nodiscard]] constexpr Quaternion operator*(const Quaternion & rhs) const noexcept {
            return Quaternion(
                a * rhs.a - b * rhs.b - c * rhs.c - d * rhs.d,
                a * rhs.b + b * rhs.a + c * rhs.d - d * rhs.c,
                a * rhs.c - b * rhs.d + c * rhs.a + d * rhs.b,
                a * rhs.d + b * rhs.c - c * rhs.b + d * rhs.a
            );
        }

        constexpr Quaternion & operator+=(const Quaternion & rhs) noexcept {
            a += rhs.a; b += rhs.b; c += rhs.c; d += rhs.d;
            return *this;
        }

        constexpr Quaternion & operator-=(const Quaternion & rhs) noexcept {
            a -= rhs.a; b -= rhs.b; c -= rhs.c; d -= rhs.d;
            return *this;
        }
    };

    [[nodiscard]] constexpr Quaternion operator*(double s, const Quaternion & q) noexcept {
        return q * s;
    }

    /// Basis units e_0 = 1, e_1 = i, e_2 = j, e_3 = k.
    inline constexpr array<Quaternion, 4> QUATERNION_BASIS = {{
        Quaternion(1.0, 0.0, 0.0, 0.0),
        Quaternion(0.0, 1.0, 0.0, 0.0),
        Quaternion(0.0, 0.0, 1.0, 0.0),
        Quaternion(0.0, 0.0, 0.0, 1.0)
    }};

    /// Isomorphic embedding C -> C_u subset H: x + i*y |-> x + y*u for unit pure u in S^2.
    [[nodiscard]] constexpr Quaternion embed_complex_on_axis(
        const complex<double> & z,
        const Quaternion & u
    ) noexcept {
        return Quaternion(z.real(), z.imag() * u.b, z.imag() * u.c, z.imag() * u.d);
    }

    /// Quaternion exponential exp(phi * u) = cos(phi) + u * sin(phi) for unit pure u in S^2.
    [[nodiscard]] inline Quaternion quat_exp_axis(double phi, const Quaternion & u) noexcept {
        const double c_val = cos(phi);
        const double s_val = sin(phi);
        return Quaternion(c_val, s_val * u.b, s_val * u.c, s_val * u.d);
    }

    /// Compile-time unit pure quaternion axes on S^2 for multi-axis quaternion packet dictionaries.
    constexpr double QUAT_INV_SQRT2 = 1.0 / ce_sqrt(2.0);
    constexpr double QUAT_INV_SQRT3 = 1.0 / ce_sqrt(3.0);

    inline constexpr Quaternion QUAT_AXIS_ANCHOR(0.0, 1.0, 0.0, 0.0); // u_anchor = i

    inline constexpr array<Quaternion, PRIME_RATIO_MATRICES_COUNT> QUATERNION_DICTIONARY_AXES = {{
        Quaternion(0.0,  1.0,             0.0,             0.0),            // u_0 = i
        Quaternion(0.0,  0.0,             1.0,             0.0),            // u_1 = j
        Quaternion(0.0,  0.0,             0.0,             1.0),            // u_2 = k
        Quaternion(0.0,  QUAT_INV_SQRT3,  QUAT_INV_SQRT3,  QUAT_INV_SQRT3), // u_3 = (i+j+k)/sqrt(3)
        Quaternion(0.0,  QUAT_INV_SQRT3, -QUAT_INV_SQRT3,  QUAT_INV_SQRT3), // u_4 = (i-j+k)/sqrt(3)
        Quaternion(0.0,  QUAT_INV_SQRT3,  QUAT_INV_SQRT3, -QUAT_INV_SQRT3), // u_5 = (i+j-k)/sqrt(3)
        Quaternion(0.0, -QUAT_INV_SQRT3,  QUAT_INV_SQRT3,  QUAT_INV_SQRT3), // u_6 = (-i+j+k)/sqrt(3)
        Quaternion(0.0,  QUAT_INV_SQRT2,  QUAT_INV_SQRT2,  0.0),            // u_7 = (i+j)/sqrt(2)
        Quaternion(0.0,  0.0,             QUAT_INV_SQRT2,  QUAT_INV_SQRT2)  // u_8 = (j+k)/sqrt(2)
    }};

    constexpr bool validate_quaternion_axes() noexcept {
        if (mpt_abs(QUAT_AXIS_ANCHOR.a) > 1e-15 || mpt_abs(QUAT_AXIS_ANCHOR.norm_sq() - 1.0) > 1e-14) {
            return false;
        }
        for (size_t idx = 0; idx < QUATERNION_DICTIONARY_AXES.size(); ++idx) {
            const Quaternion & u = QUATERNION_DICTIONARY_AXES[idx];
            if (mpt_abs(u.a) > 1e-15 || mpt_abs(u.norm_sq() - 1.0) > 1e-14) {
                return false;
            }
            const Quaternion u2 = u * u;
            if (mpt_abs(u2.a + 1.0) > 1e-14 || mpt_abs(u2.vec_norm_sq()) > 1e-14) {
                return false;
            }
        }
        return true;
    }

    static_assert(validate_quaternion_axes(), "All quaternion transform axes must be pure unit quaternions satisfying u^2 = -1.");

    /// Cayley-Dickson complex adjoint map chi: H^{m x n} -> C^{2m x 2n} for isometric QR solving.
    /// Writes Q = A + B*j with A = (a + b*i), B = (c + d*i) => chi(Q) = [A, B; -conj(B), conj(A)].
    Eigen::MatrixXcd quaternion_complex_adjoint(
        const vector<Quaternion> & mat_row_major,
        size_t rows,
        size_t cols
    );

    Eigen::VectorXcd quaternion_vector_adjoint(const vector<Quaternion> & vec);

    /// Recover q = (a + b*i) + (c + d*i)*j from the first column of chi(q) = [A; -conj(B)].
    vector<Quaternion> quaternion_vector_from_adjoint(const Eigen::VectorXcd & chi_vec);

    // =========================================================================
    // Constants & Solving Modes (QuaternionTransform.md)
    // =========================================================================

    constexpr int QUAT_UNSOLVABLE               = -1;
    constexpr int QUAT_MORE_DATA                = 0;
    constexpr int QUAT_SOLVED                   = 1;
    constexpr int QUAT_CHANNELS                 = 4; // (close, gap, upper_wick, lower_wick)
    constexpr int QUAT_PDE_TERMS                = 4; // (A, B, C, D)
    constexpr int QUAT_SCALE_WINDOW             = 360;
    constexpr double QUAT_R2_THRESHOLD          = R2_THRESHOLD;
    constexpr double QUAT_RIDGE_LAMBDA          = PDE_MT_RIDGE_LAMBDA; // 1e-6

    // Pure Packet Dimensions
    constexpr int QUAT_LCT_ATOMS                = GENERAL_MATRICES_COUNT;        // n = 7
    constexpr int QUAT_LCT_SYS_ROWS             = QUAT_LCT_ATOMS + 1;            // m_rows = 8 (56-bar window)
    constexpr int QUAT_MPT_ATOMS                = MATRIX_PRODUCT_MATRICES_COUNT; // n = 7
    constexpr int QUAT_MPT_SYS_ROWS             = QUAT_MPT_ATOMS + 1;            // m_rows = 8 (56-bar window)
    constexpr int QUAT_PRT_ATOMS                = PRIME_RATIO_MATRICES_COUNT;    // n = 9
    constexpr int QUAT_PRT_SYS_ROWS             = QUAT_PRT_ATOMS + 2;            // m_rows = 11 (99-bar window)

    // PDE-Packet Dimensions (QuaternionTransform.md: each H row supplies 4 real equations)
    constexpr int QUAT_PDE_MPT_ATOMS            = MATRIX_PRODUCT_MATRICES_COUNT; // n = 7
    constexpr int QUAT_PDE_MPT_MODE1_ROWS       = QUAT_PDE_MPT_ATOMS + 2;        // m_rows = 9  (36x32 real, df_res = 4 real, 63-bar window)
    constexpr int QUAT_PDE_MPT_MODE2_ROWS       = QUAT_PDE_MPT_ATOMS + 5;        // m_rows = 12 (24x22 C via chi, df_res = 4 real, 84-bar window)
    constexpr int QUAT_PDE_PRT_ATOMS            = PRIME_RATIO_MATRICES_COUNT;    // n = 9
    constexpr int QUAT_PDE_PRT_COMPACT_ATOMS    = 7;
    constexpr int QUAT_PDE_PRT_MODE1_ROWS       = QUAT_PDE_PRT_ATOMS + 2;        // m_rows = 11 (44x40 real, df_res = 4 real, 99-bar window)
    constexpr int QUAT_PDE_PRT_MODE2_ROWS       = QUAT_PDE_PRT_ATOMS + 5;        // m_rows = 14 (28x26 C via chi, df_res = 4 real, 126-bar window)

    enum class QuaternionPDESolveMode {
        MIXED_REAL_PDE_QUATERNION_PACKET, // Mode 1 (Recommended): theta in R^4, alpha in H^n, 4*m_rows x (4n + 4) real QR
        FULL_QUATERNION_DISPERSIVE        // Mode 2 (Optional):    theta in H^4, alpha in H^n, 2*m_rows x 2(n+4) complex chi QR
    };

    /// Joint evaluation of M^u[u](x), M^u[\partial_x u](x), M^u[\partial_{xx} u](x) in H.
    struct QuaternionMTransformDerivatives {
        Quaternion val;
        Quaternion dx;
        Quaternion dxx;
    };

    /// 4-channel standardized density parameters at a single bar.
    struct QuaternionChannelParams {
        array<bool, QUAT_CHANNELS> active = {false, false, false, false};
        array<double, QUAT_CHANNELS> μ = {0.0, 0.0, 0.0, 0.0};
        array<double, QUAT_CHANNELS> σ = {0.0, 0.0, 0.0, 0.0};
        array<double, QUAT_CHANNELS> α = {0.0, 0.0, 0.0, 0.0};
        array<double, QUAT_CHANNELS> β = {0.0, 0.0, 0.0, 0.0};
        array<bool, QUAT_CHANNELS> is_nig = {false, false, false, false};
    };

    // =========================================================================
    // Direct Quaternion Transform Primitives (QFT, QLCT, QMPT, QPRT)
    // =========================================================================

    Quaternion eval_quaternion_qft(
        const QuaternionChannelParams & ch,
        const Quaternion & axis_u,
        double x
    );

    Quaternion eval_quaternion_lct(
        size_t lct_index,
        const QuaternionChannelParams & ch,
        const Quaternion & axis_u,
        double x
    );

    Quaternion eval_quaternion_mpt(
        size_t mpt_index,
        const QuaternionChannelParams & ch,
        const Quaternion & axis_u,
        double x
    );

    Quaternion eval_quaternion_prt(
        size_t prt_index,
        const QuaternionChannelParams & ch,
        const Quaternion & axis_u,
        double x
    );

    Quaternion eval_quaternion_chirp_free_target(
        double beta_rhs,
        double xi_rhs,
        const complex<double> & c_b,
        const QuaternionChannelParams & ch,
        const Quaternion & axis_u,
        double x
    );

    QuaternionMTransformDerivatives eval_quaternion_m_derivs(
        const CanonicalSL2Block & L,
        double xi,
        const complex<double> & c_b,
        const QuaternionChannelParams & ch,
        const Quaternion & axis_u,
        double x
    );

    double invert_quaternion_chirp_free_return(
        const Quaternion & target_b,
        double beta_rhs,
        double xi_rhs,
        const complex<double> & c_b,
        const QuaternionChannelParams & ch_scaled,
        const Quaternion & axis_u,
        double scale_close
    );

    // =========================================================================
    // Per-Symbol 4-Channel OHLC History Tracker
    // =========================================================================

    struct QuaternionSymbolHistory {
        array<vector<double>, QUAT_CHANNELS> r;
        array<vector<double>, QUAT_CHANNELS> μ;
        array<vector<double>, QUAT_CHANNELS> σ;
        size_t last_bar_count = 0;
        double last_close = 0.0;
        bool has_last_close = false;
    };

    // =========================================================================
    // Pure Quaternion Packet Base & Derived Filters (QLCT, QMPT, QPRT)
    // =========================================================================

    class QuaternionPacketCoeff {
        private:
            vector<Quaternion> values_;
            double r_squared_ = 0.0;

        public:
            QuaternionPacketCoeff() = default;
            QuaternionPacketCoeff(vector<Quaternion> values, double r_squared)
                : values_(std::move(values)), r_squared_(r_squared) {}

            [[nodiscard]] double r_squared() const noexcept { return r_squared_; }
            [[nodiscard]] const vector<Quaternion> & values() const noexcept { return values_; }
            [[nodiscard]] bool valid(size_t expected_atoms) const noexcept;
    };

    class QuaternionPacketBase : public Filter {
        protected:
            size_t atoms_count_;
            size_t sys_rows_;
            bool is_hyperbolic_;
            double ridge_lambda_;
            Quaternion rhs_axis_;
            vector<Quaternion> atom_axes_;
            vector<double> atom_omegas_;
            vector<double> atom_weyl_shifts_;
            unordered_map<string, QuaternionSymbolHistory> history_;
            unordered_map<string, vector<Quaternion>> prev_alpha_;
            QuaternionPacketCoeff coeff_;

            virtual Quaternion eval_atom(
                size_t col,
                const QuaternionChannelParams & ch,
                double x
            ) const = 0;

            int solve_packet_system(
                const vector<Quaternion> & X_row_major,
                const vector<Quaternion> & y_rhs,
                vector<Quaternion> & alpha_out,
                double & r_squared_out
            ) const;

            void append_symbol_observation(const Signal & signal, QuaternionSymbolHistory & hist);

        public:
            QuaternionPacketBase(
                size_t atoms_count,
                size_t sys_rows,
                bool is_hyperbolic,
                double ridge_lambda,
                const Quaternion & rhs_axis,
                const vector<Quaternion> & atom_axes,
                const vector<double> & atom_omegas,
                const vector<double> & atom_weyl_shifts
            );

            vector<events::Signal> process_signals(const vector<events::Signal> & signals) override;

            [[nodiscard]] size_t atoms_count() const noexcept { return atoms_count_; }
            [[nodiscard]] size_t sys_rows() const noexcept { return sys_rows_; }
            [[nodiscard]] const QuaternionPacketCoeff & last_coeff() const noexcept { return coeff_; }
    };

    // 1. QLCT Packet Filters (SL(2, R), n = 7, m_rows = 8)
    class GaussianQuaternionGeneralPacket : public QuaternionPacketBase {
        protected:
            Quaternion eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const override;
        public:
            explicit GaussianQuaternionGeneralPacket(double ridge_lambda = QUAT_RIDGE_LAMBDA);
    };

    class HyperbolicQuaternionGeneralPacket : public QuaternionPacketBase {
        protected:
            Quaternion eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const override;
        public:
            explicit HyperbolicQuaternionGeneralPacket(double ridge_lambda = QUAT_RIDGE_LAMBDA);
    };

    // 2. QMPT Packet Filters (SL(16, R), binomial z, n = 7, m_rows = 8)
    class GaussianQuaternionMatrixProductPacket : public QuaternionPacketBase {
        protected:
            Quaternion eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const override;
        public:
            explicit GaussianQuaternionMatrixProductPacket(double ridge_lambda = QUAT_RIDGE_LAMBDA);
    };

    class HyperbolicQuaternionMatrixProductPacket : public QuaternionPacketBase {
        protected:
            Quaternion eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const override;
        public:
            explicit HyperbolicQuaternionMatrixProductPacket(double ridge_lambda = QUAT_RIDGE_LAMBDA);
    };

    // 3. QPRT Packet Filters (SL(20, R), prime-ratio y, n = 9, m_rows = 11)
    class GaussianQuaternionPrimeRatioPacket : public QuaternionPacketBase {
        protected:
            Quaternion eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const override;
        public:
            explicit GaussianQuaternionPrimeRatioPacket(double ridge_lambda = QUAT_RIDGE_LAMBDA);
    };

    class HyperbolicQuaternionPrimeRatioPacket : public QuaternionPacketBase {
        protected:
            Quaternion eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const override;
        public:
            explicit HyperbolicQuaternionPrimeRatioPacket(double ridge_lambda = QUAT_RIDGE_LAMBDA);
    };

    // =========================================================================
    // Quaternion Matrix Product & Prime Ratio PDE Packets (QMPT-PDE, QPRT-PDE)
    // =========================================================================

    class QuaternionPDEMatrixTransformCoeff {
        private:
            array<Quaternion, QUAT_PDE_TERMS> pde_theta_;
            vector<Quaternion> packet_alpha_;
            double r_squared_ = 0.0;
            double pde_energy_share_ = 0.0;
            QuaternionPDESolveMode solve_mode_ = QuaternionPDESolveMode::MIXED_REAL_PDE_QUATERNION_PACKET;

        public:
            QuaternionPDEMatrixTransformCoeff() = default;
            QuaternionPDEMatrixTransformCoeff(
                const array<Quaternion, QUAT_PDE_TERMS> & pde_theta,
                vector<Quaternion> packet_alpha,
                double r_squared,
                double pde_energy_share,
                QuaternionPDESolveMode solve_mode
            );

            [[nodiscard]] double r_squared() const noexcept { return r_squared_; }
            [[nodiscard]] double pde_energy_share() const noexcept { return pde_energy_share_; }
            [[nodiscard]] QuaternionPDESolveMode solve_mode() const noexcept { return solve_mode_; }
            [[nodiscard]] const array<Quaternion, QUAT_PDE_TERMS> & pde_theta() const noexcept { return pde_theta_; }
            [[nodiscard]] const vector<Quaternion> & packet_alpha() const noexcept { return packet_alpha_; }

            [[nodiscard]] Quaternion A() const noexcept { return pde_theta_[0]; }
            [[nodiscard]] Quaternion B() const noexcept { return pde_theta_[1]; }
            [[nodiscard]] Quaternion C() const noexcept { return pde_theta_[2]; }
            [[nodiscard]] Quaternion D() const noexcept { return pde_theta_[3]; }

            /// Physical PDE stability checks on scalar parts: Sc(B) <= 0 and Sc(C) > 0.
            [[nodiscard]] bool is_damped() const noexcept { return pde_theta_[1].a <= 0.0; }
            [[nodiscard]] bool is_diffusive() const noexcept { return pde_theta_[2].a > 0.0; }
            [[nodiscard]] bool is_physically_stable() const noexcept { return is_damped() && is_diffusive(); }
            [[nodiscard]] bool valid(size_t expected_atoms) const noexcept;
    };

    class QuaternionPDETransformBase : public Filter {
        protected:
            size_t atoms_count_;
            size_t sys_rows_;
            bool is_hyperbolic_;
            QuaternionPDESolveMode solve_mode_;
            double ridge_lambda_;
            CanonicalSL2Block pde_block_;
            double pde_xi_;
            complex<double> pde_c_;
            CanonicalSL2Block rhs_block_;
            double rhs_xi_;
            complex<double> rhs_c_;
            Quaternion anchor_axis_;
            vector<Quaternion> atom_axes_;
            vector<double> atom_omegas_;
            vector<double> atom_weyl_shifts_;
            unordered_map<string, QuaternionSymbolHistory> history_;
            unordered_map<string, vector<Quaternion>> prev_state_;
            QuaternionPDEMatrixTransformCoeff coeff_;

            virtual Quaternion eval_atom(
                size_t col,
                const QuaternionChannelParams & ch,
                double x
            ) const = 0;

            int solve_pde_system(
                const vector<Quaternion> & W_row_major,
                const vector<Quaternion> & P_row_major,
                const vector<Quaternion> & b_rhs,
                array<Quaternion, QUAT_PDE_TERMS> & theta_out,
                vector<Quaternion> & alpha_out,
                double & r_squared_out,
                double & pde_share_out
            ) const;

            void append_symbol_observation(const Signal & signal, QuaternionSymbolHistory & hist);

        public:
            QuaternionPDETransformBase(
                size_t atoms_count,
                size_t sys_rows,
                bool is_hyperbolic,
                QuaternionPDESolveMode solve_mode,
                double ridge_lambda,
                const CanonicalSL2Block & pde_block,
                double pde_xi,
                const CanonicalSL2Block & rhs_block,
                double rhs_xi,
                const Quaternion & anchor_axis,
                const vector<Quaternion> & atom_axes,
                const vector<double> & atom_omegas,
                const vector<double> & atom_weyl_shifts
            );

            vector<events::Signal> process_signals(const vector<events::Signal> & signals) override;

            [[nodiscard]] size_t atoms_count() const noexcept { return atoms_count_; }
            [[nodiscard]] size_t sys_rows() const noexcept { return sys_rows_; }
            [[nodiscard]] QuaternionPDESolveMode solve_mode() const noexcept { return solve_mode_; }
            [[nodiscard]] double ridge_lambda() const noexcept { return ridge_lambda_; }
            [[nodiscard]] const QuaternionPDEMatrixTransformCoeff & last_coeff() const noexcept { return coeff_; }
    };

    // 4. General Case: QMPT-PDE (SL(16, R), binomial z, n = 7)
    class GaussianQuaternionPDEMatrixProductTransform : public QuaternionPDETransformBase {
        protected:
            Quaternion eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const override;
        public:
            explicit GaussianQuaternionPDEMatrixProductTransform(
                QuaternionPDESolveMode solve_mode = QuaternionPDESolveMode::MIXED_REAL_PDE_QUATERNION_PACKET,
                double ridge_lambda = QUAT_RIDGE_LAMBDA,
                const MatrixMxM & pde_matrix = PDE_MPT_RHS_MATRIX,
                const MatrixMxM & rhs_matrix = PDE_MPT_RHS_MATRIX
            );
    };

    class HyperbolicQuaternionPDEMatrixProductTransform : public QuaternionPDETransformBase {
        protected:
            Quaternion eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const override;
        public:
            explicit HyperbolicQuaternionPDEMatrixProductTransform(
                QuaternionPDESolveMode solve_mode = QuaternionPDESolveMode::MIXED_REAL_PDE_QUATERNION_PACKET,
                double ridge_lambda = QUAT_RIDGE_LAMBDA,
                const MatrixMxM & pde_matrix = PDE_MPT_RHS_MATRIX,
                const MatrixMxM & rhs_matrix = PDE_MPT_RHS_MATRIX
            );
    };

    // 5. Specialization Case: QPRT-PDE (SL(20, R), prime-ratio y, n = 9 or compact n = 7)
    class GaussianQuaternionPDEPrimeRatioTransform : public QuaternionPDETransformBase {
        protected:
            Quaternion eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const override;
        public:
            explicit GaussianQuaternionPDEPrimeRatioTransform(
                QuaternionPDESolveMode solve_mode = QuaternionPDESolveMode::MIXED_REAL_PDE_QUATERNION_PACKET,
                size_t atoms_count = static_cast<size_t>(QUAT_PDE_PRT_ATOMS),
                double ridge_lambda = QUAT_RIDGE_LAMBDA,
                const PrimeRatioMatrix & pde_matrix = PDE_PRT_RHS_MATRIX,
                const PrimeRatioMatrix & rhs_matrix = PDE_PRT_RHS_MATRIX
            );
    };

    class HyperbolicQuaternionPDEPrimeRatioTransform : public QuaternionPDETransformBase {
        protected:
            Quaternion eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const override;
        public:
            explicit HyperbolicQuaternionPDEPrimeRatioTransform(
                QuaternionPDESolveMode solve_mode = QuaternionPDESolveMode::MIXED_REAL_PDE_QUATERNION_PACKET,
                size_t atoms_count = static_cast<size_t>(QUAT_PDE_PRT_ATOMS),
                double ridge_lambda = QUAT_RIDGE_LAMBDA,
                const PrimeRatioMatrix & pde_matrix = PDE_PRT_RHS_MATRIX,
                const PrimeRatioMatrix & rhs_matrix = PDE_PRT_RHS_MATRIX
            );
    };

} // namespace filter

#endif
