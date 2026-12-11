#include "PDEAndMatrixTransform.h"
#include <Eigen/QR>
#include <algorithm>
#include <limits>
#include <utility>
#include "stats/distributions.h"

using namespace std;
using namespace stats;

namespace filter {
    namespace {
        struct SlowWindowMoments {
            double μ;
            double σ;
            double skewness;
            double excess_kurtosis;
        };

        struct HyperbolicShapeParams {
            double α;
            double β;
            double γ;
        };

        /// 40-point symmetric Gauss-Hermite positive nodes z_q = sqrt(2) x_q > 0 and standard-normal weights w_q = W_q / sqrt(pi) (16 active pairs > 1e-17).
        constexpr size_t NIG_GH_HALF_POINTS = 16;
        constexpr array<double, NIG_GH_HALF_POINTS> NIG_GH_Z_POS = {
            2.46832896022724346e-01,
            7.40870725285930565e-01,
            1.23603200479915842e+00,
            1.73309059063172155e+00,
            2.23285921863487191e+00,
            2.73620834046543138e+00,
            3.24408873299987066e+00,
            3.75755977616898607e+00,
            4.27782615636274954e+00,
            4.80628719209387345e+00,
            5.34460544572008711e+00,
            5.89480567537201861e+00,
            6.45942337758376794e+00,
            7.04173840645382931e+00,
            7.64616376454146174e+00,
            8.27894062365947647e+00,
        };
        constexpr array<double, NIG_GH_HALF_POINTS> NIG_GH_W_POS = {
            1.91059009661990409e-01,
            1.49921111763570813e-01,
            9.21765791700607934e-02,
            4.42745552022768343e-02,
            1.65378441425694106e-02,
            4.77354488182336195e-03,
            1.05587901690181287e-03,
            1.77072928799240333e-04,
            2.22117714324758295e-05,
            2.04889743608146212e-06,
            1.36034242157488005e-07,
            6.32589718854887988e-09,
            1.98911852602776876e-10,
            4.03763858169521132e-12,
            4.96808852919777053e-14,
            3.38985344324832600e-16,
        };

        constexpr MTransformDerivatives nan_m_derivs() noexcept {
            constexpr double nan = numeric_limits<double>::quiet_NaN();
            const complex<double> cnan(nan, nan);
            return {cnan, cnan, cnan};
        }

        inline bool m_derivs_finite(const MTransformDerivatives & d) noexcept {
            return isfinite(d.val.real()) && isfinite(d.val.imag())
                && isfinite(d.dx.real())  && isfinite(d.dx.imag())
                && isfinite(d.dxx.real()) && isfinite(d.dxx.imag());
        }

        /// Mean and sample standard deviation over the trailing `window` elements of `r`.
        optional<pair<double, double>> trailing_mean_and_scale(const vector<double> & r, size_t window) {
            if (window < MIN_AVERAGE_BARS || r.size() < window) {
                return nullopt;
            }
            const span<const double> scale_span(r.data() + (r.size() - window), window);
            if (!ranges::all_of(scale_span, [](double v) { return isfinite(v); })) {
                return nullopt;
            }
            const auto [min_it, max_it] = ranges::minmax_element(scale_span);
            if (*max_it <= *min_it) {
                return nullopt;
            }
            const auto moments = simple_moving_moments(scale_span);
            if (!moments.has_value()) {
                return nullopt;
            }
            const double s = moments->σ;
            const double min_scale = 1e-12 * max(1.0, max(abs(*min_it), abs(*max_it)));
            if (!isfinite(moments->μ) || !isfinite(s) || s <= min_scale) {
                return nullopt;
            }
            return pair<double, double>{moments->μ, s};
        }

        /// Standardized slow-window moments (μ, σ, S, K) for Hyperbolic NIG Formulation C filters.
        optional<SlowWindowMoments> trailing_slow_moments(const vector<double> & r, size_t window) {
            const auto base = trailing_mean_and_scale(r, window);
            if (!base.has_value()) {
                return nullopt;
            }
            const double μ_s = base->first;
            const double σ_s = base->second;
            const double inv_s = 1.0 / σ_s;

            double m3 = 0.0;
            double m4 = 0.0;
            const size_t start = r.size() - window;
            for (size_t i = start; i < r.size(); ++i) {
                const double z = (r[i] - μ_s) * inv_s;
                const double z2 = z * z;
                m3 += z2 * z;
                m4 += z2 * z2;
            }

            const double n_inv = 1.0 / static_cast<double>(window);
            const double skewness = m3 * n_inv;
            const double excess_kurtosis = m4 * n_inv - 3.0;
            if (!isfinite(skewness) || !isfinite(excess_kurtosis) || excess_kurtosis <= 0.0) {
                return nullopt;
            }
            return SlowWindowMoments{μ_s, σ_s, skewness, excess_kurtosis};
        }

        /// Map slow skewness/kurtosis and fast scale σ into NIG (λ = -0.5) parameters (α, β, γ).
        optional<HyperbolicShapeParams> nig_shape_parameters(
            double σ,
            double skewness,
            double excess_kurtosis
        ) {
            if (!isfinite(σ) || σ <= 0.0 || !isfinite(skewness) || !isfinite(excess_kurtosis) || excess_kurtosis <= 0.0) {
                return nullopt;
            }
            const double sqrt_k = sqrt(excess_kurtosis);
            const double denom = σ * sqrt_k;
            if (!isfinite(denom) || denom <= 0.0) {
                return nullopt;
            }

            constexpr double sqrt_3 = 1.7320508075688772935274463415059;
            const double γ = sqrt_3 / denom;
            const double β = (3.0 * skewness) / denom;
            const double α = hypot(β, γ);
            if (!isfinite(γ) || !isfinite(β) || !isfinite(α) || γ <= 0.0 || α <= abs(β)) {
                return nullopt;
            }
            return HyperbolicShapeParams{α, β, γ};
        }

        /// Exact O(1) cancellation-free evaluation of M_{(M_0, v)}[N(mu, v)](x),
        /// M_{(M_0, v)}[\partial_x N(mu, v)](x) = q_1 * G(x), and
        /// M_{(M_0, v)}[\partial_{xx} N(mu, v)](x) = q_2 * G(x) for variance v = sigma^2 > 0.
        MTransformDerivatives eval_gaussian_m_variance_and_derivs(
            const CanonicalSL2Block & L,
            double xi,
            const complex<double> & c_b,
            double x,
            double μ,
            double v
        ) {
            const double a = L.alpha;
            const double b = L.beta;
            const double c = L.gamma;
            const double d = L.delta;

            if (abs(b) <= 1e-15) {
                // Singular branch b = 0 (a * d = 1 => a != 0):
                // M[f](x) = exp(i [c x^2 / (2a) + xi x / a]) / sqrt(a) * f(x / a)
                if (abs(a) <= 1e-15) {
                    return nan_m_derivs();
                }
                constexpr double inv_sqrt_2pi = 1.0 / ce_sqrt(2.0 * numbers::pi);
                const double u = x / a;
                const double diff = u - μ;
                const double inv_v = 1.0 / v;
                const double re = -0.5 * (diff * diff) * inv_v;
                const double im = ((0.5 * c * x + xi) / a) * x;
                const complex<double> sqrt_a_sigma = sqrt(complex<double>(a * v, 0.0));
                const complex<double> val = (inv_sqrt_2pi / sqrt_a_sigma) * exp(complex<double>(re, im));
                const double q1 = -diff * inv_v;
                const double q2 = q1 * q1 - inv_v;
                return {val, q1 * val, q2 * val};
            }

            const double t_eff = x - b * xi;
            const double inv_b = 1.0 / b;
            const double inv_2b = 0.5 * inv_b;
            const double a_mu_minus_t = a * μ - t_eff;
            const double a_mu_minus_t_sq = a_mu_minus_t * a_mu_minus_t;
            const double b2_plus_a2_v2 = b * b + (a * v) * (a * v);

            const double re = -0.5 * v * a_mu_minus_t_sq / b2_plus_a2_v2;
            const double im = inv_2b * (a * μ * μ - 2.0 * μ * t_eff + d * x * x)
                            - (a * v * v * a_mu_minus_t_sq) * inv_2b / b2_plus_a2_v2;
            const complex<double> sqrt_denom = sqrt(complex<double>(1.0, -(a * inv_b) * v));
            const complex<double> val = (c_b / sqrt_denom) * exp(complex<double>(re, im));

            // Exact algebraic multipliers (verified to < 1e-12):
            // q_1 = i (t_eff - a * mu) / (b - i * a * v)
            // q_2 = q_1^2 + i * a / (b - i * a * v)
            const complex<double> q_denom(b, -a * v);
            const complex<double> q1 = complex<double>(0.0, t_eff - a * μ) / q_denom;
            const complex<double> q2 = q1 * q1 + complex<double>(0.0, a) / q_denom;
            return {val, q1 * val, q2 * val};
        }

