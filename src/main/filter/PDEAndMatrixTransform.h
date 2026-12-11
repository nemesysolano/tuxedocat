#ifndef __PDE_MATRIX_TRANSFORM_H__
#define __PDE_MATRIX_TRANSFORM_H__

#include "Filter.h"
#include "GeneralFractionalPacket.h"
#include "MatrixProductPacket.h"
#include "PrimeRatioTransform.h"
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
    // =========================================================================
    // Formulation C: Coupled M-Domain PDE + Extended Metaplectic Packet Constants
    // =========================================================================
    constexpr int PDE_MT_PDE_TERMS            = 4;     // Linear Telegrapher / Fokker-Planck core: (A, B, C, D)
    constexpr int PDE_MT_UNSOLVABLE           = -1;
    constexpr int PDE_MT_MORE_DATA            = 0;
    constexpr int PDE_MT_SOLVED               = 1;
    constexpr int PDE_MT_SCALE_WINDOW         = 360;   // Slow-window standard deviation lookback Ns
    constexpr double PDE_MT_R2_THRESHOLD      = R2_THRESHOLD;  // Strict coherence gate R^2 > 0.95
    constexpr double PDE_MT_RIDGE_LAMBDA      = 1e-6;  // Light Ridge stabilization for augmented QR (optimal PF & R^2 pass rate)

    // General Case (MatrixProductTransform.md): SL(16, R), binomial vector z in R^16, n = 7 atoms
    constexpr int PDE_MPT_ATOMS               = MATRIX_PRODUCT_MATRICES_COUNT; // n = 7
    constexpr int PDE_MPT_SYS_ROWS            = PDE_MPT_ATOMS + 4;             // m_rows = 11 (22x18 real-stacked, df_res = 4 real, 77-bar window)
    constexpr int PDE_MPT_COMPLEX_SYS_ROWS    = PDE_MPT_ATOMS + 6;             // m_rows = 13 (13x11 complex, df_res = 2 complex, 91-bar window)
    constexpr int PDE_MPT_LOOKBACK_WINDOW     = std::max(
        PDE_MPT_COMPLEX_SYS_ROWS * PDE_MPT_ATOMS + static_cast<int>(MIN_FILTER_BARS),
        PDE_MT_SCALE_WINDOW
    );

    // Specialization Case (PrimeRatioTransform.md): SL(20, R), prime-ratio vector y in R_{>0}^20, n = 9 atoms (or compact n = 7)
    constexpr int PDE_PRT_ATOMS               = PRIME_RATIO_MATRICES_COUNT;    // n = 9
    constexpr int PDE_PRT_COMPACT_ATOMS       = 7;                             // Compact lower-latency variant n = 7 (77-bar window)
    constexpr int PDE_PRT_SYS_ROWS            = PDE_PRT_ATOMS + 4;             // m_rows = 13 (26x22 real-stacked, df_res = 4 real, 117-bar window)
    constexpr int PDE_PRT_COMPLEX_SYS_ROWS    = PDE_PRT_ATOMS + 6;             // m_rows = 15 (15x13 complex, df_res = 2 complex, 135-bar window)
    constexpr int PDE_PRT_COMPACT_SYS_ROWS    = PDE_PRT_COMPACT_ATOMS + 4;     // m_rows = 11 (22x18 real-stacked, df_res = 4 real, 77-bar window)
    constexpr int PDE_PRT_LOOKBACK_WINDOW     = std::max(
        PDE_PRT_COMPLEX_SYS_ROWS * PDE_PRT_ATOMS + static_cast<int>(MIN_FILTER_BARS),
        PDE_MT_SCALE_WINDOW
    );

    static_assert(PDE_MPT_ATOMS >= 3, "Block width n must be >= 3 so Eulerian second time difference is strictly causal inside block 0.");
    static_assert(PDE_PRT_ATOMS >= 3 && PDE_PRT_COMPACT_ATOMS >= 3 && PDE_PRT_COMPACT_ATOMS <= PDE_PRT_ATOMS);

    /// Solving mode for Formulation C:
    /// - MIXED_REAL_PDE_COMPLEX_PACKET (Recommended): theta = (A, B, C, D) in R^4, alpha in C^n, real-stacked 2*m_rows x (2*n + 4).
    /// - FULL_COMPLEX_DISPERSIVE: theta in C^4, alpha in C^n, complex m_rows x (n + 4) (Schrodinger / Ginzburg-Landau dispersive core).
    enum class PDESolveMode {
        MIXED_REAL_PDE_COMPLEX_PACKET,
        FULL_COMPLEX_DISPERSIVE
    };

    /// Construct a unimodular chirp-free target matrix M_rhs in SL(16, R) with leading 2x2 block
    /// [0, beta_rhs; -1/beta_rhs, 0] (alpha_rhs = delta_rhs = 0) and exact Rayleigh-normalized Weyl shift xi_target.
    constexpr MatrixMxM pde_make_chirp_free_target_mpt(
        double beta_rhs = 1.0,
        double xi_target = 0.0,
        const array<double, MATRIX_PRODUCT_DIM> & z = MATRIX_PRODUCT_Z
    ) noexcept {
        MatrixMxM M = mpt_embed_lct(0.0, beta_rhs, -1.0 / beta_rhs, 0.0, z);
        const double denom = z[2] * z[3];
        if (mpt_abs(denom) > 0.0 && xi_target != 0.0) {
            M.m[2][3] += xi_target * (mpt_norm_sq(z) / denom);
        }
        return M;
    }

    /// Construct a unimodular chirp-free target matrix M_rhs in SL(20, R) with leading 2x2 block
    /// [0, beta_rhs; -1/beta_rhs, 0] (alpha_rhs = delta_rhs = 0) and exact Rayleigh-normalized Weyl shift xi_target,
    /// using the interior twin-prime coordinates (y_9, y_{10}) for subspace-decoupled O(1) conditioning.
    constexpr PrimeRatioMatrix pde_make_chirp_free_target_prt(
        double beta_rhs = 1.0,
        double xi_target = 0.0,
        const array<double, PRIME_RATIO_DIM> & y = PRIME_RATIO_Y
    ) noexcept {
        PrimeRatioMatrix M = prt_embed_lct(0.0, beta_rhs, -1.0 / beta_rhs, 0.0, y);
        const double denom = y[8] * y[9];
        if (mpt_abs(denom) > 0.0 && xi_target != 0.0) {
            const double norm = prt_norm(y);
            M.m[8][9] += xi_target * ((norm * norm) / denom);
        }
        return M;
    }

    // Default chirp-free Fourier-limit target & PDE anchor matrices: \iota_v(J_2), \beta = 1, \xi = 0.
    inline constexpr MatrixMxM PDE_MPT_RHS_MATRIX = pde_make_chirp_free_target_mpt(1.0, 0.0);
    inline constexpr CanonicalSL2Block PDE_MPT_RHS_BLOCK = mpt_canonical_sl2(PDE_MPT_RHS_MATRIX);
    inline constexpr double PDE_MPT_RHS_WEYL_SHIFT = mpt_weyl_shift(PDE_MPT_RHS_MATRIX, MATRIX_PRODUCT_Z);
    inline constexpr complex<double> PDE_MPT_RHS_C_PREFACTOR = mpt_c_lct(PDE_MPT_RHS_BLOCK.beta);

    inline constexpr PrimeRatioMatrix PDE_PRT_RHS_MATRIX = pde_make_chirp_free_target_prt(1.0, 0.0);
    inline constexpr CanonicalSL2Block PDE_PRT_RHS_BLOCK = prt_canonical_sl2(PDE_PRT_RHS_MATRIX);
    inline constexpr double PDE_PRT_RHS_WEYL_SHIFT = prt_weyl_shift(PDE_PRT_RHS_MATRIX, PRIME_RATIO_Y);
    inline constexpr complex<double> PDE_PRT_RHS_C_PREFACTOR = mpt_c_lct(PDE_PRT_RHS_BLOCK.beta);

    constexpr bool validate_pde_target_matrices() noexcept {
        if (mpt_abs(mpt_det(PDE_MPT_RHS_MATRIX) - 1.0) > 1e-12) {
            return false;
        }
        if (mpt_abs(PDE_MPT_RHS_BLOCK.alpha) > 1e-15 || mpt_abs(PDE_MPT_RHS_BLOCK.delta) > 1e-15 ||
            mpt_abs(PDE_MPT_RHS_BLOCK.beta - 1.0) > 1e-12 || mpt_abs(PDE_MPT_RHS_WEYL_SHIFT) > 1e-14) {
            return false;
        }
        if (mpt_abs(prt_det(PDE_PRT_RHS_MATRIX) - 1.0) > 1e-12) {
            return false;
        }
        if (mpt_abs(PDE_PRT_RHS_BLOCK.alpha) > 1e-15 || mpt_abs(PDE_PRT_RHS_BLOCK.delta) > 1e-15 ||
            mpt_abs(PDE_PRT_RHS_BLOCK.beta - 1.0) > 1e-12 || mpt_abs(PDE_PRT_RHS_WEYL_SHIFT) > 1e-14) {
            return false;
        }
        return true;
    }

    static_assert(validate_pde_target_matrices(), "Default chirp-free Formulation C target matrices must be unimodular with exact alpha = delta = xi = 0.");

    // =========================================================================
    // Exact M-Domain Differential Operators & Chirp-Free Target Inversion
    // =========================================================================

    /// Joint evaluation of M_{(M_0, v)}[u](x), M_{(M_0, v)}[\partial_x u](x), and M_{(M_0, v)}[\partial_{xx} u](x).
    struct MTransformDerivatives {
        complex<double> val;
        complex<double> dx;
        complex<double> dxx;
    };

    /// Exact O(1) closed-form M-domain transform and 1st/2nd spatial derivatives for Gaussian N(\mu, \sigma^2).
    MTransformDerivatives gaussian_m_transform_and_derivs(
        const CanonicalSL2Block & L,
        double xi,
        const complex<double> & c_b,
        double x,
        double μ,
        double σ
    );

    /// Exact M-domain transform and 1st/2nd spatial derivatives for Hyperbolic NIG(\lambda = -1/2):
    /// - O(1) closed form with zero quadrature on the chirp-free fast path (\alpha_0 = 0, \beta_0 != 0),
    /// - 16-pair symmetric Gauss-Hermite subordinator quadrature for general symplectic anchors (\alpha_0 != 0).
    MTransformDerivatives hyperbolic_m_transform_and_derivs(
        const CanonicalSL2Block & L,
        double xi,
        const complex<double> & c_b,
        double x,
        double μ,
        double σ,
        double α,
        double β
    );

    /// Exact O(1) chirp-free target evaluation M_{(M_rhs, v)}[u](x) (\alpha_rhs = \delta_rhs = 0, \beta_rhs != 0).
    complex<double> gaussian_chirp_free_target(
        double beta_rhs,
        double xi_rhs,
        const complex<double> & c_b,
        double x,
        double μ,
        double σ
    );

    complex<double> hyperbolic_chirp_free_target(
        double beta_rhs,
        double xi_rhs,
        const complex<double> & c_b,
        double x,
        double μ,
        double σ,
        double α,
        double β
    );

    /// Closed-form fidelity-weighted inversion of forward target \hat{b}_fwd -> raw expected return \hat{r}_{t+1}.
    double invert_chirp_free_gaussian_return(
        const complex<double> & target_b,
        double beta_rhs,
        double xi_rhs,
        const complex<double> & c_b,
        double μ_scaled,
        double σ_scaled,
        double scale
    );

    double invert_chirp_free_hyperbolic_return(
        const complex<double> & target_b,
        double beta_rhs,
        double xi_rhs,
        const complex<double> & c_b,
        double μ_scaled,
        double σ_scaled,
        double α_scaled,
        double β_scaled,
        double scale
    );

    // =========================================================================
    // Formulation C Coefficient Container, System Args, and Base Filter Class
    // =========================================================================

    class PDEMatrixTransformCoeff {
        private:
            array<complex<double>, PDE_MT_PDE_TERMS> pde_theta_;
            vector<complex<double>> packet_alpha_;
            double r_squared_;
            double pde_energy_share_;
            PDESolveMode solve_mode_;

        public:
            PDEMatrixTransformCoeff();
            PDEMatrixTransformCoeff(
                const Eigen::Matrix<complex<double>, PDE_MT_PDE_TERMS, 1> & pde_theta,
                const Eigen::VectorXcd & packet_alpha,
                double r_squared,
                double pde_energy_share,
                PDESolveMode solve_mode
            );

            [[nodiscard]] double r_squared() const noexcept { return r_squared_; }
            [[nodiscard]] double pde_energy_share() const noexcept { return pde_energy_share_; }
            [[nodiscard]] PDESolveMode solve_mode() const noexcept { return solve_mode_; }
            [[nodiscard]] const array<complex<double>, PDE_MT_PDE_TERMS> & pde_theta() const noexcept { return pde_theta_; }
            [[nodiscard]] const vector<complex<double>> & packet_alpha() const noexcept { return packet_alpha_; }

            [[nodiscard]] complex<double> A() const noexcept { return pde_theta_[0]; }
            [[nodiscard]] complex<double> B() const noexcept { return pde_theta_[1]; }
            [[nodiscard]] complex<double> C() const noexcept { return pde_theta_[2]; }
            [[nodiscard]] complex<double> D() const noexcept { return pde_theta_[3]; }

            /// Physical PDE stability checks: damping Re(B) <= 0 and forward volatility diffusion Re(C) > 0.
            [[nodiscard]] bool is_damped() const noexcept { return pde_theta_[1].real() <= 0.0; }
            [[nodiscard]] bool is_diffusive() const noexcept { return pde_theta_[2].real() > 0.0; }
            [[nodiscard]] bool is_physically_stable() const noexcept { return is_damped() && is_diffusive(); }

            void map_eigen_coefficients(
                const Eigen::Matrix<complex<double>, PDE_MT_PDE_TERMS, 1> & pde_theta,
                const Eigen::VectorXcd & packet_alpha,
                double r_squared,
                double pde_energy_share,
                PDESolveMode solve_mode
            );

            [[nodiscard]] bool valid(size_t expected_atoms) const noexcept;
    };

    class PDEMatrixTransformArgs {
        private:
            string symbol_;
            Eigen::MatrixXcd W_; // m_rows x 4 complex M-domain PDE block
            Eigen::MatrixXcd P_; // m_rows x n complex multi-scale packet block
            Eigen::VectorXcd b_; // m_rows x 1 chirp-free forward target vector
            double scale_;

        public:
            inline PDEMatrixTransformArgs(
                const string & symbol,
                const Eigen::MatrixXcd & W,
                const Eigen::MatrixXcd & P,
                const Eigen::VectorXcd & b,
                double scale
            ): symbol_(symbol), W_(W), P_(P), b_(b), scale_(scale) {}

            [[nodiscard]] const string & symbol() const noexcept { return symbol_; }
            [[nodiscard]] const Eigen::MatrixXcd & W() const noexcept { return W_; }
            [[nodiscard]] const Eigen::MatrixXcd & P() const noexcept { return P_; }
            [[nodiscard]] const Eigen::VectorXcd & b() const noexcept { return b_; }
            [[nodiscard]] double scale() const noexcept { return scale_; }
    };

    class PDEAndMatrixTransform: public Filter {
        protected:
            size_t atoms_count_;
            size_t sys_rows_;
            PDESolveMode solve_mode_;
            double ridge_lambda_;
            CanonicalSL2Block pde_block_;
            double pde_xi_;
            complex<double> pde_c_;
            CanonicalSL2Block rhs_block_;
            double rhs_xi_;
            complex<double> rhs_c_;
            vector<double> atom_omegas_;
            vector<double> atom_weyl_shifts_;

            unordered_map<string, size_t> initialized_rows_;
            Eigen::Matrix<complex<double>, PDE_MT_PDE_TERMS, 1> eigen_theta_;
            Eigen::VectorXcd eigen_alpha_;
            PDEMatrixTransformCoeff coeff_;
            int min_lookback_;
            unordered_map<string, vector<double>> r_;
            unordered_map<string, vector<double>> μ_;
            unordered_map<string, vector<double>> σ_;
            unordered_map<string, Eigen::VectorXcd> prev_state_;

            virtual int solve_system(const PDEMatrixTransformArgs & args);

            template <typename ArgsFn, typename CdfFn, typename PredFn>
            vector<events::Signal> run_process_signals(
                const vector<events::Signal> & signals,
                ArgsFn && make_args,
                CdfFn && eval_cdf,
                PredFn && eval_pred_return
            );

        public:
            PDEAndMatrixTransform(
                size_t atoms_count,
                size_t sys_rows,
                PDESolveMode solve_mode,
                double ridge_lambda,
                const CanonicalSL2Block & pde_block,
                double pde_xi,
                const CanonicalSL2Block & rhs_block,
                double rhs_xi,
                const vector<double> & atom_omegas,
                const vector<double> & atom_weyl_shifts
            );

            [[nodiscard]] size_t atoms_count() const noexcept { return atoms_count_; }
            [[nodiscard]] size_t sys_rows() const noexcept { return sys_rows_; }
            [[nodiscard]] PDESolveMode solve_mode() const noexcept { return solve_mode_; }
            [[nodiscard]] double ridge_lambda() const noexcept { return ridge_lambda_; }
            [[nodiscard]] const PDEMatrixTransformCoeff & last_coeff() const noexcept { return coeff_; }
    };

    // =========================================================================
    // General Case: Matrix Product PDE Packet (SL(16, R), binomial z, n = 7)
    // =========================================================================

    class GaussianPDEMatrixProductTransform: public PDEAndMatrixTransform {
        public:
            explicit GaussianPDEMatrixProductTransform(
                PDESolveMode solve_mode = PDESolveMode::MIXED_REAL_PDE_COMPLEX_PACKET,
                double ridge_lambda = PDE_MT_RIDGE_LAMBDA,
                const MatrixMxM & pde_matrix = PDE_MPT_RHS_MATRIX,
                const MatrixMxM & rhs_matrix = PDE_MPT_RHS_MATRIX
            );
            vector<events::Signal> process_signals(const vector<events::Signal> & signals) override;
    };

    class HyperbolicPDEMatrixProductTransform: public PDEAndMatrixTransform {
        public:
            explicit HyperbolicPDEMatrixProductTransform(
                PDESolveMode solve_mode = PDESolveMode::MIXED_REAL_PDE_COMPLEX_PACKET,
                double ridge_lambda = PDE_MT_RIDGE_LAMBDA,
                const MatrixMxM & pde_matrix = PDE_MPT_RHS_MATRIX,
                const MatrixMxM & rhs_matrix = PDE_MPT_RHS_MATRIX
            );
            vector<events::Signal> process_signals(const vector<events::Signal> & signals) override;
    };

    optional<PDEMatrixTransformArgs> gaussian_pde_mpt_args(
        const Signal & signal,
        const vector<double> & r_,
        const vector<double> & μ_,
        const vector<double> & σ_,
        size_t sys_rows = static_cast<size_t>(PDE_MPT_SYS_ROWS),
        const CanonicalSL2Block & pde_block = PDE_MPT_RHS_BLOCK,
        double pde_xi = PDE_MPT_RHS_WEYL_SHIFT,
        const CanonicalSL2Block & rhs_block = PDE_MPT_RHS_BLOCK,
        double rhs_xi = PDE_MPT_RHS_WEYL_SHIFT
    );

    optional<PDEMatrixTransformArgs> hyperbolic_pde_mpt_args(
        const Signal & signal,
        const vector<double> & r_,
        const vector<double> & μ_,
        const vector<double> & σ_,
        size_t sys_rows = static_cast<size_t>(PDE_MPT_SYS_ROWS),
        const CanonicalSL2Block & pde_block = PDE_MPT_RHS_BLOCK,
        double pde_xi = PDE_MPT_RHS_WEYL_SHIFT,
        const CanonicalSL2Block & rhs_block = PDE_MPT_RHS_BLOCK,
        double rhs_xi = PDE_MPT_RHS_WEYL_SHIFT
    );

    // =========================================================================
    // Specialization Case: Prime Ratio PDE Packet (SL(20, R), prime y, n = 9 or compact n = 7)
    // =========================================================================

    class GaussianPDEPrimeRatioTransform: public PDEAndMatrixTransform {
        public:
            explicit GaussianPDEPrimeRatioTransform(
                PDESolveMode solve_mode = PDESolveMode::MIXED_REAL_PDE_COMPLEX_PACKET,
                size_t atoms_count = static_cast<size_t>(PDE_PRT_ATOMS),
                double ridge_lambda = PDE_MT_RIDGE_LAMBDA,
                const PrimeRatioMatrix & pde_matrix = PDE_PRT_RHS_MATRIX,
                const PrimeRatioMatrix & rhs_matrix = PDE_PRT_RHS_MATRIX
            );
            vector<events::Signal> process_signals(const vector<events::Signal> & signals) override;
    };

    class HyperbolicPDEPrimeRatioTransform: public PDEAndMatrixTransform {
        public:
            explicit HyperbolicPDEPrimeRatioTransform(
                PDESolveMode solve_mode = PDESolveMode::MIXED_REAL_PDE_COMPLEX_PACKET,
                size_t atoms_count = static_cast<size_t>(PDE_PRT_ATOMS),
                double ridge_lambda = PDE_MT_RIDGE_LAMBDA,
                const PrimeRatioMatrix & pde_matrix = PDE_PRT_RHS_MATRIX,
                const PrimeRatioMatrix & rhs_matrix = PDE_PRT_RHS_MATRIX
            );
            vector<events::Signal> process_signals(const vector<events::Signal> & signals) override;
    };

    optional<PDEMatrixTransformArgs> gaussian_pde_prt_args(
        const Signal & signal,
        const vector<double> & r_,
        const vector<double> & μ_,
        const vector<double> & σ_,
        size_t atoms_count = static_cast<size_t>(PDE_PRT_ATOMS),
        size_t sys_rows = static_cast<size_t>(PDE_PRT_SYS_ROWS),
        const CanonicalSL2Block & pde_block = PDE_PRT_RHS_BLOCK,
        double pde_xi = PDE_PRT_RHS_WEYL_SHIFT,
        const CanonicalSL2Block & rhs_block = PDE_PRT_RHS_BLOCK,
        double rhs_xi = PDE_PRT_RHS_WEYL_SHIFT
    );

    optional<PDEMatrixTransformArgs> hyperbolic_pde_prt_args(
        const Signal & signal,
        const vector<double> & r_,
        const vector<double> & μ_,
        const vector<double> & σ_,
        size_t atoms_count = static_cast<size_t>(PDE_PRT_ATOMS),
        size_t sys_rows = static_cast<size_t>(PDE_PRT_SYS_ROWS),
        const CanonicalSL2Block & pde_block = PDE_PRT_RHS_BLOCK,
        double pde_xi = PDE_PRT_RHS_WEYL_SHIFT,
        const CanonicalSL2Block & rhs_block = PDE_PRT_RHS_BLOCK,
        double rhs_xi = PDE_PRT_RHS_WEYL_SHIFT
    );
}

#endif
