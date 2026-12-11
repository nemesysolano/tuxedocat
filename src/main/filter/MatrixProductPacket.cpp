#include "MatrixProductPacket.h"
#include <Eigen/QR>
#include <algorithm>
#include <boost/math/special_functions/bessel.hpp>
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
            double c;
        };

        /// 40-point symmetric Gauss-Hermite positive nodes $z_q = \sqrt{2} x_q > 0$ and standard-normal weights $w_q = W_q / \sqrt{\pi}$ (16 active pairs > 1e-17).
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

        /// Standardized slow-window moments (μ, σ, S, K) for the Dual-Window Hyperbolic Matrix Product Packet.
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

        /// Map slow skewness/kurtosis and fast scale σ into NIG (λ = -0.5) parameters (α, β, γ, c).
        optional<HyperbolicShapeParams> nig_shape_parameters(
            double σ,
            double skewness,
            double excess_kurtosis,
            bool compute_normalizer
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

            double c = 0.0;
            if (compute_normalizer) {
                constexpr double λ = -0.5;
                constexpr double inv_sqrt_2pi = 1.0 / ce_sqrt(2.0 * numbers::pi);
                const double bessel_arg = σ * γ;
                const double bessel_val = boost::math::cyl_bessel_k(λ, bessel_arg);
                c = pow(γ, λ) * inv_sqrt_2pi / (pow(α, λ - 0.5) * pow(σ, λ) * bessel_val);
                if (!isfinite(bessel_val) || bessel_val <= 0.0 || !isfinite(c) || c <= 0.0) {
                    return nullopt;
                }
            }
            return HyperbolicShapeParams{α, β, γ, c};
        }

        /// Exact O(1) closed-form Gaussian Matrix Product Transform \mathcal{M}_{(M,z)}[\mathcal{N}(\mu, v)](x)
        /// for induced canonical SL(2, R) block L = [a, b; c, d], Weyl shift \xi = (z^T M z) / (z^T z) - 1, and variance v = \sigma^2 > 0.
        complex<double> eval_gaussian_mpt_variance(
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
                // \mathcal{M}_{(M,z)}[f](x) = \frac{\exp(i [c x^2 / (2a) + \xi x / a])}{\sqrt{a}} f(x / a)
                constexpr double inv_sqrt_2pi = 1.0 / ce_sqrt(2.0 * numbers::pi);
                const double u = x / a;
                const double diff = u - μ;
                const double re = -0.5 * (diff * diff) / v;
                const double im = ((0.5 * c * x + xi) / a) * x;
                const complex<double> sqrt_a_sigma = sqrt(complex<double>(a * v, 0.0));
                return (inv_sqrt_2pi / sqrt_a_sigma) * exp(complex<double>(re, im));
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
            const complex<double> denom(1.0, -(a * inv_b) * v);
            return (c_b / sqrt(denom)) * exp(complex<double>(re, im));
        }

        /// Generalized Hyperbolic NIG (\lambda = -0.5) Matrix Product Transform \mathcal{M}_{(M,z)}[f_h](x).
        complex<double> eval_hyperbolic_mpt(
            const CanonicalSL2Block & L,
            double xi,
            const complex<double> & c_b,
            double x,
            double μ,
            double σ,
            double α,
            double β
        ) {
            const double abs_β = abs(β);
            const double γ2 = (α - abs_β) * (α + abs_β);
            const double γ = sqrt(γ2);
            const double σ_γ = σ * γ;
            if (!isfinite(γ) || γ <= 0.0 || !isfinite(σ_γ) || σ_γ <= 0.0) {
                constexpr double nan = numeric_limits<double>::quiet_NaN();
                return complex<double>(nan, nan);
            }

            // Singular branch b = 0: \mathcal{M}_{(M,z)}[f_h](x) = \frac{\exp(i [c x^2 / (2a) + \xi x / a])}{\sqrt{a}} f_h(x / a)
            if (abs(L.beta) <= 1e-15) {
                if (abs(L.alpha) <= 1e-15) {
                    constexpr double nan = numeric_limits<double>::quiet_NaN();
                    return complex<double>(nan, nan);
                }
                constexpr double λ = -0.5;
                constexpr double inv_sqrt_2pi = 1.0 / ce_sqrt(2.0 * numbers::pi);
                const double bessel_val = boost::math::cyl_bessel_k(λ, σ_γ);
                if (!isfinite(bessel_val) || bessel_val <= 0.0) {
                    constexpr double nan = numeric_limits<double>::quiet_NaN();
                    return complex<double>(nan, nan);
                }
                const double norm_c = pow(γ, λ) * inv_sqrt_2pi / (pow(α, λ - 0.5) * pow(σ, λ) * bessel_val);
                const double pdf_val = distributions::hypebolic::pdf(x / L.alpha, σ, μ, α, β, norm_c);
                const complex<double> phase = exp(complex<double>(0.0, ((0.5 * L.gamma * x + xi) / L.alpha) * x));
                return (phase / sqrt(complex<double>(L.alpha, 0.0))) * pdf_val;
            }

            // Chirp-free fast path a = 0 (b != 0): exact O(1) elementary NIG evaluation at shifted frequency u = \xi - x / b
            if (abs(L.alpha) <= 1e-15) {
                constexpr double sqrt_2pi = ce_sqrt(2.0 * numbers::pi);
                const double u = xi - (x / L.beta);
                const complex<double> out_chirp = exp(complex<double>(0.0, (0.5 * L.delta / L.beta) * x * x));
                return (c_b * sqrt_2pi) * out_chirp * hyperbolic_fourier(u, μ, σ, α, β);
            }

            // General symplectic case (a != 0, b != 0): 16-pair symmetric Gauss-Hermite subordinator quadrature
            const double four_σ2 = 4.0 * σ * σ;
            const double inv_four_γ2 = 0.25 / γ2;
            const double four_σ_γ = 4.0 * σ_γ;

            complex<double> accum(0.0, 0.0);
            for (size_t q = 0; q < NIG_GH_HALF_POINTS; ++q) {
                const double z = NIG_GH_Z_POS[q];
                const double w = NIG_GH_W_POS[q];
                const double rad_z = sqrt(z * z + four_σ_γ);
                const double sum_rz = rad_z + z;
                const double sum_rz2 = sum_rz * sum_rz;
                const double z_over_rad = z / rad_z;

                const double v_pos = four_σ2 / sum_rz2;
                const double w_pos = w * (1.0 + z_over_rad);

                const double v_neg = sum_rz2 * inv_four_γ2;
                const double w_neg = w * (1.0 - z_over_rad);

                accum += w_pos * eval_gaussian_mpt_variance(L, xi, c_b, x, μ + β * v_pos, v_pos)
                       + w_neg * eval_gaussian_mpt_variance(L, xi, c_b, x, μ + β * v_neg, v_neg);
            }
            return accum;
        }

        /// Assemble the MPT LHS matrix X and target Fourier RHS vector y.
        template <typename LhsEvaluator, typename RhsEvaluator>
        optional<MatrixProductPacketArgs> build_matrix_product_args(
            const Signal & signal,
            const vector<double> & r_,
            const vector<double> & μ_,
            const vector<double> & σ_,
            double s,
            LhsEvaluator && eval_lhs,
            RhsEvaluator && eval_rhs
        ) {
            constexpr size_t cols = static_cast<size_t>(MATRIX_PRODUCT_SYS_COLUMNS); // n
            constexpr size_t rows = static_cast<size_t>(MATRIX_PRODUCT_SYS_ROWS);    // m_rows
            constexpr size_t sys_len = rows * cols;                                  // m_rows * n
            constexpr size_t scale_window = static_cast<size_t>(MATRIX_PRODUCT_SCALE_WINDOW);
            constexpr size_t lookback = static_cast<size_t>(MATRIX_PRODUCT_LOOKBACK_WINDOW);
            static_assert(lookback >= scale_window && lookback >= sys_len);

            if (r_.size() < lookback || μ_.size() < sys_len || σ_.size() < sys_len || !isfinite(s) || s <= 0.0) {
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

            Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_ROWS, MATRIX_PRODUCT_SYS_COLUMNS> X;
            Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_ROWS, 1> y;

            for (size_t row = 0; row < rows; ++row) {
                for (size_t col = 0; col < cols; ++col) {
                    const size_t k = row * cols + col;
                    const double x_k = r_[r_base + k];
                    const double μ_k = μ_[μ_base + k];
                    const double σ_k = σ_[σ_base + k];
                    if (!isfinite(x_k) || !isfinite(μ_k) || !isfinite(σ_k) || σ_k <= 0.0) {
                        return nullopt;
                    }

                    const optional<complex<double>> term = eval_lhs(col, x_k * inv_s, μ_k * inv_s, σ_k * inv_s);
                    if (!term.has_value() || !isfinite(term->real()) || !isfinite(term->imag())) {
                        return nullopt;
                    }
                    X(static_cast<Eigen::Index>(row), static_cast<Eigen::Index>(col)) = *term;
                }

                // Row `row` RHS: \mathcal{F}[f_{(row+1)n - 1}](x_{(row+1)n}); final row uses current `signal.r()` for x_{mn}.
                const size_t rhs_density_offset = (row + 1) * cols - 1;
                const double μ_prev = μ_[μ_base + rhs_density_offset];
                const double σ_prev = σ_[σ_base + rhs_density_offset];
                const double x_next = (row + 1 < rows) ? r_[r_base + (row + 1) * cols] : x_t;
                if (!isfinite(x_next) || !isfinite(μ_prev) || !isfinite(σ_prev) || σ_prev <= 0.0) {
                    return nullopt;
                }

                const optional<complex<double>> rhs = eval_rhs(x_next * inv_s, μ_prev * inv_s, σ_prev * inv_s);
                if (!rhs.has_value() || !isfinite(rhs->real()) || !isfinite(rhs->imag())) {
                    return nullopt;
                }
                y(static_cast<Eigen::Index>(row)) = *rhs;
            }

            return MatrixProductPacketArgs(signal.symbol(), X, y, s);
        }

        optional<MatrixProductPacketArgs> build_hyperbolic_matrix_product_args(
            const Signal & signal,
            const vector<double> & r_,
            const vector<double> & μ_,
            const vector<double> & σ_,
            optional<SlowWindowMoments> & slow_out
        ) {
            slow_out = trailing_slow_moments(r_, static_cast<size_t>(MATRIX_PRODUCT_SCALE_WINDOW));
            if (!slow_out.has_value()) {
                return nullopt;
            }
            const auto & slow = *slow_out;
            return build_matrix_product_args(
                signal, r_, μ_, σ_, slow.σ,
                [&slow](size_t col, double x_scaled, double μ_scaled, double σ_scaled) -> optional<complex<double>> {
                    const auto shape = nig_shape_parameters(σ_scaled, slow.skewness, slow.excess_kurtosis, false);
                    if (!shape.has_value()) {
                        return nullopt;
                    }
                    return hyperbolic_mpt(col, x_scaled, μ_scaled, σ_scaled, shape->α, shape->β);
                },
                [&slow](double x_scaled, double μ_scaled, double σ_scaled) -> optional<complex<double>> {
                    const auto shape = nig_shape_parameters(σ_scaled, slow.skewness, slow.excess_kurtosis, false);
                    if (!shape.has_value()) {
                        return nullopt;
                    }
                    return hyperbolic_fourier(x_scaled, μ_scaled, σ_scaled, shape->α, shape->β);
                }
            );
        }

        bool matrix_all_finite(const MatrixMxM & M) noexcept {
            for (const auto & row : M.m) {
                for (double v : row) {
                    if (!isfinite(v)) {
                        return false;
                    }
                }
            }
            return true;
        }
    }

    complex<double> gaussian_mpt(
        const MatrixMxM & M,
        const array<double, MATRIX_PRODUCT_DIM> & z,
        double x,
        double μ,
        double σ
    ) {
        if (!isfinite(x) || !isfinite(μ) || !isfinite(σ) || σ <= 0.0 ||
            !matrix_all_finite(M) ||
            !ranges::all_of(z, [](double v) { return isfinite(v); })) {
            constexpr double nan = numeric_limits<double>::quiet_NaN();
            return complex<double>(nan, nan);
        }
        const double z_norm_sq = mpt_norm_sq(z);
        const double d2 = mpt_leading_minor2(M);
        const double kappa = mpt_quadratic_form(M, z);
        if (!isfinite(z_norm_sq) || z_norm_sq <= 1e-30 || !isfinite(d2) || d2 <= 1e-15 || !isfinite(kappa) || abs(kappa) <= 1e-15) {
            constexpr double nan = numeric_limits<double>::quiet_NaN();
            return complex<double>(nan, nan);
        }
        const CanonicalSL2Block L = mpt_canonical_sl2(M);
        const double xi = (kappa / z_norm_sq) - 1.0;
        return eval_gaussian_mpt_variance(L, xi, mpt_c_lct(L.beta), x, μ, σ * σ);
    }

    complex<double> gaussian_mpt(size_t matrix_index, double x, double μ, double σ) {
        if (matrix_index >= static_cast<size_t>(MATRIX_PRODUCT_MATRICES_COUNT) ||
            !isfinite(x) || !isfinite(μ) || !isfinite(σ) || σ <= 0.0) {
            constexpr double nan = numeric_limits<double>::quiet_NaN();
            return complex<double>(nan, nan);
        }
        return eval_gaussian_mpt_variance(
            MATRIX_PRODUCT_CANONICAL_BLOCKS[matrix_index],
            MATRIX_PRODUCT_WEYL_SHIFTS[matrix_index],
            MATRIX_PRODUCT_C_PREFACTORS[matrix_index],
            x,
            μ,
            σ * σ
        );
    }

    complex<double> hyperbolic_mpt(
        const MatrixMxM & M,
        const array<double, MATRIX_PRODUCT_DIM> & z,
        double x,
        double μ,
        double σ,
        double α,
        double β
    ) {
        if (!isfinite(x) || !isfinite(μ) || !isfinite(σ) || σ <= 0.0 ||
            !isfinite(α) || !isfinite(β) || α <= abs(β) ||
            !matrix_all_finite(M) ||
            !ranges::all_of(z, [](double v) { return isfinite(v); })) {
            constexpr double nan = numeric_limits<double>::quiet_NaN();
            return complex<double>(nan, nan);
        }
        const double z_norm_sq = mpt_norm_sq(z);
        const double d2 = mpt_leading_minor2(M);
        const double kappa = mpt_quadratic_form(M, z);
        if (!isfinite(z_norm_sq) || z_norm_sq <= 1e-30 || !isfinite(d2) || d2 <= 1e-15 || !isfinite(kappa) || abs(kappa) <= 1e-15) {
            constexpr double nan = numeric_limits<double>::quiet_NaN();
            return complex<double>(nan, nan);
        }
        const CanonicalSL2Block L = mpt_canonical_sl2(M);
        const double xi = (kappa / z_norm_sq) - 1.0;
        return eval_hyperbolic_mpt(L, xi, mpt_c_lct(L.beta), x, μ, σ, α, β);
    }

    complex<double> hyperbolic_mpt(size_t matrix_index, double x, double μ, double σ, double α, double β) {
        if (matrix_index >= static_cast<size_t>(MATRIX_PRODUCT_MATRICES_COUNT) ||
            !isfinite(x) || !isfinite(μ) || !isfinite(σ) || σ <= 0.0 ||
            !isfinite(α) || !isfinite(β) || α <= abs(β)) {
            constexpr double nan = numeric_limits<double>::quiet_NaN();
            return complex<double>(nan, nan);
        }
        return eval_hyperbolic_mpt(
            MATRIX_PRODUCT_CANONICAL_BLOCKS[matrix_index],
            MATRIX_PRODUCT_WEYL_SHIFTS[matrix_index],
            MATRIX_PRODUCT_C_PREFACTORS[matrix_index],
            x,
            μ,
            σ,
            α,
            β
        );
    }

    MatrixProductPacketCoeff::MatrixProductPacketCoeff(
        const Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_COLUMNS, 1> & values,
        double r_squared
    ): values_(values.begin(), values.end()), r_squared_(r_squared) {
    }

    MatrixProductPacket::MatrixProductPacket():
        Filter(),
        initialized_rows_(),
        eigen_X_(Eigen::MatrixXcd::Zero(MATRIX_PRODUCT_SYS_ROWS, MATRIX_PRODUCT_SYS_COLUMNS)),
        eigen_y_(Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_ROWS, 1>::Zero()),
        eigen_coefficients_(Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_COLUMNS, 1>::Zero()),
        coeff_(),
        min_lookback_(MATRIX_PRODUCT_LOOKBACK_WINDOW),
        r_(unordered_map<string, vector<double>>()) {
    }

    int MatrixProductPacket::solve_system(const MatrixProductPacketArgs & args) {
        const auto & X = args.X();
        const auto & y = args.y();
        if (!isfinite(args.scale()) || args.scale() <= 0.0 || !X.allFinite() || !y.allFinite()) {
            return MATRIX_PRODUCT_UNSOLVABLE;
        }

        eigen_X_ = X;
        eigen_y_ = y;
        initialized_rows_[args.symbol()] = static_cast<size_t>(MATRIX_PRODUCT_SYS_ROWS);

        this->eigen_coefficients_ = eigen_X_.colPivHouseholderQr().solve(eigen_y_);
        if (!this->eigen_coefficients_.allFinite()) {
            return MATRIX_PRODUCT_UNSOLVABLE;
        }

        const Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_ROWS, 1> residuals = eigen_y_ - eigen_X_ * this->eigen_coefficients_;
        const double res = residuals.squaredNorm();
        const double total = (eigen_y_.array() - eigen_y_.mean()).abs2().sum();
        if (total <= 0.0 || !isfinite(res) || !isfinite(total)) {
            return MATRIX_PRODUCT_UNSOLVABLE;
        }

        const double r_squared = 1.0 - res / total;
        if (!isfinite(r_squared)) {
            return MATRIX_PRODUCT_UNSOLVABLE;
        }

        coeff_.map_eigen_coefficients(this->eigen_coefficients_, r_squared);
        return MATRIX_PRODUCT_SOLVED;
    }

    template <typename ArgsFn, typename CdfFn, typename PredFn>
    vector<events::Signal> MatrixProductPacket::run_process_signals(
        const vector<events::Signal> & signals,
        ArgsFn && make_args,
        CdfFn && eval_cdf,
        PredFn && eval_pred_return
    ) {
        vector<Signal> processed_signals;
        processed_signals.reserve(signals.size());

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

            optional<MatrixProductPacketArgs> args_result = make_args(signal, r, μ, σ);
            if (args_result.has_value() && solve_system(args_result.value()) == MATRIX_PRODUCT_SOLVED && coeff_.valid()) {
                TransformDiagnostics diag;
                diag.r_squared = coeff_.r_squared();

                // Spectral centroid & Rayleigh-normalized Weyl bias across SL(16, R) atoms
                double energy_sum = 0.0;
                double weighted_nu = 0.0;
                double weighted_xi = 0.0;
                for (size_t j = 0; j < static_cast<size_t>(MATRIX_PRODUCT_SYS_COLUMNS); ++j) {
                    const double ej = norm(this->eigen_coefficients_(static_cast<Eigen::Index>(j)));
                    energy_sum += ej;
                    weighted_nu += ej * abs(MATRIX_PRODUCT_OMEGAS[j]);
                    weighted_xi += ej * MATRIX_PRODUCT_WEYL_SHIFTS[j];
                }
                diag.spectral_centroid = (energy_sum > 1e-30 && isfinite(weighted_nu)) ? (weighted_nu / energy_sum) : 0.0;
                diag.weyl_bias = (energy_sum > 1e-30 && isfinite(weighted_xi)) ? (weighted_xi / energy_sum) : 0.0;

                // Per-symbol temporal coefficient drift ||alpha_t - alpha_{t-1}||_2 / ||alpha_{t-1}||_2
                auto prev_it = prev_coefficients_.find(symbol);
                if (prev_it != prev_coefficients_.end()) {
                    const double prev_norm = prev_it->second.norm();
                    const double diff_norm = (this->eigen_coefficients_ - prev_it->second).norm();
                    diag.coeff_drift = (prev_norm > 1e-12 && isfinite(diff_norm)) ? (diff_norm / prev_norm) : 0.0;
                    prev_it->second = this->eigen_coefficients_;
                } else {
                    diag.coeff_drift = 0.0;
                    prev_coefficients_.emplace(symbol, this->eigen_coefficients_);
                }

                // Forward one-step return synthesis using fitted operator alpha
                const double pred_r = eval_pred_return(signal, r, μ, σ, args_result->scale(), this->eigen_coefficients_);
                diag.predicted_return = isfinite(pred_r) ? pred_r : 0.0;

                // Evaluate CDF continuously on every solved bar
                const optional<double> p = eval_cdf(signal, r, μ, σ);
                const bool has_valid_p = p.has_value() && isfinite(*p);
                diag.p = has_valid_p ? *p : 0.0;

                // Strictly enforce R^2 > 0.95 AND tail probability gate (fixes R^2 <= 0.95 pass-through!)
                const bool passes_gate =
                    (diag.r_squared > MATRIX_PRODUCT_R2_THRESHOLD)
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

    vector<events::Signal> GaussianMatrixProductPacket::process_signals(const vector<events::Signal> & signals) {
        return run_process_signals(
            signals,
            [](const Signal & signal, const vector<double> & r, const vector<double> & μ, const vector<double> & σ) {
                return gaussian_matrix_product_args(signal, r, μ, σ);
            },
            [](const Signal & signal, const vector<double> &, const vector<double> & μ, const vector<double> & σ) -> optional<double> {
                return distributions::normal::cdf(signal.r(), μ.back(), σ.back());
            },
            [](
                const Signal & signal,
                const vector<double> & r,
                const vector<double> & μ,
                const vector<double> & σ,
                double scale,
                const Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_COLUMNS, 1> & coeffs
            ) -> double {
                constexpr size_t n = static_cast<size_t>(MATRIX_PRODUCT_SYS_COLUMNS);
                if (r.size() < n - 1 || μ.size() < n - 1 || σ.size() < n - 1 || !isfinite(scale) || scale <= 0.0) {
                    return 0.0;
                }
                const double inv_s = 1.0 / scale;
                const double curr_r = signal.r();
                const double curr_μ = (isfinite(signal.μ()) && isfinite(signal.σ()) && signal.σ() > 0.0) ? signal.μ() : μ.back();
                const double curr_σ = (isfinite(signal.μ()) && isfinite(signal.σ()) && signal.σ() > 0.0) ? signal.σ() : σ.back();
                if (!isfinite(curr_r) || !isfinite(curr_μ) || !isfinite(curr_σ) || curr_σ <= 0.0) {
                    return 0.0;
                }

                complex<double> hat_y(0.0, 0.0);
                const size_t base = r.size() - (n - 1);
                for (size_t j = 0; j < n; ++j) {
                    const double x_j = (j + 1 < n) ? r[base + j] : curr_r;
                    const double μ_j = (j + 1 < n) ? μ[base + j] : curr_μ;
                    const double σ_j = (j + 1 < n) ? σ[base + j] : curr_σ;
                    hat_y += coeffs(static_cast<Eigen::Index>(j)) * gaussian_mpt(j, x_j * inv_s, μ_j * inv_s, σ_j * inv_s);
                }
                return invert_gaussian_fourier_return(hat_y, curr_μ * inv_s, curr_σ * inv_s, scale);
            }
        );
    }

    vector<events::Signal> HyperbolicMatrixProductPacket::process_signals(const vector<events::Signal> & signals) {
        optional<SlowWindowMoments> slow_cache;
        return run_process_signals(
            signals,
            [&slow_cache](const Signal & signal, const vector<double> & r, const vector<double> & μ, const vector<double> & σ) {
                return build_hyperbolic_matrix_product_args(signal, r, μ, σ, slow_cache);
            },
            [&slow_cache](const Signal & signal, const vector<double> &, const vector<double> & μ, const vector<double> & σ) -> optional<double> {
                if (!slow_cache.has_value()) {
                    return nullopt;
                }
                const auto shape = nig_shape_parameters(
                    σ.back(), slow_cache->skewness, slow_cache->excess_kurtosis, false
                );
                if (!shape.has_value()) {
                    return nullopt;
                }
                return nig_cdf_gh(signal.r(), μ.back(), σ.back(), shape->α, shape->β);
            },
            [&slow_cache](
                const Signal & signal,
                const vector<double> & r,
                const vector<double> & μ,
                const vector<double> & σ,
                double scale,
                const Eigen::Matrix<complex<double>, MATRIX_PRODUCT_SYS_COLUMNS, 1> & coeffs
            ) -> double {
                constexpr size_t n = static_cast<size_t>(MATRIX_PRODUCT_SYS_COLUMNS);
                if (!slow_cache.has_value() || r.size() < n - 1 || μ.size() < n - 1 || σ.size() < n - 1 || !isfinite(scale) || scale <= 0.0) {
                    return 0.0;
                }
                const double inv_s = 1.0 / scale;
                const double curr_r = signal.r();
                const double curr_μ = (isfinite(signal.μ()) && isfinite(signal.σ()) && signal.σ() > 0.0) ? signal.μ() : μ.back();
                const double curr_σ = (isfinite(signal.μ()) && isfinite(signal.σ()) && signal.σ() > 0.0) ? signal.σ() : σ.back();
                if (!isfinite(curr_r) || !isfinite(curr_μ) || !isfinite(curr_σ) || curr_σ <= 0.0) {
                    return 0.0;
                }

                complex<double> hat_y(0.0, 0.0);
                const size_t base = r.size() - (n - 1);
                for (size_t j = 0; j < n; ++j) {
                    const double x_j = (j + 1 < n) ? r[base + j] : curr_r;
                    const double μ_j = (j + 1 < n) ? μ[base + j] : curr_μ;
                    const double σ_j = (j + 1 < n) ? σ[base + j] : curr_σ;
                    const auto shape_j = nig_shape_parameters(σ_j * inv_s, slow_cache->skewness, slow_cache->excess_kurtosis, false);
                    if (!shape_j.has_value()) {
                        return 0.0;
                    }
                    hat_y += coeffs(static_cast<Eigen::Index>(j)) * hyperbolic_mpt(j, x_j * inv_s, μ_j * inv_s, σ_j * inv_s, shape_j->α, shape_j->β);
                }
                const auto shape_t = nig_shape_parameters(curr_σ * inv_s, slow_cache->skewness, slow_cache->excess_kurtosis, false);
                if (!shape_t.has_value()) {
                    return 0.0;
                }
                return invert_hyperbolic_fourier_return(hat_y, curr_μ * inv_s, curr_σ * inv_s, shape_t->α, shape_t->β, scale);
            }
        );
    }

    optional<MatrixProductPacketArgs> gaussian_matrix_product_args(
        const Signal & signal,
        const vector<double> & r_,
        const vector<double> & μ_,
        const vector<double> & σ_
    ) {
        const auto base = trailing_mean_and_scale(r_, static_cast<size_t>(MATRIX_PRODUCT_SCALE_WINDOW));
        if (!base.has_value()) {
            return nullopt;
        }
        return build_matrix_product_args(
            signal, r_, μ_, σ_, base->second,
            [](size_t col, double x_scaled, double μ_scaled, double σ_scaled) -> optional<complex<double>> {
                return gaussian_mpt(col, x_scaled, μ_scaled, σ_scaled);
            },
            [](double x_scaled, double μ_scaled, double σ_scaled) -> optional<complex<double>> {
                return gaussian_fourier(x_scaled, μ_scaled, σ_scaled);
            }
        );
    }

    optional<MatrixProductPacketArgs> hyperbolic_matrix_product_args(
        const Signal & signal,
        const vector<double> & r_,
        const vector<double> & μ_,
        const vector<double> & σ_
    ) {
        optional<SlowWindowMoments> slow_cache;
        return build_hyperbolic_matrix_product_args(signal, r_, μ_, σ_, slow_cache);
    }
}