        /// Fidelity-weighted inversion of a chirp-free target M_{(M_rhs, v)}[u_t](x) -> raw return \hat{r}_{t+1}.
        template <typename EvalFourierFn>
        double invert_chirp_free_target(
            const complex<double> & target_b,
            double beta_rhs,
            double xi_rhs,
            const complex<double> & c_b,
            EvalFourierFn && eval_fourier,
            double scale
        ) {
            if (!isfinite(target_b.real()) || !isfinite(target_b.imag()) ||
                !isfinite(beta_rhs) || abs(beta_rhs) <= 1e-15 ||
                !isfinite(xi_rhs) || !isfinite(scale) || scale <= 0.0) {
                return 0.0;
            }

            constexpr double sqrt_2pi = ce_sqrt(2.0 * numbers::pi);
            const complex<double> phase_scale = c_b * sqrt_2pi;
            if (!isfinite(phase_scale.real()) || !isfinite(phase_scale.imag()) || norm(phase_scale) <= 1e-30) {
                return 0.0;
            }

            const complex<double> target_phi = target_b / phase_scale;
            if (!isfinite(target_phi.real()) || !isfinite(target_phi.imag()) || target_phi.real() <= 0.0) {
                return 0.0;
            }

            const double phi_norm2 = norm(target_phi);
            if (!isfinite(phi_norm2) || phi_norm2 <= 1e-12) {
                return 0.0;
            }

            constexpr double X_MAX = 4.0;
            constexpr int GRID_STEPS = 32;
            constexpr double GRID_DX = (2.0 * X_MAX) / static_cast<double>(GRID_STEPS);
            const double inv_beta = 1.0 / beta_rhs;

            auto objective = [&](double x) -> double {
                const double omega = xi_rhs - x * inv_beta;
                const complex<double> val = eval_fourier(omega);
                if (!isfinite(val.real()) || !isfinite(val.imag())) {
                    return numeric_limits<double>::infinity();
                }
                return norm(val - target_phi);
            };

            double best_x = 0.0;
            double best_err = numeric_limits<double>::infinity();
            for (int i = 0; i <= GRID_STEPS; ++i) {
                const double x = -X_MAX + static_cast<double>(i) * GRID_DX;
                const double err = objective(x);
                if (err < best_err) {
                    best_err = err;
                    best_x = x;
                }
            }
            if (!isfinite(best_err)) {
                return 0.0;
            }

            // Golden-section refinement on [lo, hi]
            constexpr double INV_PHI = 0.6180339887498948482;
            double lo = max(-X_MAX, best_x - GRID_DX);
            double hi = min(X_MAX, best_x + GRID_DX);
            double x1 = hi - INV_PHI * (hi - lo);
            double x2 = lo + INV_PHI * (hi - lo);
            double f1 = objective(x1);
            double f2 = objective(x2);

            for (int iter = 0; iter < 12; ++iter) {
                if (f1 < f2) {
                    hi = x2;
                    x2 = x1;
                    f2 = f1;
                    x1 = hi - INV_PHI * (hi - lo);
                    f1 = objective(x1);
                } else {
                    lo = x1;
                    x1 = x2;
                    f1 = f2;
                    x2 = lo + INV_PHI * (hi - lo);
                    f2 = objective(x2);
                }
            }

            double x_hat = (f1 < f2) ? x1 : x2;
            double min_err = min(f1, f2);
            if (best_err < min_err) {
                x_hat = best_x;
                min_err = best_err;
            }

            // Symmetric tie-break around focus x_* = beta_rhs * xi_rhs when density is strictly even (mu == 0, beta == 0)
            const double x_focus = beta_rhs * xi_rhs;
            const double x_mirror = 2.0 * x_focus - x_hat;
            if (abs(x_hat - x_focus) > 1e-6 && abs(x_mirror) <= X_MAX) {
                const double sym_err = objective(x_mirror);
                if (abs(sym_err - min_err) <= 1e-14 * max(1.0, min_err)) {
                    x_hat = x_focus;
                }
            }

            const double fidelity = clamp(1.0 - min_err / phi_norm2, 0.0, 1.0);
            const double pred = scale * fidelity * x_hat;
            return isfinite(pred) ? pred : 0.0;
        }

        /// Generic stride-n coupled PDE + multi-scale packet argument builder.
        /// Evaluates:
        ///   W[r, :] = [ M_pde[Delta_t^2 u_{k_r}](x_{k_r}), M_pde[Delta_t u_{k_r}](x_{k_r}),
        ///               M_pde[d_{xx} u_{k_r}](x_{k_r}),    M_pde[d_x u_{k_r}](x_{k_r}) ]
        ///   P[r, j] = PacketAtom_j[u_{rn + j}](x_{rn + j})
        ///   b[r]    = M_rhs[u_{k_r}](x_{k_r + 1})
        template <typename PdeEvalFn, typename AtomEvalFn, typename RhsEvalFn>
        optional<PDEMatrixTransformArgs> build_coupled_pde_args(
            const Signal & signal,
            const vector<double> & r_,
            const vector<double> & μ_,
            const vector<double> & σ_,
            size_t atoms_count,
            size_t sys_rows,
            double s,
            PdeEvalFn && eval_pde_derivs,
            AtomEvalFn && eval_packet_atom,
            RhsEvalFn && eval_rhs
        ) {
            if (atoms_count < 3 || sys_rows == 0 || !isfinite(s) || s <= 0.0) {
                return nullopt;
            }
            const size_t sys_len = sys_rows * atoms_count;
            const size_t lookback = max(
                sys_len + static_cast<size_t>(MIN_FILTER_BARS),
                static_cast<size_t>(PDE_MT_SCALE_WINDOW)
            );
            if (r_.size() < lookback || μ_.size() < sys_len || σ_.size() < sys_len) {
                return nullopt;
            }

            const double x_t = signal.r();
            const double inv_s = 1.0 / s;
            if (!isfinite(x_t) || !isfinite(inv_s)) {
                return nullopt;
            }

            const size_t r_base = r_.size() - sys_len;
            const size_t μ_base = μ_.size() - sys_len;
            const size_t σ_base = σ_.size() - sys_len;

            Eigen::MatrixXcd W(static_cast<Eigen::Index>(sys_rows), PDE_MT_PDE_TERMS);
            Eigen::MatrixXcd P(static_cast<Eigen::Index>(sys_rows), static_cast<Eigen::Index>(atoms_count));
            Eigen::VectorXcd b(static_cast<Eigen::Index>(sys_rows));

            for (size_t row = 0; row < sys_rows; ++row) {
                // 1. Multi-scale packet block P[row, 0..n-1]
                for (size_t col = 0; col < atoms_count; ++col) {
                    const size_t k = row * atoms_count + col;
                    const double x_k = r_[r_base + k];
                    const double μ_k = μ_[μ_base + k];
                    const double σ_k = σ_[σ_base + k];
                    if (!isfinite(x_k) || !isfinite(μ_k) || !isfinite(σ_k) || σ_k <= 0.0) {
                        return nullopt;
                    }
                    const optional<complex<double>> atom_val = eval_packet_atom(col, x_k * inv_s, μ_k * inv_s, σ_k * inv_s);
                    if (!atom_val.has_value() || !isfinite(atom_val->real()) || !isfinite(atom_val->imag())) {
                        return nullopt;
                    }
                    P(static_cast<Eigen::Index>(row), static_cast<Eigen::Index>(col)) = *atom_val;
                }

                // 2. Local M-domain Eulerian PDE block W[row, 0..3] at terminal bar k_r = (row + 1) * n - 1
                const size_t kr = (row + 1) * atoms_count - 1;
                const double x_kr = r_[r_base + kr] * inv_s;

                const double μ_0 = μ_[μ_base + kr] * inv_s;
                const double σ_0 = σ_[σ_base + kr] * inv_s;
                const double μ_1 = μ_[μ_base + kr - 1] * inv_s;
                const double σ_1 = σ_[σ_base + kr - 1] * inv_s;
                const double μ_2 = μ_[μ_base + kr - 2] * inv_s;
                const double σ_2 = σ_[σ_base + kr - 2] * inv_s;
                if (!isfinite(x_kr) || !isfinite(μ_0) || !isfinite(σ_0) || σ_0 <= 0.0 ||
                    !isfinite(μ_1) || !isfinite(σ_1) || σ_1 <= 0.0 ||
                    !isfinite(μ_2) || !isfinite(σ_2) || σ_2 <= 0.0) {
                    return nullopt;
                }

                const optional<MTransformDerivatives> d0 = eval_pde_derivs(x_kr, μ_0, σ_0);
                const optional<MTransformDerivatives> d1 = eval_pde_derivs(x_kr, μ_1, σ_1);
                const optional<MTransformDerivatives> d2 = eval_pde_derivs(x_kr, μ_2, σ_2);
                if (!d0.has_value() || !d1.has_value() || !d2.has_value() ||
                    !m_derivs_finite(*d0) || !m_derivs_finite(*d1) || !m_derivs_finite(*d2)) {
                    return nullopt;
                }

                // Eulerian time differences commute identically with M_{(M_pde, v)} at fixed coordinate x_{k_r}:
                const complex<double> dt1 = d0->val - d1->val;
                const complex<double> dt2 = d0->val - 2.0 * d1->val + d2->val;
                const Eigen::Index r_idx = static_cast<Eigen::Index>(row);
                W(r_idx, 0) = dt2;      // A * M[Delta_t^2 u_{k_r}](x_{k_r})
                W(r_idx, 1) = dt1;      // B * M[Delta_t   u_{k_r}](x_{k_r})
                W(r_idx, 2) = d0->dxx;  // C * M[d_{xx}    u_{k_r}](x_{k_r})
                W(r_idx, 3) = d0->dx;   // D * M[d_x       u_{k_r}](x_{k_r})

                // 3. Forward chirp-free RHS target b[row] = M_rhs[u_{k_r}](x_{k_r + 1})
                const double x_next = (row + 1 < sys_rows) ? r_[r_base + (row + 1) * atoms_count] : x_t;
                if (!isfinite(x_next)) {
                    return nullopt;
                }
                const optional<complex<double>> rhs = eval_rhs(x_next * inv_s, μ_0, σ_0);
                if (!rhs.has_value() || !isfinite(rhs->real()) || !isfinite(rhs->imag())) {
                    return nullopt;
                }
                b(r_idx) = *rhs;
            }

            return PDEMatrixTransformArgs(signal.symbol(), W, P, b, s);
        }

        size_t default_sys_rows(size_t atoms_count, PDESolveMode mode) noexcept {
            // Keep df_res = 4 real degrees of freedom (2 complex) across both solve modes:
            // - Mixed Real-PDE + Complex-Packet: 2*m_rows - (2*n + 4) = 4  =>  m_rows = n + 4
            // - Full-Complex Dispersive:          m_rows - (n + 4) = 2     =>  m_rows = n + 6
            return (mode == PDESolveMode::MIXED_REAL_PDE_COMPLEX_PACKET)
                ? (atoms_count + 4)
                : (atoms_count + 6);
        }

        vector<double> make_mpt_omegas() {
            return vector<double>(MATRIX_PRODUCT_OMEGAS.begin(), MATRIX_PRODUCT_OMEGAS.end());
        }

        vector<double> make_mpt_weyl_shifts() {
            return vector<double>(MATRIX_PRODUCT_WEYL_SHIFTS.begin(), MATRIX_PRODUCT_WEYL_SHIFTS.end());
        }

        vector<double> make_prt_omegas(size_t atoms_count) {
            const size_t n = clamp<size_t>(atoms_count, 3, static_cast<size_t>(PRIME_RATIO_MATRICES_COUNT));
            return vector<double>(PRIME_RATIO_OMEGAS.begin(), PRIME_RATIO_OMEGAS.begin() + static_cast<ptrdiff_t>(n));
        }

        vector<double> make_prt_weyl_shifts(size_t atoms_count) {
            const size_t n = clamp<size_t>(atoms_count, 3, static_cast<size_t>(PRIME_RATIO_MATRICES_COUNT));
            return vector<double>(PRIME_RATIO_WEYL_SHIFTS.begin(), PRIME_RATIO_WEYL_SHIFTS.begin() + static_cast<ptrdiff_t>(n));
        }
    }

    // =========================================================================
    // Public M-Domain Derivative & Chirp-Free Target Functions
    // =========================================================================

    MTransformDerivatives gaussian_m_transform_and_derivs(
        const CanonicalSL2Block & L,
        double xi,
        const complex<double> & c_b,
        double x,
        double μ,
        double σ
    ) {
        if (!isfinite(x) || !isfinite(μ) || !isfinite(σ) || σ <= 0.0 ||
            !isfinite(L.alpha) || !isfinite(L.beta) || !isfinite(L.gamma) || !isfinite(L.delta) ||
            !isfinite(xi) || !isfinite(c_b.real()) || !isfinite(c_b.imag())) {
            return nan_m_derivs();
        }
        return eval_gaussian_m_variance_and_derivs(L, xi, c_b, x, μ, σ * σ);
    }

    MTransformDerivatives hyperbolic_m_transform_and_derivs(
        const CanonicalSL2Block & L,
        double xi,
        const complex<double> & c_b,
        double x,
        double μ,
        double σ,
        double α,
        double β
    ) {
        if (!isfinite(x) || !isfinite(μ) || !isfinite(σ) || σ <= 0.0 ||
            !isfinite(α) || !isfinite(β) || α <= abs(β) ||
            !isfinite(L.alpha) || !isfinite(L.beta) || !isfinite(L.gamma) || !isfinite(L.delta) ||
            !isfinite(xi) || !isfinite(c_b.real()) || !isfinite(c_b.imag())) {
            return nan_m_derivs();
        }

        const double abs_β = abs(β);
        const double γ2 = (α - abs_β) * (α + abs_β);
        const double γ = sqrt(γ2);
        const double σ_γ = σ * γ;
        if (!isfinite(γ) || γ <= 0.0 || !isfinite(σ_γ) || σ_γ <= 0.0) {
            return nan_m_derivs();
        }

        // Chirp-free fast path (alpha_0 = 0, beta_0 != 0): exact O(1) elementary NIG transform & spatial derivatives
        if (abs(L.alpha) <= 1e-15 && abs(L.beta) > 1e-15) {
            constexpr double sqrt_2pi = ce_sqrt(2.0 * numbers::pi);
            const double omega = xi - (x / L.beta);
            const complex<double> out_chirp = exp(complex<double>(0.0, (0.5 * L.delta / L.beta) * x * x));
            const complex<double> val = (c_b * sqrt_2pi) * out_chirp * hyperbolic_fourier(omega, μ, σ, α, β);
            const double t_eff_over_b = -omega; // (x - beta_0 * xi_0) / beta_0
            const complex<double> q1(0.0, t_eff_over_b);
            const complex<double> q2(-t_eff_over_b * t_eff_over_b, 0.0);
            return {val, q1 * val, q2 * val};
        }

        // General symplectic or singular branch: 16-pair symmetric Gauss-Hermite subordinator quadrature
        const double four_σ2 = 4.0 * σ * σ;
        const double inv_four_γ2 = 0.25 / γ2;
        const double four_σ_γ = 4.0 * σ_γ;

        complex<double> acc_val(0.0, 0.0);
        complex<double> acc_dx(0.0, 0.0);
        complex<double> acc_dxx(0.0, 0.0);
        for (size_t q = 0; q < NIG_GH_HALF_POINTS; ++q) {
            const double z = NIG_GH_Z_POS[q];
            const double w = NIG_GH_W_POS[q];
            const double rad_z = sqrt(z * z + four_σ_γ);
            const double sum_rz = rad_z + z;
            const double sum_rz2 = sum_rz * sum_rz;
            const double z_over_rad = z / rad_z;

            const double v_pos = four_σ2 / sum_rz2;
            const double w_pos = w * (1.0 + z_over_rad);
            const MTransformDerivatives d_pos = eval_gaussian_m_variance_and_derivs(L, xi, c_b, x, μ + β * v_pos, v_pos);

            const double v_neg = sum_rz2 * inv_four_γ2;
            const double w_neg = w * (1.0 - z_over_rad);
            const MTransformDerivatives d_neg = eval_gaussian_m_variance_and_derivs(L, xi, c_b, x, μ + β * v_neg, v_neg);

            acc_val += w_pos * d_pos.val + w_neg * d_neg.val;
            acc_dx  += w_pos * d_pos.dx  + w_neg * d_neg.dx;
            acc_dxx += w_pos * d_pos.dxx + w_neg * d_neg.dxx;
        }
        return {acc_val, acc_dx, acc_dxx};
    }

    complex<double> gaussian_chirp_free_target(
        double beta_rhs,
        double xi_rhs,
        const complex<double> & c_b,
        double x,
        double μ,
        double σ
    ) {
        if (!isfinite(beta_rhs) || abs(beta_rhs) <= 1e-15 || !isfinite(xi_rhs) ||
            !isfinite(x) || !isfinite(μ) || !isfinite(σ) || σ <= 0.0) {
            constexpr double nan = numeric_limits<double>::quiet_NaN();
            return complex<double>(nan, nan);
        }
        constexpr double sqrt_2pi = ce_sqrt(2.0 * numbers::pi);
        const double omega = xi_rhs - (x / beta_rhs);
        return (c_b * sqrt_2pi) * gaussian_fourier(omega, μ, σ);
    }

    complex<double> hyperbolic_chirp_free_target(
        double beta_rhs,
        double xi_rhs,
        const complex<double> & c_b,
        double x,
        double μ,
        double σ,
        double α,
        double β
    ) {
        if (!isfinite(beta_rhs) || abs(beta_rhs) <= 1e-15 || !isfinite(xi_rhs) ||
            !isfinite(x) || !isfinite(μ) || !isfinite(σ) || σ <= 0.0 ||
            !isfinite(α) || !isfinite(β) || α <= abs(β)) {
            constexpr double nan = numeric_limits<double>::quiet_NaN();
            return complex<double>(nan, nan);
        }
        constexpr double sqrt_2pi = ce_sqrt(2.0 * numbers::pi);
        const double omega = xi_rhs - (x / beta_rhs);
        return (c_b * sqrt_2pi) * hyperbolic_fourier(omega, μ, σ, α, β);
    }

    double invert_chirp_free_gaussian_return(
        const complex<double> & target_b,
        double beta_rhs,
        double xi_rhs,
        const complex<double> & c_b,
        double μ_scaled,
        double σ_scaled,
        double scale
    ) {
        if (!isfinite(μ_scaled) || !isfinite(σ_scaled) || σ_scaled <= 0.0) {
            return 0.0;
        }
        return invert_chirp_free_target(
            target_b,
            beta_rhs,
            xi_rhs,
            c_b,
            [μ_scaled, σ_scaled](double omega) { return gaussian_fourier(omega, μ_scaled, σ_scaled); },
            scale
        );
    }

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
    ) {
        if (!isfinite(μ_scaled) || !isfinite(σ_scaled) || σ_scaled <= 0.0 ||
            !isfinite(α_scaled) || !isfinite(β_scaled) || α_scaled <= abs(β_scaled)) {
            return 0.0;
        }
        return invert_chirp_free_target(
            target_b,
            beta_rhs,
            xi_rhs,
            c_b,
            [μ_scaled, σ_scaled, α_scaled, β_scaled](double omega) {
                return hyperbolic_fourier(omega, μ_scaled, σ_scaled, α_scaled, β_scaled);
            },
            scale
        );
    }

    // =========================================================================
    // PDEMatrixTransformCoeff
    // =========================================================================

    PDEMatrixTransformCoeff::PDEMatrixTransformCoeff():
        pde_theta_{{complex<double>(0.0, 0.0), complex<double>(0.0, 0.0), complex<double>(0.0, 0.0), complex<double>(0.0, 0.0)}},
        packet_alpha_(),
        r_squared_(0.0),
        pde_energy_share_(0.0),
        solve_mode_(PDESolveMode::MIXED_REAL_PDE_COMPLEX_PACKET) {
    }

    PDEMatrixTransformCoeff::PDEMatrixTransformCoeff(
        const Eigen::Matrix<complex<double>, PDE_MT_PDE_TERMS, 1> & pde_theta,
        const Eigen::VectorXcd & packet_alpha,
        double r_squared,
        double pde_energy_share,
        PDESolveMode solve_mode
    ): PDEMatrixTransformCoeff() {
        map_eigen_coefficients(pde_theta, packet_alpha, r_squared, pde_energy_share, solve_mode);
    }

    void PDEMatrixTransformCoeff::map_eigen_coefficients(
        const Eigen::Matrix<complex<double>, PDE_MT_PDE_TERMS, 1> & pde_theta,
        const Eigen::VectorXcd & packet_alpha,
        double r_squared,
        double pde_energy_share,
        PDESolveMode solve_mode
    ) {
        for (size_t k = 0; k < static_cast<size_t>(PDE_MT_PDE_TERMS); ++k) {
            pde_theta_[k] = pde_theta(static_cast<Eigen::Index>(k));
        }
        packet_alpha_.assign(packet_alpha.begin(), packet_alpha.end());
        r_squared_ = r_squared;
        pde_energy_share_ = pde_energy_share;
        solve_mode_ = solve_mode;
    }

    bool PDEMatrixTransformCoeff::valid(size_t expected_atoms) const noexcept {
        if (packet_alpha_.size() != expected_atoms || !isfinite(r_squared_) || !isfinite(pde_energy_share_)) {
            return false;
        }
        for (const complex<double> & entry : pde_theta_) {
            if (!isfinite(entry.real()) || !isfinite(entry.imag())) {
                return false;
            }
        }
        for (const complex<double> & entry : packet_alpha_) {
            if (!isfinite(entry.real()) || !isfinite(entry.imag())) {
                return false;
            }
        }
        return true;
    }

    // =========================================================================
    // PDEAndMatrixTransform Base Solver & Signal Processor
    // =========================================================================

    PDEAndMatrixTransform::PDEAndMatrixTransform(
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
    ):
        Filter(),
        atoms_count_(atoms_count),
        sys_rows_(sys_rows),
        solve_mode_(solve_mode),
        ridge_lambda_(max(0.0, ridge_lambda)),
        pde_block_(pde_block),
        pde_xi_(pde_xi),
        pde_c_(mpt_c_lct(pde_block.beta)),
        rhs_block_(rhs_block),
        rhs_xi_(rhs_xi),
        rhs_c_(mpt_c_lct(rhs_block.beta)),
        atom_omegas_(atom_omegas),
        atom_weyl_shifts_(atom_weyl_shifts),
        initialized_rows_(),
        eigen_theta_(Eigen::Matrix<complex<double>, PDE_MT_PDE_TERMS, 1>::Zero()),
        eigen_alpha_(Eigen::VectorXcd::Zero(static_cast<Eigen::Index>(atoms_count))),
        coeff_(),
        min_lookback_(max(
            static_cast<int>(sys_rows * atoms_count) + static_cast<int>(MIN_FILTER_BARS),
            PDE_MT_SCALE_WINDOW
        )),
        r_(),
        μ_(),
        σ_(),
        prev_state_() {
    }

    int PDEAndMatrixTransform::solve_system(const PDEMatrixTransformArgs & args) {
        const auto & W = args.W();
        const auto & P = args.P();
        const auto & b = args.b();

        const Eigen::Index m_rows = static_cast<Eigen::Index>(sys_rows_);
        const Eigen::Index n = static_cast<Eigen::Index>(atoms_count_);

        if (!isfinite(args.scale()) || args.scale() <= 0.0 ||
            W.rows() != m_rows || W.cols() != PDE_MT_PDE_TERMS ||
            P.rows() != m_rows || P.cols() != n ||
            b.size() != m_rows ||
            !W.allFinite() || !P.allFinite() || !b.allFinite()) {
            return PDE_MT_UNSOLVABLE;
        }

        initialized_rows_[args.symbol()] = sys_rows_;
        const double sqrt_lam = (ridge_lambda_ > 0.0) ? sqrt(ridge_lambda_) : 0.0;

        if (solve_mode_ == PDESolveMode::MIXED_REAL_PDE_COMPLEX_PACKET) {
            // Real-stacked system X_R * c_R ~ b_R of size (2*m_rows) x (2*n + 4):
            // [ W_R  P_R -P_I ] [ theta   ]   [ b_R ]
            // [ W_I  P_I  P_R ] [ alpha_R ] ~ [ b_I ]
            //                   [ alpha_I ]
            const Eigen::Index real_rows = 2 * m_rows;
            const Eigen::Index real_cols = 2 * n + PDE_MT_PDE_TERMS;
            const Eigen::Index aug_rows = (sqrt_lam > 0.0) ? (real_rows + real_cols) : real_rows;

            Eigen::MatrixXd A = Eigen::MatrixXd::Zero(aug_rows, real_cols);
            Eigen::VectorXd rhs = Eigen::VectorXd::Zero(aug_rows);

            A.block(0, 0, m_rows, PDE_MT_PDE_TERMS) = W.real();
            A.block(0, PDE_MT_PDE_TERMS, m_rows, n) = P.real();
            A.block(0, PDE_MT_PDE_TERMS + n, m_rows, n) = -P.imag();

            A.block(m_rows, 0, m_rows, PDE_MT_PDE_TERMS) = W.imag();
            A.block(m_rows, PDE_MT_PDE_TERMS, m_rows, n) = P.imag();
            A.block(m_rows, PDE_MT_PDE_TERMS + n, m_rows, n) = P.real();

            rhs.head(m_rows) = b.real();
            rhs.segment(m_rows, m_rows) = b.imag();

            if (sqrt_lam > 0.0) {
                A.block(real_rows, 0, real_cols, real_cols).diagonal().setConstant(sqrt_lam);
            }

            const Eigen::VectorXd c_real = A.colPivHouseholderQr().solve(rhs);
            if (!c_real.allFinite()) {
                return PDE_MT_UNSOLVABLE;
            }

            for (Eigen::Index k = 0; k < PDE_MT_PDE_TERMS; ++k) {
                eigen_theta_(k) = complex<double>(c_real(k), 0.0);
            }
            eigen_alpha_.resize(n);
            for (Eigen::Index j = 0; j < n; ++j) {
                eigen_alpha_(j) = complex<double>(c_real(PDE_MT_PDE_TERMS + j), c_real(PDE_MT_PDE_TERMS + n + j));
            }
        } else {
            // Full-Complex Dispersive mode: [W  P] [theta; alpha] ~ b, size m_rows x (n + 4)
            const Eigen::Index c_cols = n + PDE_MT_PDE_TERMS;
            const Eigen::Index aug_rows = (sqrt_lam > 0.0) ? (m_rows + c_cols) : m_rows;

            Eigen::MatrixXcd A = Eigen::MatrixXcd::Zero(aug_rows, c_cols);
            Eigen::VectorXcd rhs = Eigen::VectorXcd::Zero(aug_rows);

            A.block(0, 0, m_rows, PDE_MT_PDE_TERMS) = W;
            A.block(0, PDE_MT_PDE_TERMS, m_rows, n) = P;
            rhs.head(m_rows) = b;

            if (sqrt_lam > 0.0) {
                A.block(m_rows, 0, c_cols, c_cols).diagonal().setConstant(complex<double>(sqrt_lam, 0.0));
            }

            const Eigen::VectorXcd c_complex = A.colPivHouseholderQr().solve(rhs);
            if (!c_complex.allFinite()) {
                return PDE_MT_UNSOLVABLE;
            }

            eigen_theta_ = c_complex.head<PDE_MT_PDE_TERMS>();
            eigen_alpha_ = c_complex.tail(n);
        }

        const Eigen::VectorXcd pde_contrib = W * eigen_theta_;
        const Eigen::VectorXcd pkt_contrib = P * eigen_alpha_;
        const Eigen::VectorXcd residuals = b - (pde_contrib + pkt_contrib);

        const double res = residuals.squaredNorm();
        const double total = (b.array() - b.mean()).abs2().sum();
        if (total <= 0.0 || !isfinite(res) || !isfinite(total)) {
            return PDE_MT_UNSOLVABLE;
        }

        const double r_squared = 1.0 - res / total;
        if (!isfinite(r_squared)) {
            return PDE_MT_UNSOLVABLE;
        }

        const double pde_e = pde_contrib.squaredNorm();
        const double pkt_e = pkt_contrib.squaredNorm();
        const double pde_share = (pde_e + pkt_e > 1e-30 && isfinite(pde_e) && isfinite(pkt_e))
            ? (pde_e / (pde_e + pkt_e))
            : 0.0;

        coeff_.map_eigen_coefficients(eigen_theta_, eigen_alpha_, r_squared, pde_share, solve_mode_);
        return PDE_MT_SOLVED;
    }

    template <typename ArgsFn, typename CdfFn, typename PredFn>
    vector<events::Signal> PDEAndMatrixTransform::run_process_signals(
        const vector<events::Signal> & signals,
        ArgsFn && make_args,
        CdfFn && eval_cdf,
        PredFn && eval_pred_return
    ) {
        vector<Signal> processed_signals;
        processed_signals.reserve(signals.size());

        const Eigen::Index n = static_cast<Eigen::Index>(atoms_count_);

        for (const Signal & signal : signals) {
            const string & symbol = signal.symbol();

            initialized_rows_.try_emplace(symbol, 0);
            if (!r_.contains(symbol)) {
                r_.emplace(symbol, vector<double>());
                μ_.emplace(symbol, vector<double>());
                σ_.emplace(symbol, vector<double>());
            }

            vector<double> & r = r_.at(symbol);
            vector<double> & μ = μ_.at(symbol);
            vector<double> & σ = σ_.at(symbol);

            optional<PDEMatrixTransformArgs> args_result = make_args(signal, r, μ, σ);
            if (args_result.has_value() && solve_system(args_result.value()) == PDE_MT_SOLVED && coeff_.valid(atoms_count_)) {
                TransformDiagnostics diag;
                diag.r_squared = coeff_.r_squared();

                // Spectral centroid & Rayleigh-normalized Weyl bias across active packet atoms
                double energy_sum = 0.0;
                double weighted_nu = 0.0;
                double weighted_xi = 0.0;
                for (size_t j = 0; j < atoms_count_; ++j) {
                    const double ej = norm(eigen_alpha_(static_cast<Eigen::Index>(j)));
                    energy_sum += ej;
                    weighted_nu += ej * abs(atom_omegas_[j]);
                    weighted_xi += ej * atom_weyl_shifts_[j];
                }
                diag.spectral_centroid = (energy_sum > 1e-30 && isfinite(weighted_nu)) ? (weighted_nu / energy_sum) : 0.0;
                diag.weyl_bias = (energy_sum > 1e-30 && isfinite(weighted_xi)) ? (weighted_xi / energy_sum) : 0.0;

                // Combined relative state drift across c_t = (theta_t, alpha_t)
                Eigen::VectorXcd curr_state(PDE_MT_PDE_TERMS + n);
                curr_state.head<PDE_MT_PDE_TERMS>() = eigen_theta_;
                curr_state.tail(n) = eigen_alpha_;

                auto prev_it = prev_state_.find(symbol);
                if (prev_it != prev_state_.end()) {
                    const double prev_norm = prev_it->second.norm();
                    const double diff_norm = (curr_state - prev_it->second).norm();
                    diag.coeff_drift = (prev_norm > 1e-12 && isfinite(diff_norm)) ? (diff_norm / prev_norm) : 0.0;
                    prev_it->second = curr_state;
                } else {
                    diag.coeff_drift = 0.0;
                    prev_state_.emplace(symbol, curr_state);
                }

                // Forward one-step return synthesis & inversion using fitted (theta, alpha)
                const double pred_r = eval_pred_return(signal, r, μ, σ, args_result->scale(), eigen_theta_, eigen_alpha_);
                diag.predicted_return = isfinite(pred_r) ? pred_r : 0.0;

                // Trailing tail probability p evaluated continuously on every solved bar
                const optional<double> p = eval_cdf(signal, r, μ, σ);
                const bool has_valid_p = p.has_value() && isfinite(*p);
                diag.p = has_valid_p ? *p : 0.0;

                // Strict binary coherence mask: R^2 > 0.95 AND tail probability confirmation
                const bool passes_gate =
                    (diag.r_squared > PDE_MT_R2_THRESHOLD)
                    && has_valid_p
                    && ((diag.p > MAX_P && signal.direction() == SignalDirection::LONG)
                        || (diag.p < MIN_P && signal.direction() == SignalDirection::SHORT));

                processed_signals.emplace_back(emit_filtered_signal(signal, passes_gate, diag));
            } else {
                processed_signals.emplace_back(emit_filtered_signal(signal, false, TransformDiagnostics{}));
            }

            if (isfinite(signal.r()) && isfinite(signal.μ()) && isfinite(signal.σ()) && signal.σ() > 0.0) {
                r.push_back(signal.r());
                μ.push_back(signal.μ());
                σ.push_back(signal.σ());
            } else if (isfinite(signal.r()) && !μ.empty() && !σ.empty()) {
                r.push_back(signal.r());
                μ.push_back(μ.back());
                σ.push_back(σ.back());
            }
        }
        return processed_signals;
    }

    // =========================================================================
    // General Case: Matrix Product PDE Packet (SL(16, R), binomial z, n = 7)
    // =========================================================================

    GaussianPDEMatrixProductTransform::GaussianPDEMatrixProductTransform(
        PDESolveMode solve_mode,
        double ridge_lambda,
        const MatrixMxM & pde_matrix,
        const MatrixMxM & rhs_matrix
    ): PDEAndMatrixTransform(
        static_cast<size_t>(PDE_MPT_ATOMS),
        default_sys_rows(static_cast<size_t>(PDE_MPT_ATOMS), solve_mode),
        solve_mode,
        ridge_lambda,
        mpt_canonical_sl2(pde_matrix),
        mpt_weyl_shift(pde_matrix, MATRIX_PRODUCT_Z),
        mpt_canonical_sl2(rhs_matrix),
        mpt_weyl_shift(rhs_matrix, MATRIX_PRODUCT_Z),
        make_mpt_omegas(),
        make_mpt_weyl_shifts()
    ) {}

    HyperbolicPDEMatrixProductTransform::HyperbolicPDEMatrixProductTransform(
        PDESolveMode solve_mode,
        double ridge_lambda,
        const MatrixMxM & pde_matrix,
        const MatrixMxM & rhs_matrix
    ): PDEAndMatrixTransform(
        static_cast<size_t>(PDE_MPT_ATOMS),
        default_sys_rows(static_cast<size_t>(PDE_MPT_ATOMS), solve_mode),
        solve_mode,
        ridge_lambda,
        mpt_canonical_sl2(pde_matrix),
        mpt_weyl_shift(pde_matrix, MATRIX_PRODUCT_Z),
        mpt_canonical_sl2(rhs_matrix),
        mpt_weyl_shift(rhs_matrix, MATRIX_PRODUCT_Z),
        make_mpt_omegas(),
        make_mpt_weyl_shifts()
    ) {}

    optional<PDEMatrixTransformArgs> gaussian_pde_mpt_args(
        const Signal & signal,
        const vector<double> & r_,
        const vector<double> & μ_,
        const vector<double> & σ_,
        size_t sys_rows,
        const CanonicalSL2Block & pde_block,
        double pde_xi,
        const CanonicalSL2Block & rhs_block,
        double rhs_xi
    ) {
        const auto base = trailing_mean_and_scale(r_, static_cast<size_t>(PDE_MT_SCALE_WINDOW));
        if (!base.has_value()) {
            return nullopt;
        }
        const complex<double> pde_c = mpt_c_lct(pde_block.beta);
        const complex<double> rhs_c = mpt_c_lct(rhs_block.beta);

        return build_coupled_pde_args(
            signal, r_, μ_, σ_,
            static_cast<size_t>(PDE_MPT_ATOMS), sys_rows, base->second,
            [&pde_block, pde_xi, &pde_c](double x_s, double μ_s, double σ_s) -> optional<MTransformDerivatives> {
                return gaussian_m_transform_and_derivs(pde_block, pde_xi, pde_c, x_s, μ_s, σ_s);
            },
            [](size_t col, double x_s, double μ_s, double σ_s) -> optional<complex<double>> {
                return gaussian_mpt(col, x_s, μ_s, σ_s);
            },
            [&rhs_block, rhs_xi, &rhs_c](double x_s, double μ_s, double σ_s) -> optional<complex<double>> {
                return gaussian_chirp_free_target(rhs_block.beta, rhs_xi, rhs_c, x_s, μ_s, σ_s);
            }
        );
    }

    namespace {
        optional<PDEMatrixTransformArgs> build_hyperbolic_pde_mpt_args_impl(
            const Signal & signal,
            const vector<double> & r_,
            const vector<double> & μ_,
            const vector<double> & σ_,
            size_t sys_rows,
            const CanonicalSL2Block & pde_block,
            double pde_xi,
            const CanonicalSL2Block & rhs_block,
            double rhs_xi,
            optional<SlowWindowMoments> & slow_out
        ) {
            slow_out = trailing_slow_moments(r_, static_cast<size_t>(PDE_MT_SCALE_WINDOW));
            if (!slow_out.has_value()) {
                return nullopt;
            }
            const auto & slow = *slow_out;
            const complex<double> pde_c = mpt_c_lct(pde_block.beta);
            const complex<double> rhs_c = mpt_c_lct(rhs_block.beta);

            return build_coupled_pde_args(
                signal, r_, μ_, σ_,
                static_cast<size_t>(PDE_MPT_ATOMS), sys_rows, slow.σ,
                [&slow, &pde_block, pde_xi, &pde_c](double x_s, double μ_s, double σ_s) -> optional<MTransformDerivatives> {
                    const auto shape = nig_shape_parameters(σ_s, slow.skewness, slow.excess_kurtosis);
                    if (!shape.has_value()) {
                        return nullopt;
                    }
                    return hyperbolic_m_transform_and_derivs(pde_block, pde_xi, pde_c, x_s, μ_s, σ_s, shape->α, shape->β);
                },
                [&slow](size_t col, double x_s, double μ_s, double σ_s) -> optional<complex<double>> {
                    const auto shape = nig_shape_parameters(σ_s, slow.skewness, slow.excess_kurtosis);
                    if (!shape.has_value()) {
                        return nullopt;
                    }
                    return hyperbolic_mpt(col, x_s, μ_s, σ_s, shape->α, shape->β);
                },
                [&slow, &rhs_block, rhs_xi, &rhs_c](double x_s, double μ_s, double σ_s) -> optional<complex<double>> {
                    const auto shape = nig_shape_parameters(σ_s, slow.skewness, slow.excess_kurtosis);
                    if (!shape.has_value()) {
                        return nullopt;
                    }
                    return hyperbolic_chirp_free_target(rhs_block.beta, rhs_xi, rhs_c, x_s, μ_s, σ_s, shape->α, shape->β);
                }
            );
        }

        optional<PDEMatrixTransformArgs> build_hyperbolic_pde_prt_args_impl(
            const Signal & signal,
            const vector<double> & r_,
            const vector<double> & μ_,
            const vector<double> & σ_,
            size_t atoms_count,
            size_t sys_rows,
            const CanonicalSL2Block & pde_block,
            double pde_xi,
            const CanonicalSL2Block & rhs_block,
            double rhs_xi,
            optional<SlowWindowMoments> & slow_out
        ) {
            slow_out = trailing_slow_moments(r_, static_cast<size_t>(PDE_MT_SCALE_WINDOW));
            if (!slow_out.has_value()) {
                return nullopt;
            }
            const auto & slow = *slow_out;
            const complex<double> pde_c = mpt_c_lct(pde_block.beta);
            const complex<double> rhs_c = mpt_c_lct(rhs_block.beta);

            return build_coupled_pde_args(
                signal, r_, μ_, σ_,
                atoms_count, sys_rows, slow.σ,
                [&slow, &pde_block, pde_xi, &pde_c](double x_s, double μ_s, double σ_s) -> optional<MTransformDerivatives> {
                    const auto shape = nig_shape_parameters(σ_s, slow.skewness, slow.excess_kurtosis);
                    if (!shape.has_value()) {
                        return nullopt;
                    }
                    return hyperbolic_m_transform_and_derivs(pde_block, pde_xi, pde_c, x_s, μ_s, σ_s, shape->α, shape->β);
                },
                [&slow](size_t col, double x_s, double μ_s, double σ_s) -> optional<complex<double>> {
                    const auto shape = nig_shape_parameters(σ_s, slow.skewness, slow.excess_kurtosis);
                    if (!shape.has_value()) {
                        return nullopt;
                    }
                    return hyperbolic_prt(col, x_s, μ_s, σ_s, shape->α, shape->β);
                },
                [&slow, &rhs_block, rhs_xi, &rhs_c](double x_s, double μ_s, double σ_s) -> optional<complex<double>> {
                    const auto shape = nig_shape_parameters(σ_s, slow.skewness, slow.excess_kurtosis);
                    if (!shape.has_value()) {
                        return nullopt;
                    }
                    return hyperbolic_chirp_free_target(rhs_block.beta, rhs_xi, rhs_c, x_s, μ_s, σ_s, shape->α, shape->β);
                }
            );
        }
    }

    optional<PDEMatrixTransformArgs> hyperbolic_pde_mpt_args(
        const Signal & signal,
        const vector<double> & r_,
        const vector<double> & μ_,
        const vector<double> & σ_,
        size_t sys_rows,
        const CanonicalSL2Block & pde_block,
        double pde_xi,
        const CanonicalSL2Block & rhs_block,
        double rhs_xi
    ) {
        optional<SlowWindowMoments> slow_cache;
        return build_hyperbolic_pde_mpt_args_impl(signal, r_, μ_, σ_, sys_rows, pde_block, pde_xi, rhs_block, rhs_xi, slow_cache);
    }

    vector<events::Signal> GaussianPDEMatrixProductTransform::process_signals(const vector<events::Signal> & signals) {
        return run_process_signals(
            signals,
            [this](const Signal & signal, const vector<double> & r, const vector<double> & μ, const vector<double> & σ) {
                return gaussian_pde_mpt_args(signal, r, μ, σ, sys_rows_, pde_block_, pde_xi_, rhs_block_, rhs_xi_);
            },
            [](const Signal & signal, const vector<double> &, const vector<double> & μ, const vector<double> & σ) -> optional<double> {
                return distributions::normal::cdf(signal.r(), μ.back(), σ.back());
            },
            [this](
                const Signal & signal,
                const vector<double> & r,
                const vector<double> & μ,
                const vector<double> & σ,
                double scale,
                const Eigen::Matrix<complex<double>, PDE_MT_PDE_TERMS, 1> & theta,
                const Eigen::VectorXcd & alpha
            ) -> double {
                const size_t n = atoms_count_;
                if (r.size() < n - 1 || μ.size() < max<size_t>(n - 1, 2) || σ.size() < max<size_t>(n - 1, 2) ||
                    !isfinite(scale) || scale <= 0.0) {
                    return 0.0;
                }
                const double inv_s = 1.0 / scale;
                const double curr_r = signal.r();
                const double curr_μ = (isfinite(signal.μ()) && isfinite(signal.σ()) && signal.σ() > 0.0) ? signal.μ() : μ.back();
                const double curr_σ = (isfinite(signal.μ()) && isfinite(signal.σ()) && signal.σ() > 0.0) ? signal.σ() : σ.back();
                if (!isfinite(curr_r) || !isfinite(curr_μ) || !isfinite(curr_σ) || curr_σ <= 0.0) {
                    return 0.0;
                }

                // Forward M-domain PDE contribution w_fwd^T * theta at bar t
                const double x_t_s = curr_r * inv_s;
                const MTransformDerivatives d0 = gaussian_m_transform_and_derivs(pde_block_, pde_xi_, pde_c_, x_t_s, curr_μ * inv_s, curr_σ * inv_s);
                const MTransformDerivatives d1 = gaussian_m_transform_and_derivs(pde_block_, pde_xi_, pde_c_, x_t_s, μ.back() * inv_s, σ.back() * inv_s);
                const MTransformDerivatives d2 = gaussian_m_transform_and_derivs(pde_block_, pde_xi_, pde_c_, x_t_s, μ[μ.size() - 2] * inv_s, σ[σ.size() - 2] * inv_s);
                if (!m_derivs_finite(d0) || !m_derivs_finite(d1) || !m_derivs_finite(d2)) {
                    return 0.0;
                }

                complex<double> hat_b = theta(0) * (d0.val - 2.0 * d1.val + d2.val)
                                      + theta(1) * (d0.val - d1.val)
                                      + theta(2) * d0.dxx
                                      + theta(3) * d0.dx;

                // Forward multi-scale MPT packet contribution p_fwd^T * alpha
                const size_t base = r.size() - (n - 1);
                for (size_t j = 0; j < n; ++j) {
                    const double x_j = (j + 1 < n) ? r[base + j] : curr_r;
                    const double μ_j = (j + 1 < n) ? μ[base + j] : curr_μ;
                    const double σ_j = (j + 1 < n) ? σ[base + j] : curr_σ;
                    hat_b += alpha(static_cast<Eigen::Index>(j)) * gaussian_mpt(j, x_j * inv_s, μ_j * inv_s, σ_j * inv_s);
                }

                return invert_chirp_free_gaussian_return(
                    hat_b, rhs_block_.beta, rhs_xi_, rhs_c_, curr_μ * inv_s, curr_σ * inv_s, scale
                );
            }
        );
    }

    vector<events::Signal> HyperbolicPDEMatrixProductTransform::process_signals(const vector<events::Signal> & signals) {
        optional<SlowWindowMoments> slow_cache;
        return run_process_signals(
            signals,
            [this, &slow_cache](const Signal & signal, const vector<double> & r, const vector<double> & μ, const vector<double> & σ) {
                return build_hyperbolic_pde_mpt_args_impl(signal, r, μ, σ, sys_rows_, pde_block_, pde_xi_, rhs_block_, rhs_xi_, slow_cache);
            },
            [&slow_cache](const Signal & signal, const vector<double> &, const vector<double> & μ, const vector<double> & σ) -> optional<double> {
                if (!slow_cache.has_value()) {
                    return nullopt;
                }
                const auto shape = nig_shape_parameters(σ.back(), slow_cache->skewness, slow_cache->excess_kurtosis);
                if (!shape.has_value()) {
                    return nullopt;
                }
                return nig_cdf_gh(signal.r(), μ.back(), σ.back(), shape->α, shape->β);
            },
            [this, &slow_cache](
                const Signal & signal,
                const vector<double> & r,
                const vector<double> & μ,
                const vector<double> & σ,
                double scale,
                const Eigen::Matrix<complex<double>, PDE_MT_PDE_TERMS, 1> & theta,
                const Eigen::VectorXcd & alpha
            ) -> double {
                const size_t n = atoms_count_;
                if (!slow_cache.has_value() || r.size() < n - 1 || μ.size() < max<size_t>(n - 1, 2) || σ.size() < max<size_t>(n - 1, 2) ||
                    !isfinite(scale) || scale <= 0.0) {
                    return 0.0;
                }
                const double inv_s = 1.0 / scale;
                const double curr_r = signal.r();
                const double curr_μ = (isfinite(signal.μ()) && isfinite(signal.σ()) && signal.σ() > 0.0) ? signal.μ() : μ.back();
                const double curr_σ = (isfinite(signal.μ()) && isfinite(signal.σ()) && signal.σ() > 0.0) ? signal.σ() : σ.back();
                if (!isfinite(curr_r) || !isfinite(curr_μ) || !isfinite(curr_σ) || curr_σ <= 0.0) {
                    return 0.0;
                }

                const auto s0 = nig_shape_parameters(curr_σ * inv_s, slow_cache->skewness, slow_cache->excess_kurtosis);
                const auto s1 = nig_shape_parameters(σ.back() * inv_s, slow_cache->skewness, slow_cache->excess_kurtosis);
                const auto s2 = nig_shape_parameters(σ[σ.size() - 2] * inv_s, slow_cache->skewness, slow_cache->excess_kurtosis);
                if (!s0.has_value() || !s1.has_value() || !s2.has_value()) {
                    return 0.0;
                }

                const double x_t_s = curr_r * inv_s;
                const MTransformDerivatives d0 = hyperbolic_m_transform_and_derivs(pde_block_, pde_xi_, pde_c_, x_t_s, curr_μ * inv_s, curr_σ * inv_s, s0->α, s0->β);
                const MTransformDerivatives d1 = hyperbolic_m_transform_and_derivs(pde_block_, pde_xi_, pde_c_, x_t_s, μ.back() * inv_s, σ.back() * inv_s, s1->α, s1->β);
                const MTransformDerivatives d2 = hyperbolic_m_transform_and_derivs(pde_block_, pde_xi_, pde_c_, x_t_s, μ[μ.size() - 2] * inv_s, σ[σ.size() - 2] * inv_s, s2->α, s2->β);
                if (!m_derivs_finite(d0) || !m_derivs_finite(d1) || !m_derivs_finite(d2)) {
                    return 0.0;
                }

                complex<double> hat_b = theta(0) * (d0.val - 2.0 * d1.val + d2.val)
                                      + theta(1) * (d0.val - d1.val)
                                      + theta(2) * d0.dxx
                                      + theta(3) * d0.dx;

                const size_t base = r.size() - (n - 1);
                for (size_t j = 0; j < n; ++j) {
                    const double x_j = (j + 1 < n) ? r[base + j] : curr_r;
                    const double μ_j = (j + 1 < n) ? μ[base + j] : curr_μ;
                    const double σ_j = (j + 1 < n) ? σ[base + j] : curr_σ;
                    const auto shape_j = nig_shape_parameters(σ_j * inv_s, slow_cache->skewness, slow_cache->excess_kurtosis);
                    if (!shape_j.has_value()) {
                        return 0.0;
                    }
                    hat_b += alpha(static_cast<Eigen::Index>(j)) * hyperbolic_mpt(j, x_j * inv_s, μ_j * inv_s, σ_j * inv_s, shape_j->α, shape_j->β);
                }

                return invert_chirp_free_hyperbolic_return(
                    hat_b, rhs_block_.beta, rhs_xi_, rhs_c_, curr_μ * inv_s, curr_σ * inv_s, s0->α, s0->β, scale
                );
            }
        );
    }

    // =========================================================================
    // Specialization Case: Prime Ratio PDE Packet (SL(20, R), prime y, n = 9 or compact n = 7)
    // =========================================================================

    GaussianPDEPrimeRatioTransform::GaussianPDEPrimeRatioTransform(
        PDESolveMode solve_mode,
        size_t atoms_count,
        double ridge_lambda,
        const PrimeRatioMatrix & pde_matrix,
        const PrimeRatioMatrix & rhs_matrix
    ): PDEAndMatrixTransform(
        clamp<size_t>(atoms_count, 3, static_cast<size_t>(PRIME_RATIO_MATRICES_COUNT)),
        default_sys_rows(clamp<size_t>(atoms_count, 3, static_cast<size_t>(PRIME_RATIO_MATRICES_COUNT)), solve_mode),
        solve_mode,
        ridge_lambda,
        prt_canonical_sl2(pde_matrix),
        prt_weyl_shift(pde_matrix, PRIME_RATIO_Y),
        prt_canonical_sl2(rhs_matrix),
        prt_weyl_shift(rhs_matrix, PRIME_RATIO_Y),
        make_prt_omegas(atoms_count),
        make_prt_weyl_shifts(atoms_count)
    ) {}

    HyperbolicPDEPrimeRatioTransform::HyperbolicPDEPrimeRatioTransform(
        PDESolveMode solve_mode,
        size_t atoms_count,
        double ridge_lambda,
        const PrimeRatioMatrix & pde_matrix,
        const PrimeRatioMatrix & rhs_matrix
    ): PDEAndMatrixTransform(
        clamp<size_t>(atoms_count, 3, static_cast<size_t>(PRIME_RATIO_MATRICES_COUNT)),
        default_sys_rows(clamp<size_t>(atoms_count, 3, static_cast<size_t>(PRIME_RATIO_MATRICES_COUNT)), solve_mode),
        solve_mode,
        ridge_lambda,
        prt_canonical_sl2(pde_matrix),
        prt_weyl_shift(pde_matrix, PRIME_RATIO_Y),
        prt_canonical_sl2(rhs_matrix),
        prt_weyl_shift(rhs_matrix, PRIME_RATIO_Y),
        make_prt_omegas(atoms_count),
        make_prt_weyl_shifts(atoms_count)
    ) {}

    optional<PDEMatrixTransformArgs> gaussian_pde_prt_args(
        const Signal & signal,
        const vector<double> & r_,
        const vector<double> & μ_,
        const vector<double> & σ_,
        size_t atoms_count,
        size_t sys_rows,
        const CanonicalSL2Block & pde_block,
        double pde_xi,
        const CanonicalSL2Block & rhs_block,
        double rhs_xi
    ) {
        const size_t n = clamp<size_t>(atoms_count, 3, static_cast<size_t>(PRIME_RATIO_MATRICES_COUNT));
        const auto base = trailing_mean_and_scale(r_, static_cast<size_t>(PDE_MT_SCALE_WINDOW));
        if (!base.has_value()) {
            return nullopt;
        }
        const complex<double> pde_c = mpt_c_lct(pde_block.beta);
        const complex<double> rhs_c = mpt_c_lct(rhs_block.beta);

        return build_coupled_pde_args(
            signal, r_, μ_, σ_,
            n, sys_rows, base->second,
            [&pde_block, pde_xi, &pde_c](double x_s, double μ_s, double σ_s) -> optional<MTransformDerivatives> {
                return gaussian_m_transform_and_derivs(pde_block, pde_xi, pde_c, x_s, μ_s, σ_s);
            },
            [](size_t col, double x_s, double μ_s, double σ_s) -> optional<complex<double>> {
                return gaussian_prt(col, x_s, μ_s, σ_s);
            },
            [&rhs_block, rhs_xi, &rhs_c](double x_s, double μ_s, double σ_s) -> optional<complex<double>> {
                return gaussian_chirp_free_target(rhs_block.beta, rhs_xi, rhs_c, x_s, μ_s, σ_s);
            }
        );
    }

    optional<PDEMatrixTransformArgs> hyperbolic_pde_prt_args(
        const Signal & signal,
        const vector<double> & r_,
        const vector<double> & μ_,
        const vector<double> & σ_,
        size_t atoms_count,
        size_t sys_rows,
        const CanonicalSL2Block & pde_block,
        double pde_xi,
        const CanonicalSL2Block & rhs_block,
        double rhs_xi
    ) {
        const size_t n = clamp<size_t>(atoms_count, 3, static_cast<size_t>(PRIME_RATIO_MATRICES_COUNT));
        optional<SlowWindowMoments> slow_cache;
        return build_hyperbolic_pde_prt_args_impl(signal, r_, μ_, σ_, n, sys_rows, pde_block, pde_xi, rhs_block, rhs_xi, slow_cache);
    }

    vector<events::Signal> GaussianPDEPrimeRatioTransform::process_signals(const vector<events::Signal> & signals) {
        return run_process_signals(
            signals,
            [this](const Signal & signal, const vector<double> & r, const vector<double> & μ, const vector<double> & σ) {
                return gaussian_pde_prt_args(signal, r, μ, σ, atoms_count_, sys_rows_, pde_block_, pde_xi_, rhs_block_, rhs_xi_);
            },
            [](const Signal & signal, const vector<double> &, const vector<double> & μ, const vector<double> & σ) -> optional<double> {
                return distributions::normal::cdf(signal.r(), μ.back(), σ.back());
            },
            [this](
                const Signal & signal,
                const vector<double> & r,
                const vector<double> & μ,
                const vector<double> & σ,
                double scale,
                const Eigen::Matrix<complex<double>, PDE_MT_PDE_TERMS, 1> & theta,
                const Eigen::VectorXcd & alpha
            ) -> double {
                const size_t n = atoms_count_;
                if (r.size() < n - 1 || μ.size() < max<size_t>(n - 1, 2) || σ.size() < max<size_t>(n - 1, 2) ||
                    !isfinite(scale) || scale <= 0.0) {
                    return 0.0;
                }
                const double inv_s = 1.0 / scale;
                const double curr_r = signal.r();
                const double curr_μ = (isfinite(signal.μ()) && isfinite(signal.σ()) && signal.σ() > 0.0) ? signal.μ() : μ.back();
                const double curr_σ = (isfinite(signal.μ()) && isfinite(signal.σ()) && signal.σ() > 0.0) ? signal.σ() : σ.back();
                if (!isfinite(curr_r) || !isfinite(curr_μ) || !isfinite(curr_σ) || curr_σ <= 0.0) {
                    return 0.0;
                }

                const double x_t_s = curr_r * inv_s;
                const MTransformDerivatives d0 = gaussian_m_transform_and_derivs(pde_block_, pde_xi_, pde_c_, x_t_s, curr_μ * inv_s, curr_σ * inv_s);
                const MTransformDerivatives d1 = gaussian_m_transform_and_derivs(pde_block_, pde_xi_, pde_c_, x_t_s, μ.back() * inv_s, σ.back() * inv_s);
                const MTransformDerivatives d2 = gaussian_m_transform_and_derivs(pde_block_, pde_xi_, pde_c_, x_t_s, μ[μ.size() - 2] * inv_s, σ[σ.size() - 2] * inv_s);
                if (!m_derivs_finite(d0) || !m_derivs_finite(d1) || !m_derivs_finite(d2)) {
                    return 0.0;
                }

                complex<double> hat_b = theta(0) * (d0.val - 2.0 * d1.val + d2.val)
                                      + theta(1) * (d0.val - d1.val)
                                      + theta(2) * d0.dxx
                                      + theta(3) * d0.dx;

                const size_t base = r.size() - (n - 1);
                for (size_t j = 0; j < n; ++j) {
                    const double x_j = (j + 1 < n) ? r[base + j] : curr_r;
                    const double μ_j = (j + 1 < n) ? μ[base + j] : curr_μ;
                    const double σ_j = (j + 1 < n) ? σ[base + j] : curr_σ;
                    hat_b += alpha(static_cast<Eigen::Index>(j)) * gaussian_prt(j, x_j * inv_s, μ_j * inv_s, σ_j * inv_s);
                }

                return invert_chirp_free_gaussian_return(
                    hat_b, rhs_block_.beta, rhs_xi_, rhs_c_, curr_μ * inv_s, curr_σ * inv_s, scale
                );
            }
        );
    }

    vector<events::Signal> HyperbolicPDEPrimeRatioTransform::process_signals(const vector<events::Signal> & signals) {
        optional<SlowWindowMoments> slow_cache;
        return run_process_signals(
            signals,
            [this, &slow_cache](const Signal & signal, const vector<double> & r, const vector<double> & μ, const vector<double> & σ) {
                return build_hyperbolic_pde_prt_args_impl(signal, r, μ, σ, atoms_count_, sys_rows_, pde_block_, pde_xi_, rhs_block_, rhs_xi_, slow_cache);
            },
            [&slow_cache](const Signal & signal, const vector<double> &, const vector<double> & μ, const vector<double> & σ) -> optional<double> {
                if (!slow_cache.has_value()) {
                    return nullopt;
                }
                const auto shape = nig_shape_parameters(σ.back(), slow_cache->skewness, slow_cache->excess_kurtosis);
                if (!shape.has_value()) {
                    return nullopt;
                }
                return nig_cdf_gh(signal.r(), μ.back(), σ.back(), shape->α, shape->β);
            },
            [this, &slow_cache](
                const Signal & signal,
                const vector<double> & r,
                const vector<double> & μ,
                const vector<double> & σ,
                double scale,
                const Eigen::Matrix<complex<double>, PDE_MT_PDE_TERMS, 1> & theta,
                const Eigen::VectorXcd & alpha
            ) -> double {
                const size_t n = atoms_count_;
                if (!slow_cache.has_value() || r.size() < n - 1 || μ.size() < max<size_t>(n - 1, 2) || σ.size() < max<size_t>(n - 1, 2) ||
                    !isfinite(scale) || scale <= 0.0) {
                    return 0.0;
                }
                const double inv_s = 1.0 / scale;
                const double curr_r = signal.r();
                const double curr_μ = (isfinite(signal.μ()) && isfinite(signal.σ()) && signal.σ() > 0.0) ? signal.μ() : μ.back();
                const double curr_σ = (isfinite(signal.μ()) && isfinite(signal.σ()) && signal.σ() > 0.0) ? signal.σ() : σ.back();
                if (!isfinite(curr_r) || !isfinite(curr_μ) || !isfinite(curr_σ) || curr_σ <= 0.0) {
                    return 0.0;
                }

                const auto s0 = nig_shape_parameters(curr_σ * inv_s, slow_cache->skewness, slow_cache->excess_kurtosis);
                const auto s1 = nig_shape_parameters(σ.back() * inv_s, slow_cache->skewness, slow_cache->excess_kurtosis);
                const auto s2 = nig_shape_parameters(σ[σ.size() - 2] * inv_s, slow_cache->skewness, slow_cache->excess_kurtosis);
                if (!s0.has_value() || !s1.has_value() || !s2.has_value()) {
                    return 0.0;
                }

                const double x_t_s = curr_r * inv_s;
                const MTransformDerivatives d0 = hyperbolic_m_transform_and_derivs(pde_block_, pde_xi_, pde_c_, x_t_s, curr_μ * inv_s, curr_σ * inv_s, s0->α, s0->β);
                const MTransformDerivatives d1 = hyperbolic_m_transform_and_derivs(pde_block_, pde_xi_, pde_c_, x_t_s, μ.back() * inv_s, σ.back() * inv_s, s1->α, s1->β);
                const MTransformDerivatives d2 = hyperbolic_m_transform_and_derivs(pde_block_, pde_xi_, pde_c_, x_t_s, μ[μ.size() - 2] * inv_s, σ[σ.size() - 2] * inv_s, s2->α, s2->β);
                if (!m_derivs_finite(d0) || !m_derivs_finite(d1) || !m_derivs_finite(d2)) {
                    return 0.0;
                }

                complex<double> hat_b = theta(0) * (d0.val - 2.0 * d1.val + d2.val)
                                      + theta(1) * (d0.val - d1.val)
                                      + theta(2) * d0.dxx
                                      + theta(3) * d0.dx;

                const size_t base = r.size() - (n - 1);
                for (size_t j = 0; j < n; ++j) {
                    const double x_j = (j + 1 < n) ? r[base + j] : curr_r;
                    const double μ_j = (j + 1 < n) ? μ[base + j] : curr_μ;
                    const double σ_j = (j + 1 < n) ? σ[base + j] : curr_σ;
                    const auto shape_j = nig_shape_parameters(σ_j * inv_s, slow_cache->skewness, slow_cache->excess_kurtosis);
                    if (!shape_j.has_value()) {
                        return 0.0;
                    }
                    hat_b += alpha(static_cast<Eigen::Index>(j)) * hyperbolic_prt(j, x_j * inv_s, μ_j * inv_s, σ_j * inv_s, shape_j->α, shape_j->β);
                }

                return invert_chirp_free_hyperbolic_return(
                    hat_b, rhs_block_.beta, rhs_xi_, rhs_c_, curr_μ * inv_s, curr_σ * inv_s, s0->α, s0->β, scale
                );
            }
        );
    }
}
