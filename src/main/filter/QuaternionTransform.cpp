#include "QuaternionTransform.h"
#include <Eigen/QR>
#include <algorithm>
#include <limits>
#include <utility>
#include "stats/distributions.h"

using namespace std;
using namespace stats;

namespace filter {
    namespace {
        struct QuatSlowMoments {
            double μ = 0.0;
            double σ = 0.0;
            double skewness = 0.0;
            double excess_kurtosis = 0.0;
            bool valid_nig = false;
        };

        struct QuatNigShape {
            double α = 0.0;
            double β = 0.0;
            double γ = 0.0;
        };

        optional<pair<double, double>> quat_trailing_mean_and_scale(const vector<double> & r, size_t window) {
            if (window < MIN_AVERAGE_BARS || r.size() < window) {
                return nullopt;
            }
            const span<const double> s_span(r.data() + (r.size() - window), window);
            if (!ranges::all_of(s_span, [](double v) { return isfinite(v); })) {
                return nullopt;
            }
            const auto [min_it, max_it] = ranges::minmax_element(s_span);
            if (*max_it <= *min_it) {
                return nullopt;
            }
            const auto moments = simple_moving_moments(s_span);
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

        optional<QuatSlowMoments> quat_trailing_slow_moments(const vector<double> & r, size_t window) {
            const auto base = quat_trailing_mean_and_scale(r, window);
            if (!base.has_value()) {
                return nullopt;
            }
            const double μ_s = base->first;
            const double σ_s = base->second;
            const double inv_s = 1.0 / σ_s;

            double m3 = 0.0;
            double m4 = 0.0;
            const size_t start = r.size() - window;
            for (size_t idx = start; idx < r.size(); ++idx) {
                const double z = (r[idx] - μ_s) * inv_s;
                const double z2 = z * z;
                m3 += z2 * z;
                m4 += z2 * z2;
            }

            const double n_inv = 1.0 / static_cast<double>(window);
            const double skew = m3 * n_inv;
            const double ex_kurt = m4 * n_inv - 3.0;
            const bool valid_nig = isfinite(skew) && isfinite(ex_kurt) && ex_kurt > 0.0;
            return QuatSlowMoments{μ_s, σ_s, valid_nig ? skew : 0.0, valid_nig ? ex_kurt : 0.0, valid_nig};
        }

        optional<QuatNigShape> quat_nig_shape_parameters(double σ, double skewness, double excess_kurtosis) {
            if (!isfinite(σ) || σ <= 0.0 || !isfinite(skewness) || !isfinite(excess_kurtosis) || excess_kurtosis <= 0.0) {
                return nullopt;
            }
            const double denom = σ * sqrt(excess_kurtosis);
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
            return QuatNigShape{α, β, γ};
        }

        inline Quaternion quat_nan() noexcept {
            constexpr double nan = numeric_limits<double>::quiet_NaN();
            return Quaternion(nan, nan, nan, nan);
        }

        /// Update per-symbol 4-channel decorrelated log-OHLC series:
        ///   ch 0: close log-return (synchronized with generator's signal.r / mu / sigma)
        ///   ch 1: overnight gap ln(O_k / C_{k-1})
        ///   ch 2: upper wick    ln(H_k / max(O_k, C_k))
        ///   ch 3: lower wick    ln(min(O_k, C_k) / L_k)
        void push_ohlc_observation(
            const Signal & signal,
            const unordered_map<string, vector<Bar>> & bars_map,
            QuaternionSymbolHistory & hist
        ) {
            double r0 = signal.r();
            double μ0 = signal.μ();
            double σ0 = signal.σ();
            if (!isfinite(r0) || !isfinite(μ0) || !isfinite(σ0) || σ0 <= 0.0) {
                if (!isfinite(r0) || hist.μ[0].empty() || hist.σ[0].empty()) {
                    return;
                }
                μ0 = hist.μ[0].back();
                σ0 = hist.σ[0].back();
            }
            hist.r[0].push_back(r0);
            hist.μ[0].push_back(μ0);
            hist.σ[0].push_back(σ0);

            double r1 = 0.0;
            double r2 = 0.0;
            double r3 = 0.0;
            auto bars_it = bars_map.find(signal.symbol());
            if (bars_it != bars_map.end() && !bars_it->second.empty()) {
                const auto & bvec = bars_it->second;
                const Bar & cur = bvec.back();
                const double o = cur.open_price();
                const double h = cur.high_price();
                const double l = cur.low_price();
                const double c = cur.close_price();
                if (isfinite(o) && isfinite(h) && isfinite(l) && isfinite(c) && o > 0.0 && h > 0.0 && l > 0.0 && c > 0.0) {
                    if (bvec.size() >= 2 && bvec[bvec.size() - 2].close_price() > 0.0) {
                        r1 = log(o / bvec[bvec.size() - 2].close_price());
                    } else if (hist.has_last_close && hist.last_close > 0.0) {
                        r1 = log(o / hist.last_close);
                    }
                    const double body_hi = max(o, c);
                    const double body_lo = min(o, c);
                    const double eff_h = max(h, body_hi);
                    const double eff_l = min(l, body_lo);
                    r2 = (eff_h > body_hi && body_hi > 0.0) ? log(eff_h / body_hi) : 0.0;
                    r3 = (eff_l > 0.0 && body_lo > eff_l) ? log(body_lo / eff_l) : 0.0;
                    hist.last_close = c;
                    hist.has_last_close = true;
                }
            }

            const array<double, 3> aux_r = {r1, r2, r3};
            for (size_t d = 1; d < QUAT_CHANNELS; ++d) {
                const double rv = isfinite(aux_r[d - 1]) ? aux_r[d - 1] : 0.0;
                hist.r[d].push_back(rv);
                const size_t avail = hist.r[d].size();
                const size_t win = min(avail, static_cast<size_t>(MIN_FILTER_BARS));
                if (win >= MIN_AVERAGE_BARS) {
                    const span<const double> wspan(hist.r[d].data() + (avail - win), win);
                    const auto mom = simple_moving_moments(wspan);
                    if (mom.has_value() && isfinite(mom->μ) && isfinite(mom->σ) && mom->σ > 1e-12) {
                        hist.μ[d].push_back(mom->μ);
                        hist.σ[d].push_back(mom->σ);
                        continue;
                    }
                }
                hist.μ[d].push_back(0.0);
                hist.σ[d].push_back(0.0);
            }
        }

        /// Build standardized 4-channel density parameters at historical index `bar_idx` (or `signal` if bar_idx == hist_len).
        optional<QuaternionChannelParams> build_channel_params(
            const QuaternionSymbolHistory & hist,
            const array<optional<QuatSlowMoments>, QUAT_CHANNELS> & slow_ch,
            bool is_hyperbolic,
            size_t bar_idx,
            const Signal * current_signal = nullptr
        ) {
            QuaternionChannelParams out;
            if (!slow_ch[0].has_value() || slow_ch[0]->σ <= 0.0) {
                return nullopt;
            }
            if (is_hyperbolic && !slow_ch[0]->valid_nig) {
                return nullopt;
            }

            // Channel 0 (close return) must always be valid
            {
                const double inv_s0 = 1.0 / slow_ch[0]->σ;
                const double raw_μ = current_signal ? current_signal->μ() : hist.μ[0][bar_idx];
                const double raw_σ = current_signal ? current_signal->σ() : hist.σ[0][bar_idx];
                if (!isfinite(raw_μ) || !isfinite(raw_σ) || raw_σ <= 0.0) {
                    return nullopt;
                }
                out.active[0] = true;
                out.μ[0] = raw_μ * inv_s0;
                out.σ[0] = raw_σ * inv_s0;
                if (is_hyperbolic) {
                    const auto shape = quat_nig_shape_parameters(out.σ[0], slow_ch[0]->skewness, slow_ch[0]->excess_kurtosis);
                    if (!shape.has_value()) {
                        return nullopt;
                    }
                    out.α[0] = shape->α;
                    out.β[0] = shape->β;
                    out.is_nig[0] = true;
                }
            }

            // Auxiliary OHLC channels (1: gap, 2: upper_wick, 3: lower_wick)
            // Gracefully deactivate if flat/constant (e.g., O = H = L = C synthetic bars -> exact reduction to 1D complex).
            for (size_t d = 1; d < QUAT_CHANNELS; ++d) {
                if (!slow_ch[d].has_value() || slow_ch[d]->σ <= 0.0) {
                    continue;
                }
                const size_t idx_use = current_signal ? (hist.μ[d].empty() ? 0 : hist.μ[d].size() - 1) : bar_idx;
                if (idx_use >= hist.μ[d].size() || idx_use >= hist.σ[d].size()) {
                    continue;
                }
                const double raw_μ = hist.μ[d][idx_use];
                const double raw_σ = hist.σ[d][idx_use];
                if (!isfinite(raw_μ) || !isfinite(raw_σ) || raw_σ <= 1e-12) {
                    continue;
                }
                const double inv_sd = 1.0 / slow_ch[d]->σ;
                out.active[d] = true;
                out.μ[d] = raw_μ * inv_sd;
                out.σ[d] = raw_σ * inv_sd;
                if (is_hyperbolic && slow_ch[d]->valid_nig) {
                    const auto shape = quat_nig_shape_parameters(out.σ[d], slow_ch[d]->skewness, slow_ch[d]->excess_kurtosis);
                    if (shape.has_value()) {
                        out.α[d] = shape->α;
                        out.β[d] = shape->β;
                        out.is_nig[d] = true;
                    }
                }
            }
            return out;
        }

        /// Fidelity-weighted 1D scalar inversion of a quaternion target back to raw close log-return \hat{r}_{t+1}.
        template <typename EvalTargetFn>
        double invert_quaternion_target_generic(
            const Quaternion & target_b,
            double x_focus,
            EvalTargetFn && eval_target_at_x,
            double scale_close
        ) {
            if (!target_b.is_finite() || !isfinite(scale_close) || scale_close <= 0.0) {
                return 0.0;
            }
            const double b_norm2 = target_b.norm_sq();
            if (!isfinite(b_norm2) || b_norm2 <= 1e-16) {
                return 0.0;
            }

            constexpr double X_MAX = 4.0;
            constexpr int GRID_STEPS = 32;
            constexpr double GRID_DX = (2.0 * X_MAX) / static_cast<double>(GRID_STEPS);

            auto objective = [&](double x) -> double {
                const Quaternion val = eval_target_at_x(x);
                if (!val.is_finite()) {
                    return numeric_limits<double>::infinity();
                }
                return (val - target_b).norm_sq();
            };

            double best_x = 0.0;
            double best_err = numeric_limits<double>::infinity();
            for (int step = 0; step <= GRID_STEPS; ++step) {
                const double x = -X_MAX + static_cast<double>(step) * GRID_DX;
                const double err = objective(x);
                if (err < best_err) {
                    best_err = err;
                    best_x = x;
                }
            }
            if (!isfinite(best_err)) {
                return 0.0;
            }

            constexpr double INV_PHI = 0.6180339887498948482;
            double lo = max(-X_MAX, best_x - GRID_DX);
            double hi = min(X_MAX, best_x + GRID_DX);
            double x1 = hi - INV_PHI * (hi - lo);
            double x2 = lo + INV_PHI * (hi - lo);
            double f1 = objective(x1);
            double f2 = objective(x2);

            for (int iter = 0; iter < 12; ++iter) {
                if (f1 < f2) {
                    hi = x2; x2 = x1; f2 = f1;
                    x1 = hi - INV_PHI * (hi - lo);
                    f1 = objective(x1);
                } else {
                    lo = x1; x1 = x2; f1 = f2;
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

            const double x_mirror = 2.0 * x_focus - x_hat;
            if (abs(x_hat - x_focus) > 1e-6 && abs(x_mirror) <= X_MAX) {
                const double sym_err = objective(x_mirror);
                if (abs(sym_err - min_err) <= 1e-14 * max(1.0, min_err)) {
                    x_hat = x_focus;
                }
            }

            const double fidelity = clamp(1.0 - min_err / b_norm2, 0.0, 1.0);
            const double pred = scale_close * fidelity * x_hat;
            return isfinite(pred) ? pred : 0.0;
        }

        vector<Quaternion> slice_axes(size_t count) {
            vector<Quaternion> axes;
            axes.reserve(count);
            for (size_t idx = 0; idx < count; ++idx) {
                axes.push_back(QUATERNION_DICTIONARY_AXES[idx % QUATERNION_DICTIONARY_AXES.size()]);
            }
            return axes;
        }

        vector<double> make_lct_omegas() {
            return vector<double>(GENERAL_LST_OMEGAS.begin(), GENERAL_LST_OMEGAS.end());
        }

        vector<double> make_zero_weyl(size_t count) {
            return vector<double>(count, 0.0);
        }

        vector<double> make_quat_mpt_omegas() {
            return vector<double>(MATRIX_PRODUCT_OMEGAS.begin(), MATRIX_PRODUCT_OMEGAS.end());
        }

        vector<double> make_quat_mpt_weyl() {
            return vector<double>(MATRIX_PRODUCT_WEYL_SHIFTS.begin(), MATRIX_PRODUCT_WEYL_SHIFTS.end());
        }

        vector<double> make_quat_prt_omegas(size_t count) {
            const size_t n = min(count, static_cast<size_t>(PRIME_RATIO_MATRICES_COUNT));
            return vector<double>(PRIME_RATIO_OMEGAS.begin(), PRIME_RATIO_OMEGAS.begin() + static_cast<ptrdiff_t>(n));
        }

        vector<double> make_quat_prt_weyl(size_t count) {
            const size_t n = min(count, static_cast<size_t>(PRIME_RATIO_MATRICES_COUNT));
            return vector<double>(PRIME_RATIO_WEYL_SHIFTS.begin(), PRIME_RATIO_WEYL_SHIFTS.begin() + static_cast<ptrdiff_t>(n));
        }

        size_t default_quat_pde_rows(size_t atoms, QuaternionPDESolveMode mode) noexcept {
            return (mode == QuaternionPDESolveMode::MIXED_REAL_PDE_QUATERNION_PACKET)
                ? (atoms + 2)
                : (atoms + 5);
        }

        double eval_close_channel_cdf(
            const Signal & signal,
            const QuaternionSymbolHistory & hist,
            const QuatSlowMoments & slow0,
            bool is_hyperbolic
        ) {
            if (hist.μ[0].empty() || hist.σ[0].empty()) {
                return numeric_limits<double>::quiet_NaN();
            }
            const double raw_μ = hist.μ[0].back();
            const double raw_σ = hist.σ[0].back();
            const double raw_x = signal.r();
            if (!isfinite(raw_μ) || !isfinite(raw_σ) || raw_σ <= 0.0 || !isfinite(raw_x)) {
                return numeric_limits<double>::quiet_NaN();
            }
            if (!is_hyperbolic) {
                return 0.5 * erfc(-(raw_x - raw_μ) / (raw_σ * numbers::sqrt2));
            }
            const double inv_s = 1.0 / slow0.σ;
            const double x_s = raw_x * inv_s;
            const double μ_s = raw_μ * inv_s;
            const double σ_s = raw_σ * inv_s;
            const auto shape = quat_nig_shape_parameters(σ_s, slow0.skewness, slow0.excess_kurtosis);
            if (!shape.has_value()) {
                return numeric_limits<double>::quiet_NaN();
            }
            return nig_cdf_gh(x_s, μ_s, σ_s, shape->α, shape->β);
        }
    } // namespace

    // =========================================================================
    // Isometric Complex Adjoint Map chi: H^{m x n} -> C^{2m x 2n}
    // =========================================================================

    Eigen::MatrixXcd quaternion_complex_adjoint(
        const vector<Quaternion> & mat_row_major,
        size_t rows,
        size_t cols
    ) {
        const Eigen::Index m = static_cast<Eigen::Index>(rows);
        const Eigen::Index n = static_cast<Eigen::Index>(cols);
        Eigen::MatrixXcd chi(2 * m, 2 * n);
        for (size_t r = 0; r < rows; ++r) {
            for (size_t c = 0; c < cols; ++c) {
                const Quaternion & q = mat_row_major[r * cols + c];
                const complex<double> A(q.a, q.b);
                const complex<double> B(q.c, q.d);
                const Eigen::Index rr = static_cast<Eigen::Index>(r);
                const Eigen::Index cc = static_cast<Eigen::Index>(c);
                chi(rr, cc)         =  A;
                chi(rr, cc + n)     =  B;
                chi(rr + m, cc)     = -conj(B);
                chi(rr + m, cc + n) =  conj(A);
            }
        }
        return chi;
    }

    Eigen::VectorXcd quaternion_vector_adjoint(const vector<Quaternion> & vec) {
        const Eigen::Index m = static_cast<Eigen::Index>(vec.size());
        Eigen::VectorXcd chi(2 * m);
        for (size_t r = 0; r < vec.size(); ++r) {
            const Quaternion & q = vec[r];
            const Eigen::Index rr = static_cast<Eigen::Index>(r);
            chi(rr)     = complex<double>(q.a, q.b);
            chi(rr + m) = complex<double>(-q.c, q.d); // -conj(c + d*i) = -c + d*i
        }
        return chi;
    }

    vector<Quaternion> quaternion_vector_from_adjoint(const Eigen::VectorXcd & chi_vec) {
        const size_t n = static_cast<size_t>(chi_vec.size() / 2);
        vector<Quaternion> out(n);
        for (size_t idx = 0; idx < n; ++idx) {
            const complex<double> top = chi_vec(static_cast<Eigen::Index>(idx));
            const complex<double> bot = chi_vec(static_cast<Eigen::Index>(idx + n));
            // top = a + b*i, bot = -conj(c + d*i) = -c + d*i => c = -Re(bot), d = Im(bot)
            out[idx] = Quaternion(top.real(), top.imag(), -bot.real(), bot.imag());
        }
        return out;
    }

    // =========================================================================
    // Direct Quaternion Transform Primitives (QFT, QLCT, QMPT, QPRT)
    // =========================================================================

    Quaternion eval_quaternion_qft(
        const QuaternionChannelParams & ch,
        const Quaternion & axis_u,
        double x
    ) {
        Quaternion acc(0.0, 0.0, 0.0, 0.0);
        for (size_t d = 0; d < QUAT_CHANNELS; ++d) {
            if (!ch.active[d]) {
                continue;
            }
            const complex<double> z = ch.is_nig[d]
                ? hyperbolic_fourier(x, ch.μ[d], ch.σ[d], ch.α[d], ch.β[d])
                : gaussian_fourier(x, ch.μ[d], ch.σ[d]);
            if (!isfinite(z.real()) || !isfinite(z.imag())) {
                return quat_nan();
            }
            acc += embed_complex_on_axis(z, axis_u) * QUATERNION_BASIS[d];
        }
        return acc;
    }

    Quaternion eval_quaternion_lct(
        size_t lct_index,
        const QuaternionChannelParams & ch,
        const Quaternion & axis_u,
        double x
    ) {
        Quaternion acc(0.0, 0.0, 0.0, 0.0);
        for (size_t d = 0; d < QUAT_CHANNELS; ++d) {
            if (!ch.active[d]) {
                continue;
            }
            const complex<double> z = ch.is_nig[d]
                ? hyperbolic_lct(lct_index, x, ch.μ[d], ch.σ[d], ch.α[d], ch.β[d])
                : gaussian_lct(lct_index, x, ch.μ[d], ch.σ[d]);
            if (!isfinite(z.real()) || !isfinite(z.imag())) {
                return quat_nan();
            }
            acc += embed_complex_on_axis(z, axis_u) * QUATERNION_BASIS[d];
        }
        return acc;
    }

    Quaternion eval_quaternion_mpt(
        size_t mpt_index,
        const QuaternionChannelParams & ch,
        const Quaternion & axis_u,
        double x
    ) {
        Quaternion acc(0.0, 0.0, 0.0, 0.0);
        for (size_t d = 0; d < QUAT_CHANNELS; ++d) {
            if (!ch.active[d]) {
                continue;
            }
            const complex<double> z = ch.is_nig[d]
                ? hyperbolic_mpt(mpt_index, x, ch.μ[d], ch.σ[d], ch.α[d], ch.β[d])
                : gaussian_mpt(mpt_index, x, ch.μ[d], ch.σ[d]);
            if (!isfinite(z.real()) || !isfinite(z.imag())) {
                return quat_nan();
            }
            acc += embed_complex_on_axis(z, axis_u) * QUATERNION_BASIS[d];
        }
        return acc;
    }

    Quaternion eval_quaternion_prt(
        size_t prt_index,
        const QuaternionChannelParams & ch,
        const Quaternion & axis_u,
        double x
    ) {
        Quaternion acc(0.0, 0.0, 0.0, 0.0);
        for (size_t d = 0; d < QUAT_CHANNELS; ++d) {
            if (!ch.active[d]) {
                continue;
            }
            const complex<double> z = ch.is_nig[d]
                ? hyperbolic_prt(prt_index, x, ch.μ[d], ch.σ[d], ch.α[d], ch.β[d])
                : gaussian_prt(prt_index, x, ch.μ[d], ch.σ[d]);
            if (!isfinite(z.real()) || !isfinite(z.imag())) {
                return quat_nan();
            }
            acc += embed_complex_on_axis(z, axis_u) * QUATERNION_BASIS[d];
        }
        return acc;
    }

    Quaternion eval_quaternion_chirp_free_target(
        double beta_rhs,
        double xi_rhs,
        const complex<double> & c_b,
        const QuaternionChannelParams & ch,
        const Quaternion & axis_u,
        double x
    ) {
        Quaternion acc(0.0, 0.0, 0.0, 0.0);
        for (size_t d = 0; d < QUAT_CHANNELS; ++d) {
            if (!ch.active[d]) {
                continue;
            }
            const complex<double> z = ch.is_nig[d]
                ? hyperbolic_chirp_free_target(beta_rhs, xi_rhs, c_b, x, ch.μ[d], ch.σ[d], ch.α[d], ch.β[d])
                : gaussian_chirp_free_target(beta_rhs, xi_rhs, c_b, x, ch.μ[d], ch.σ[d]);
            if (!isfinite(z.real()) || !isfinite(z.imag())) {
                return quat_nan();
            }
            acc += embed_complex_on_axis(z, axis_u) * QUATERNION_BASIS[d];
        }
        return acc;
    }

    QuaternionMTransformDerivatives eval_quaternion_m_derivs(
        const CanonicalSL2Block & L,
        double xi,
        const complex<double> & c_b,
        const QuaternionChannelParams & ch,
        const Quaternion & axis_u,
        double x
    ) {
        QuaternionMTransformDerivatives out;
        for (size_t d = 0; d < QUAT_CHANNELS; ++d) {
            if (!ch.active[d]) {
                continue;
            }
            const MTransformDerivatives md = ch.is_nig[d]
                ? hyperbolic_m_transform_and_derivs(L, xi, c_b, x, ch.μ[d], ch.σ[d], ch.α[d], ch.β[d])
                : gaussian_m_transform_and_derivs(L, xi, c_b, x, ch.μ[d], ch.σ[d]);
            if (!isfinite(md.val.real()) || !isfinite(md.val.imag()) ||
                !isfinite(md.dx.real())  || !isfinite(md.dx.imag())  ||
                !isfinite(md.dxx.real()) || !isfinite(md.dxx.imag())) {
                return {quat_nan(), quat_nan(), quat_nan()};
            }
            out.val += embed_complex_on_axis(md.val, axis_u) * QUATERNION_BASIS[d];
            out.dx  += embed_complex_on_axis(md.dx,  axis_u) * QUATERNION_BASIS[d];
            out.dxx += embed_complex_on_axis(md.dxx, axis_u) * QUATERNION_BASIS[d];
        }
        return out;
    }

    double invert_quaternion_chirp_free_return(
        const Quaternion & target_b,
        double beta_rhs,
        double xi_rhs,
        const complex<double> & c_b,
        const QuaternionChannelParams & ch_scaled,
        const Quaternion & axis_u,
        double scale_close
    ) {
        if (!isfinite(beta_rhs) || abs(beta_rhs) <= 1e-15 || !isfinite(xi_rhs)) {
            return 0.0;
        }
        return invert_quaternion_target_generic(
            target_b,
            beta_rhs * xi_rhs,
            [&](double x) {
                return eval_quaternion_chirp_free_target(beta_rhs, xi_rhs, c_b, ch_scaled, axis_u, x);
            },
            scale_close
        );
    }

    // =========================================================================
    // Pure Quaternion Packet Base & Derived Filters (QLCT, QMPT, QPRT)
    // =========================================================================

    bool QuaternionPacketCoeff::valid(size_t expected_atoms) const noexcept {
        if (values_.size() != expected_atoms || !isfinite(r_squared_)) {
            return false;
        }
        for (const Quaternion & q : values_) {
            if (!q.is_finite()) {
                return false;
            }
        }
        return true;
    }

    QuaternionPacketBase::QuaternionPacketBase(
        size_t atoms_count,
        size_t sys_rows,
        bool is_hyperbolic,
        double ridge_lambda,
        const Quaternion & rhs_axis,
        const vector<Quaternion> & atom_axes,
        const vector<double> & atom_omegas,
        const vector<double> & atom_weyl_shifts
    ) : Filter(),
        atoms_count_(atoms_count),
        sys_rows_(sys_rows),
        is_hyperbolic_(is_hyperbolic),
        ridge_lambda_(ridge_lambda),
        rhs_axis_(rhs_axis),
        atom_axes_(atom_axes),
        atom_omegas_(atom_omegas),
        atom_weyl_shifts_(atom_weyl_shifts),
        history_(),
        prev_alpha_(),
        coeff_() {}

    void QuaternionPacketBase::append_symbol_observation(const Signal & signal, QuaternionSymbolHistory & hist) {
        push_ohlc_observation(signal, bars_, hist);
    }

    int QuaternionPacketBase::solve_packet_system(
        const vector<Quaternion> & X_row_major,
        const vector<Quaternion> & y_rhs,
        vector<Quaternion> & alpha_out,
        double & r_squared_out
    ) const {
        if (X_row_major.size() != sys_rows_ * atoms_count_ || y_rhs.size() != sys_rows_) {
            return QUAT_UNSOLVABLE;
        }
        for (const Quaternion & q : X_row_major) {
            if (!q.is_finite()) {
                return QUAT_UNSOLVABLE;
            }
        }
        for (const Quaternion & q : y_rhs) {
            if (!q.is_finite()) {
                return QUAT_UNSOLVABLE;
            }
        }

        const Eigen::MatrixXcd chi_X = quaternion_complex_adjoint(X_row_major, sys_rows_, atoms_count_);
        const Eigen::VectorXcd chi_y = quaternion_vector_adjoint(y_rhs);
        const Eigen::Index m2 = chi_X.rows();
        const Eigen::Index n2 = chi_X.cols();
        const double sqrt_lam = (ridge_lambda_ > 0.0) ? sqrt(ridge_lambda_) : 0.0;

        Eigen::VectorXcd chi_alpha;
        if (sqrt_lam > 0.0) {
            Eigen::MatrixXcd A = Eigen::MatrixXcd::Zero(m2 + n2, n2);
            Eigen::VectorXcd rhs = Eigen::VectorXcd::Zero(m2 + n2);
            A.topRows(m2) = chi_X;
            A.bottomRows(n2).diagonal().setConstant(complex<double>(sqrt_lam, 0.0));
            rhs.head(m2) = chi_y;
            chi_alpha = A.colPivHouseholderQr().solve(rhs);
        } else {
            chi_alpha = chi_X.colPivHouseholderQr().solve(chi_y);
        }

        if (!chi_alpha.allFinite()) {
            return QUAT_UNSOLVABLE;
        }
        alpha_out = quaternion_vector_from_adjoint(chi_alpha);

        // Compute quaternion residual norm & total variance in H
        Quaternion y_mean(0.0, 0.0, 0.0, 0.0);
        for (const Quaternion & q : y_rhs) {
            y_mean += q;
        }
        y_mean = y_mean * (1.0 / static_cast<double>(sys_rows_));

        double res_sq = 0.0;
        double tot_sq = 0.0;
        for (size_t r = 0; r < sys_rows_; ++r) {
            Quaternion pred(0.0, 0.0, 0.0, 0.0);
            for (size_t c = 0; c < atoms_count_; ++c) {
                pred += X_row_major[r * atoms_count_ + c] * alpha_out[c];
            }
            res_sq += (y_rhs[r] - pred).norm_sq();
            tot_sq += (y_rhs[r] - y_mean).norm_sq();
        }
        if (tot_sq <= 0.0 || !isfinite(res_sq) || !isfinite(tot_sq)) {
            return QUAT_UNSOLVABLE;
        }
        r_squared_out = 1.0 - res_sq / tot_sq;
        return isfinite(r_squared_out) ? QUAT_SOLVED : QUAT_UNSOLVABLE;
    }

    vector<events::Signal> QuaternionPacketBase::process_signals(const vector<events::Signal> & signals) {
        vector<Signal> processed;
        processed.reserve(signals.size());

        const size_t block_bars = sys_rows_ * atoms_count_;
        const size_t min_hist = max(block_bars, static_cast<size_t>(QUAT_SCALE_WINDOW));

        for (const Signal & signal : signals) {
            const string & symbol = signal.symbol();
            QuaternionSymbolHistory & hist = history_[symbol];

            bool solved = false;
            TransformDiagnostics diag;

            if (hist.r[0].size() >= min_hist && isfinite(signal.r()) && isfinite(signal.μ()) && isfinite(signal.σ()) && signal.σ() > 0.0) {
                array<optional<QuatSlowMoments>, QUAT_CHANNELS> slow_ch;
                for (size_t d = 0; d < QUAT_CHANNELS; ++d) {
                    slow_ch[d] = quat_trailing_slow_moments(hist.r[d], static_cast<size_t>(QUAT_SCALE_WINDOW));
                }

                if (slow_ch[0].has_value() && (!is_hyperbolic_ || slow_ch[0]->valid_nig)) {
                    const double inv_s0 = 1.0 / slow_ch[0]->σ;
                    const size_t base_offset = hist.r[0].size() - block_bars;

                    vector<Quaternion> X_mat(sys_rows_ * atoms_count_);
                    vector<Quaternion> y_vec(sys_rows_);
                    bool build_ok = true;

                    for (size_t r = 0; r < sys_rows_ && build_ok; ++r) {
                        for (size_t c = 0; c < atoms_count_; ++c) {
                            const size_t k = base_offset + r * atoms_count_ + c;
                            const auto ch = build_channel_params(hist, slow_ch, is_hyperbolic_, k);
                            if (!ch.has_value()) {
                                build_ok = false;
                                break;
                            }
                            const double x_s = hist.r[0][k] * inv_s0;
                            const Quaternion val = eval_atom(c, *ch, x_s);
                            if (!val.is_finite()) {
                                build_ok = false;
                                break;
                            }
                            X_mat[r * atoms_count_ + c] = val;
                        }
                        if (!build_ok) {
                            break;
                        }
                        const size_t k_last = base_offset + (r + 1) * atoms_count_ - 1;
                        const auto ch_last = build_channel_params(hist, slow_ch, is_hyperbolic_, k_last);
                        if (!ch_last.has_value()) {
                            build_ok = false;
                            break;
                        }
                        const double target_raw_r = (r + 1 < sys_rows_) ? hist.r[0][k_last + 1] : signal.r();
                        const double target_x_s = target_raw_r * inv_s0;
                        const Quaternion y_q = eval_quaternion_qft(*ch_last, rhs_axis_, target_x_s);
                        if (!y_q.is_finite()) {
                            build_ok = false;
                            break;
                        }
                        y_vec[r] = y_q;
                    }

                    vector<Quaternion> alpha;
                    double r_squared = 0.0;
                    if (build_ok && solve_packet_system(X_mat, y_vec, alpha, r_squared) == QUAT_SOLVED) {
                        coeff_ = QuaternionPacketCoeff(alpha, r_squared);
                        if (coeff_.valid(atoms_count_)) {
                            solved = true;
                            diag.r_squared = r_squared;

                            // Energy-weighted spectral centroid & Weyl bias
                            double energy_sum = 0.0;
                            double w_nu = 0.0;
                            double w_xi = 0.0;
                            for (size_t c = 0; c < atoms_count_; ++c) {
                                const double ec = alpha[c].norm_sq();
                                energy_sum += ec;
                                w_nu += ec * abs(atom_omegas_[c]);
                                w_xi += ec * atom_weyl_shifts_[c];
                            }
                            diag.spectral_centroid = (energy_sum > 1e-30 && isfinite(w_nu)) ? (w_nu / energy_sum) : 0.0;
                            diag.weyl_bias = (energy_sum > 1e-30 && isfinite(w_xi)) ? (w_xi / energy_sum) : 0.0;

                            // Coefficient drift across alpha_t in H^n
                            auto prev_it = prev_alpha_.find(symbol);
                            if (prev_it != prev_alpha_.end() && prev_it->second.size() == atoms_count_) {
                                double prev_n2 = 0.0;
                                double diff_n2 = 0.0;
                                for (size_t c = 0; c < atoms_count_; ++c) {
                                    prev_n2 += prev_it->second[c].norm_sq();
                                    diff_n2 += (alpha[c] - prev_it->second[c]).norm_sq();
                                }
                                diag.coeff_drift = (prev_n2 > 1e-24 && isfinite(diff_n2)) ? sqrt(diff_n2 / prev_n2) : 0.0;
                                prev_it->second = alpha;
                            } else {
                                diag.coeff_drift = 0.0;
                                prev_alpha_[symbol] = alpha;
                            }

                            // Forward one-step QFT synthesis & inversion -> predicted_return
                            Quaternion y_fwd(0.0, 0.0, 0.0, 0.0);
                            bool fwd_ok = true;
                            const size_t fwd_start = hist.r[0].size() - (atoms_count_ - 1);
                            for (size_t c = 0; c < atoms_count_; ++c) {
                                optional<QuaternionChannelParams> ch_fwd;
                                double x_s = 0.0;
                                if (c + 1 < atoms_count_) {
                                    const size_t k = fwd_start + c;
                                    ch_fwd = build_channel_params(hist, slow_ch, is_hyperbolic_, k);
                                    x_s = hist.r[0][k] * inv_s0;
                                } else {
                                    ch_fwd = build_channel_params(hist, slow_ch, is_hyperbolic_, hist.r[0].size(), &signal);
                                    x_s = signal.r() * inv_s0;
                                }
                                if (!ch_fwd.has_value()) {
                                    fwd_ok = false;
                                    break;
                                }
                                const Quaternion atom_val = eval_atom(c, *ch_fwd, x_s);
                                if (!atom_val.is_finite()) {
                                    fwd_ok = false;
                                    break;
                                }
                                y_fwd += atom_val * alpha[c];
                            }

                            if (fwd_ok) {
                                const auto ch_cur = build_channel_params(hist, slow_ch, is_hyperbolic_, hist.r[0].size(), &signal);
                                if (ch_cur.has_value()) {
                                    diag.predicted_return = invert_quaternion_target_generic(
                                        y_fwd,
                                        0.0,
                                        [&](double x) {
                                            return eval_quaternion_qft(*ch_cur, rhs_axis_, x);
                                        },
                                        slow_ch[0]->σ
                                    );
                                }
                            }

                            const double p_val = eval_close_channel_cdf(signal, hist, *slow_ch[0], is_hyperbolic_);
                            const bool has_valid_p = isfinite(p_val);
                            diag.p = has_valid_p ? p_val : 0.0;

                            const bool passes_gate =
                                (diag.r_squared > QUAT_R2_THRESHOLD)
                                && has_valid_p
                                && ((diag.p > MAX_P && signal.direction() == SignalDirection::LONG)
                                    || (diag.p < MIN_P && signal.direction() == SignalDirection::SHORT));

                            processed.emplace_back(emit_filtered_signal(signal, passes_gate, diag));
                        }
                    }
                }
            }

            if (!solved) {
                processed.emplace_back(emit_filtered_signal(signal, false, TransformDiagnostics{}));
            }
            append_symbol_observation(signal, hist);
        }

        return processed;
    }

    // --- 1. QLCT Packet ---
    GaussianQuaternionGeneralPacket::GaussianQuaternionGeneralPacket(double ridge_lambda)
        : QuaternionPacketBase(
            static_cast<size_t>(QUAT_LCT_ATOMS),
            static_cast<size_t>(QUAT_LCT_SYS_ROWS),
            false,
            ridge_lambda,
            QUAT_AXIS_ANCHOR,
            slice_axes(static_cast<size_t>(QUAT_LCT_ATOMS)),
            make_lct_omegas(),
            make_zero_weyl(static_cast<size_t>(QUAT_LCT_ATOMS))
        ) {}

    Quaternion GaussianQuaternionGeneralPacket::eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const {
        return eval_quaternion_lct(col, ch, atom_axes_[col], x);
    }

    HyperbolicQuaternionGeneralPacket::HyperbolicQuaternionGeneralPacket(double ridge_lambda)
        : QuaternionPacketBase(
            static_cast<size_t>(QUAT_LCT_ATOMS),
            static_cast<size_t>(QUAT_LCT_SYS_ROWS),
            true,
            ridge_lambda,
            QUAT_AXIS_ANCHOR,
            slice_axes(static_cast<size_t>(QUAT_LCT_ATOMS)),
            make_lct_omegas(),
            make_zero_weyl(static_cast<size_t>(QUAT_LCT_ATOMS))
        ) {}

    Quaternion HyperbolicQuaternionGeneralPacket::eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const {
        return eval_quaternion_lct(col, ch, atom_axes_[col], x);
    }

    // --- 2. QMPT Packet ---
    GaussianQuaternionMatrixProductPacket::GaussianQuaternionMatrixProductPacket(double ridge_lambda)
        : QuaternionPacketBase(
            static_cast<size_t>(QUAT_MPT_ATOMS),
            static_cast<size_t>(QUAT_MPT_SYS_ROWS),
            false,
            ridge_lambda,
            QUAT_AXIS_ANCHOR,
            slice_axes(static_cast<size_t>(QUAT_MPT_ATOMS)),
            make_quat_mpt_omegas(),
            make_quat_mpt_weyl()
        ) {}

    Quaternion GaussianQuaternionMatrixProductPacket::eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const {
        return eval_quaternion_mpt(col, ch, atom_axes_[col], x);
    }

    HyperbolicQuaternionMatrixProductPacket::HyperbolicQuaternionMatrixProductPacket(double ridge_lambda)
        : QuaternionPacketBase(
            static_cast<size_t>(QUAT_MPT_ATOMS),
            static_cast<size_t>(QUAT_MPT_SYS_ROWS),
            true,
            ridge_lambda,
            QUAT_AXIS_ANCHOR,
            slice_axes(static_cast<size_t>(QUAT_MPT_ATOMS)),
            make_quat_mpt_omegas(),
            make_quat_mpt_weyl()
        ) {}

    Quaternion HyperbolicQuaternionMatrixProductPacket::eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const {
        return eval_quaternion_mpt(col, ch, atom_axes_[col], x);
    }

    // --- 3. QPRT Packet ---
    GaussianQuaternionPrimeRatioPacket::GaussianQuaternionPrimeRatioPacket(double ridge_lambda)
        : QuaternionPacketBase(
            static_cast<size_t>(QUAT_PRT_ATOMS),
            static_cast<size_t>(QUAT_PRT_SYS_ROWS),
            false,
            ridge_lambda,
            QUAT_AXIS_ANCHOR,
            slice_axes(static_cast<size_t>(QUAT_PRT_ATOMS)),
            make_quat_prt_omegas(static_cast<size_t>(QUAT_PRT_ATOMS)),
            make_quat_prt_weyl(static_cast<size_t>(QUAT_PRT_ATOMS))
        ) {}

    Quaternion GaussianQuaternionPrimeRatioPacket::eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const {
        return eval_quaternion_prt(col, ch, atom_axes_[col], x);
    }

    HyperbolicQuaternionPrimeRatioPacket::HyperbolicQuaternionPrimeRatioPacket(double ridge_lambda)
        : QuaternionPacketBase(
            static_cast<size_t>(QUAT_PRT_ATOMS),
            static_cast<size_t>(QUAT_PRT_SYS_ROWS),
            true,
            ridge_lambda,
            QUAT_AXIS_ANCHOR,
            slice_axes(static_cast<size_t>(QUAT_PRT_ATOMS)),
            make_quat_prt_omegas(static_cast<size_t>(QUAT_PRT_ATOMS)),
            make_quat_prt_weyl(static_cast<size_t>(QUAT_PRT_ATOMS))
        ) {}

    Quaternion HyperbolicQuaternionPrimeRatioPacket::eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const {
        return eval_quaternion_prt(col, ch, atom_axes_[col], x);
    }

    // =========================================================================
    // Quaternion Matrix Product & Prime Ratio PDE Packets (QMPT-PDE, QPRT-PDE)
    // =========================================================================

    QuaternionPDEMatrixTransformCoeff::QuaternionPDEMatrixTransformCoeff(
        const array<Quaternion, QUAT_PDE_TERMS> & pde_theta,
        vector<Quaternion> packet_alpha,
        double r_squared,
        double pde_energy_share,
        QuaternionPDESolveMode solve_mode
    ) : pde_theta_(pde_theta),
        packet_alpha_(std::move(packet_alpha)),
        r_squared_(r_squared),
        pde_energy_share_(pde_energy_share),
        solve_mode_(solve_mode) {}

    bool QuaternionPDEMatrixTransformCoeff::valid(size_t expected_atoms) const noexcept {
        if (packet_alpha_.size() != expected_atoms || !isfinite(r_squared_) || !isfinite(pde_energy_share_)) {
            return false;
        }
        for (const Quaternion & q : pde_theta_) {
            if (!q.is_finite()) {
                return false;
            }
        }
        for (const Quaternion & q : packet_alpha_) {
            if (!q.is_finite()) {
                return false;
            }
        }
        return true;
    }

    QuaternionPDETransformBase::QuaternionPDETransformBase(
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
    ) : Filter(),
        atoms_count_(atoms_count),
        sys_rows_(sys_rows),
        is_hyperbolic_(is_hyperbolic),
        solve_mode_(solve_mode),
        ridge_lambda_(ridge_lambda),
        pde_block_(pde_block),
        pde_xi_(pde_xi),
        pde_c_(mpt_c_lct(pde_block.beta)),
        rhs_block_(rhs_block),
        rhs_xi_(rhs_xi),
        rhs_c_(mpt_c_lct(rhs_block.beta)),
        anchor_axis_(anchor_axis),
        atom_axes_(atom_axes),
        atom_omegas_(atom_omegas),
        atom_weyl_shifts_(atom_weyl_shifts),
        history_(),
        prev_state_(),
        coeff_() {}

    void QuaternionPDETransformBase::append_symbol_observation(const Signal & signal, QuaternionSymbolHistory & hist) {
        push_ohlc_observation(signal, bars_, hist);
    }

    int QuaternionPDETransformBase::solve_pde_system(
        const vector<Quaternion> & W_row_major,
        const vector<Quaternion> & P_row_major,
        const vector<Quaternion> & b_rhs,
        array<Quaternion, QUAT_PDE_TERMS> & theta_out,
        vector<Quaternion> & alpha_out,
        double & r_squared_out,
        double & pde_share_out
    ) const {
        if (W_row_major.size() != sys_rows_ * QUAT_PDE_TERMS ||
            P_row_major.size() != sys_rows_ * atoms_count_ ||
            b_rhs.size() != sys_rows_) {
            return QUAT_UNSOLVABLE;
        }
        for (const Quaternion & q : W_row_major) { if (!q.is_finite()) return QUAT_UNSOLVABLE; }
        for (const Quaternion & q : P_row_major) { if (!q.is_finite()) return QUAT_UNSOLVABLE; }
        for (const Quaternion & q : b_rhs)       { if (!q.is_finite()) return QUAT_UNSOLVABLE; }

        const double sqrt_lam = (ridge_lambda_ > 0.0) ? sqrt(ridge_lambda_) : 0.0;

        if (solve_mode_ == QuaternionPDESolveMode::MIXED_REAL_PDE_QUATERNION_PACKET) {
            // Mode 1: Real PDE theta in R^4 + Quaternion packet alpha in H^n
            // Strictly real (4*m_rows) x (4*n + 4) Ridge-QR system:
            //   [ W^(0)  P^(0) -P^(1) -P^(2) -P^(3) ] [ theta       ]   [ b^(0) ]
            //   [ W^(1)  P^(1)  P^(0) -P^(3)  P^(2) ] [ alpha^(0)   ]   [ b^(1) ]
            //   [ W^(2)  P^(2)  P^(3)  P^(0) -P^(1) ] [ alpha^(1)   ] ~ [ b^(2) ]
            //   [ W^(3)  P^(3) -P^(2)  P^(1)  P^(0) ] [ alpha^(2)   ]   [ b^(3) ]
            //                                         [ alpha^(3)   ]
            const Eigen::Index m = static_cast<Eigen::Index>(sys_rows_);
            const Eigen::Index n = static_cast<Eigen::Index>(atoms_count_);
            const Eigen::Index real_rows = 4 * m;
            const Eigen::Index real_cols = QUAT_PDE_TERMS + 4 * n;
            const Eigen::Index aug_rows = (sqrt_lam > 0.0) ? (real_rows + real_cols) : real_rows;

            Eigen::MatrixXd A = Eigen::MatrixXd::Zero(aug_rows, real_cols);
            Eigen::VectorXd rhs = Eigen::VectorXd::Zero(aug_rows);

            for (size_t r = 0; r < sys_rows_; ++r) {
                const Eigen::Index rr = static_cast<Eigen::Index>(r);
                for (size_t p = 0; p < static_cast<size_t>(QUAT_PDE_TERMS); ++p) {
                    const Quaternion & wq = W_row_major[r * QUAT_PDE_TERMS + p];
                    const Eigen::Index pp = static_cast<Eigen::Index>(p);
                    A(rr,         pp) = wq.a;
                    A(rr + m,     pp) = wq.b;
                    A(rr + 2 * m, pp) = wq.c;
                    A(rr + 3 * m, pp) = wq.d;
                }
                for (size_t s = 0; s < atoms_count_; ++s) {
                    const Quaternion & pq = P_row_major[r * atoms_count_ + s];
                    const Eigen::Index ss = static_cast<Eigen::Index>(s);
                    const Eigen::Index c0 = QUAT_PDE_TERMS + ss;
                    const Eigen::Index c1 = QUAT_PDE_TERMS + n + ss;
                    const Eigen::Index c2 = QUAT_PDE_TERMS + 2 * n + ss;
                    const Eigen::Index c3 = QUAT_PDE_TERMS + 3 * n + ss;

                    A(rr,         c0) =  pq.a; A(rr,         c1) = -pq.b; A(rr,         c2) = -pq.c; A(rr,         c3) = -pq.d;
                    A(rr + m,     c0) =  pq.b; A(rr + m,     c1) =  pq.a; A(rr + m,     c2) = -pq.d; A(rr + m,     c3) =  pq.c;
                    A(rr + 2 * m, c0) =  pq.c; A(rr + 2 * m, c1) =  pq.d; A(rr + 2 * m, c2) =  pq.a; A(rr + 2 * m, c3) = -pq.b;
                    A(rr + 3 * m, c0) =  pq.d; A(rr + 3 * m, c1) = -pq.c; A(rr + 3 * m, c2) =  pq.b; A(rr + 3 * m, c3) =  pq.a;
                }
                const Quaternion & bq = b_rhs[r];
                rhs(rr)         = bq.a;
                rhs(rr + m)     = bq.b;
                rhs(rr + 2 * m) = bq.c;
                rhs(rr + 3 * m) = bq.d;
            }

            if (sqrt_lam > 0.0) {
                A.block(real_rows, 0, real_cols, real_cols).diagonal().setConstant(sqrt_lam);
            }

            const Eigen::VectorXd sol = A.colPivHouseholderQr().solve(rhs);
            if (!sol.allFinite()) {
                return QUAT_UNSOLVABLE;
            }

            for (size_t p = 0; p < static_cast<size_t>(QUAT_PDE_TERMS); ++p) {
                theta_out[p] = Quaternion(sol(static_cast<Eigen::Index>(p)), 0.0, 0.0, 0.0);
            }
            alpha_out.resize(atoms_count_);
            for (size_t s = 0; s < atoms_count_; ++s) {
                const Eigen::Index ss = static_cast<Eigen::Index>(s);
                alpha_out[s] = Quaternion(
                    sol(QUAT_PDE_TERMS + ss),
                    sol(QUAT_PDE_TERMS + n + ss),
                    sol(QUAT_PDE_TERMS + 2 * n + ss),
                    sol(QUAT_PDE_TERMS + 3 * n + ss)
                );
            }
        } else {
            // Mode 2: Full-Quaternion Spin-Coupled Dispersive PDE via chi([W | P])
            const size_t total_cols = QUAT_PDE_TERMS + atoms_count_;
            vector<Quaternion> WP(sys_rows_ * total_cols);
            for (size_t r = 0; r < sys_rows_; ++r) {
                for (size_t p = 0; p < static_cast<size_t>(QUAT_PDE_TERMS); ++p) {
                    WP[r * total_cols + p] = W_row_major[r * QUAT_PDE_TERMS + p];
                }
                for (size_t s = 0; s < atoms_count_; ++s) {
                    WP[r * total_cols + QUAT_PDE_TERMS + s] = P_row_major[r * atoms_count_ + s];
                }
            }

            const Eigen::MatrixXcd chi_WP = quaternion_complex_adjoint(WP, sys_rows_, total_cols);
            const Eigen::VectorXcd chi_b = quaternion_vector_adjoint(b_rhs);
            const Eigen::Index m2 = chi_WP.rows();
            const Eigen::Index n2 = chi_WP.cols();

            Eigen::VectorXcd chi_sol;
            if (sqrt_lam > 0.0) {
                Eigen::MatrixXcd A = Eigen::MatrixXcd::Zero(m2 + n2, n2);
                Eigen::VectorXcd rhs = Eigen::VectorXcd::Zero(m2 + n2);
                A.topRows(m2) = chi_WP;
                A.bottomRows(n2).diagonal().setConstant(complex<double>(sqrt_lam, 0.0));
                rhs.head(m2) = chi_b;
                chi_sol = A.colPivHouseholderQr().solve(rhs);
            } else {
                chi_sol = chi_WP.colPivHouseholderQr().solve(chi_b);
            }

            if (!chi_sol.allFinite()) {
                return QUAT_UNSOLVABLE;
            }
            const vector<Quaternion> full_q = quaternion_vector_from_adjoint(chi_sol);
            for (size_t p = 0; p < static_cast<size_t>(QUAT_PDE_TERMS); ++p) {
                theta_out[p] = full_q[p];
            }
            alpha_out.assign(full_q.begin() + QUAT_PDE_TERMS, full_q.end());
        }

        // Exact H residual norm, R^2, and PDE-to-packet energy share
        Quaternion b_mean(0.0, 0.0, 0.0, 0.0);
        for (const Quaternion & q : b_rhs) {
            b_mean += q;
        }
        b_mean = b_mean * (1.0 / static_cast<double>(sys_rows_));

        double res_sq = 0.0;
        double tot_sq = 0.0;
        double pde_e = 0.0;
        double pkt_e = 0.0;
        for (size_t r = 0; r < sys_rows_; ++r) {
            Quaternion pde_c(0.0, 0.0, 0.0, 0.0);
            for (size_t p = 0; p < static_cast<size_t>(QUAT_PDE_TERMS); ++p) {
                pde_c += W_row_major[r * QUAT_PDE_TERMS + p] * theta_out[p];
            }
            Quaternion pkt_c(0.0, 0.0, 0.0, 0.0);
            for (size_t s = 0; s < atoms_count_; ++s) {
                pkt_c += P_row_major[r * atoms_count_ + s] * alpha_out[s];
            }
            pde_e += pde_c.norm_sq();
            pkt_e += pkt_c.norm_sq();
            res_sq += (b_rhs[r] - (pde_c + pkt_c)).norm_sq();
            tot_sq += (b_rhs[r] - b_mean).norm_sq();
        }
        if (tot_sq <= 0.0 || !isfinite(res_sq) || !isfinite(tot_sq)) {
            return QUAT_UNSOLVABLE;
        }
        r_squared_out = 1.0 - res_sq / tot_sq;
        pde_share_out = (pde_e + pkt_e > 1e-30 && isfinite(pde_e) && isfinite(pkt_e))
            ? (pde_e / (pde_e + pkt_e))
            : 0.0;
        return isfinite(r_squared_out) ? QUAT_SOLVED : QUAT_UNSOLVABLE;
    }

    vector<events::Signal> QuaternionPDETransformBase::process_signals(const vector<events::Signal> & signals) {
        vector<Signal> processed;
        processed.reserve(signals.size());

        const size_t block_bars = sys_rows_ * atoms_count_;
        const size_t min_hist = max(block_bars + 2, static_cast<size_t>(QUAT_SCALE_WINDOW));

        for (const Signal & signal : signals) {
            const string & symbol = signal.symbol();
            QuaternionSymbolHistory & hist = history_[symbol];

            bool solved = false;
            TransformDiagnostics diag;

            if (hist.r[0].size() >= min_hist && isfinite(signal.r()) && isfinite(signal.μ()) && isfinite(signal.σ()) && signal.σ() > 0.0) {
                array<optional<QuatSlowMoments>, QUAT_CHANNELS> slow_ch;
                for (size_t d = 0; d < QUAT_CHANNELS; ++d) {
                    slow_ch[d] = quat_trailing_slow_moments(hist.r[d], static_cast<size_t>(QUAT_SCALE_WINDOW));
                }

                if (slow_ch[0].has_value() && (!is_hyperbolic_ || slow_ch[0]->valid_nig)) {
                    const double inv_s0 = 1.0 / slow_ch[0]->σ;
                    const size_t base_offset = hist.r[0].size() - block_bars;

                    vector<Quaternion> W_mat(sys_rows_ * QUAT_PDE_TERMS);
                    vector<Quaternion> P_mat(sys_rows_ * atoms_count_);
                    vector<Quaternion> b_vec(sys_rows_);
                    bool build_ok = true;

                    for (size_t r = 0; r < sys_rows_ && build_ok; ++r) {
                        const size_t k_r = base_offset + (r + 1) * atoms_count_ - 1;
                        if (k_r < 2) {
                            build_ok = false;
                            break;
                        }
                        const double x_kr = hist.r[0][k_r] * inv_s0;

                        const auto ch_0 = build_channel_params(hist, slow_ch, is_hyperbolic_, k_r);
                        const auto ch_1 = build_channel_params(hist, slow_ch, is_hyperbolic_, k_r - 1);
                        const auto ch_2 = build_channel_params(hist, slow_ch, is_hyperbolic_, k_r - 2);
                        if (!ch_0.has_value() || !ch_1.has_value() || !ch_2.has_value()) {
                            build_ok = false;
                            break;
                        }

                        // Eulerian time differences hold x_kr fixed across u_{k_r}, u_{k_r - 1}, u_{k_r - 2}
                        const QuaternionMTransformDerivatives d0 = eval_quaternion_m_derivs(pde_block_, pde_xi_, pde_c_, *ch_0, anchor_axis_, x_kr);
                        const QuaternionMTransformDerivatives d1 = eval_quaternion_m_derivs(pde_block_, pde_xi_, pde_c_, *ch_1, anchor_axis_, x_kr);
                        const QuaternionMTransformDerivatives d2 = eval_quaternion_m_derivs(pde_block_, pde_xi_, pde_c_, *ch_2, anchor_axis_, x_kr);
                        if (!d0.val.is_finite() || !d0.dx.is_finite() || !d0.dxx.is_finite() ||
                            !d1.val.is_finite() || !d2.val.is_finite()) {
                            build_ok = false;
                            break;
                        }

                        W_mat[r * QUAT_PDE_TERMS + 0] = d0.val - 2.0 * d1.val + d2.val; // Delta_t^2 u
                        W_mat[r * QUAT_PDE_TERMS + 1] = d0.val - d1.val;                // Delta_t u
                        W_mat[r * QUAT_PDE_TERMS + 2] = d0.dxx;                         // partial_xx u
                        W_mat[r * QUAT_PDE_TERMS + 3] = d0.dx;                          // partial_x u

                        // Multi-scale quaternion packet block P_{r, s}
                        for (size_t s = 0; s < atoms_count_; ++s) {
                            const size_t k = base_offset + r * atoms_count_ + s;
                            const auto ch_s = build_channel_params(hist, slow_ch, is_hyperbolic_, k);
                            if (!ch_s.has_value()) {
                                build_ok = false;
                                break;
                            }
                            const double x_s = hist.r[0][k] * inv_s0;
                            const Quaternion val = eval_atom(s, *ch_s, x_s);
                            if (!val.is_finite()) {
                                build_ok = false;
                                break;
                            }
                            P_mat[r * atoms_count_ + s] = val;
                        }
                        if (!build_ok) {
                            break;
                        }

                        // Chirp-free forward target b_r = M_rhs^u[u_{k_r}](x_{k_r + 1})
                        const double next_raw_r = (r + 1 < sys_rows_) ? hist.r[0][k_r + 1] : signal.r();
                        const double next_x_s = next_raw_r * inv_s0;
                        const Quaternion bq = eval_quaternion_chirp_free_target(rhs_block_.beta, rhs_xi_, rhs_c_, *ch_0, anchor_axis_, next_x_s);
                        if (!bq.is_finite()) {
                            build_ok = false;
                            break;
                        }
                        b_vec[r] = bq;
                    }

                    array<Quaternion, QUAT_PDE_TERMS> theta;
                    vector<Quaternion> alpha;
                    double r_squared = 0.0;
                    double pde_share = 0.0;
                    if (build_ok && solve_pde_system(W_mat, P_mat, b_vec, theta, alpha, r_squared, pde_share) == QUAT_SOLVED) {
                        coeff_ = QuaternionPDEMatrixTransformCoeff(theta, alpha, r_squared, pde_share, solve_mode_);
                        if (coeff_.valid(atoms_count_)) {
                            solved = true;
                            diag.r_squared = r_squared;

                            // Spectral centroid & Weyl bias across packet weights
                            double energy_sum = 0.0;
                            double w_nu = 0.0;
                            double w_xi = 0.0;
                            for (size_t s = 0; s < atoms_count_; ++s) {
                                const double es = alpha[s].norm_sq();
                                energy_sum += es;
                                w_nu += es * abs(atom_omegas_[s]);
                                w_xi += es * atom_weyl_shifts_[s];
                            }
                            diag.spectral_centroid = (energy_sum > 1e-30 && isfinite(w_nu)) ? (w_nu / energy_sum) : 0.0;
                            diag.weyl_bias = (energy_sum > 1e-30 && isfinite(w_xi)) ? (w_xi / energy_sum) : 0.0;

                            // Combined relative state drift across c_t = (theta_t, alpha_t)
                            vector<Quaternion> curr_state;
                            curr_state.reserve(QUAT_PDE_TERMS + atoms_count_);
                            for (size_t p = 0; p < static_cast<size_t>(QUAT_PDE_TERMS); ++p) {
                                curr_state.push_back(theta[p]);
                            }
                            for (const Quaternion & q : alpha) {
                                curr_state.push_back(q);
                            }

                            auto prev_it = prev_state_.find(symbol);
                            if (prev_it != prev_state_.end() && prev_it->second.size() == curr_state.size()) {
                                double prev_n2 = 0.0;
                                double diff_n2 = 0.0;
                                for (size_t idx = 0; idx < curr_state.size(); ++idx) {
                                    prev_n2 += prev_it->second[idx].norm_sq();
                                    diff_n2 += (curr_state[idx] - prev_it->second[idx]).norm_sq();
                                }
                                diag.coeff_drift = (prev_n2 > 1e-24 && isfinite(diff_n2)) ? sqrt(diff_n2 / prev_n2) : 0.0;
                                prev_it->second = std::move(curr_state);
                            } else {
                                diag.coeff_drift = 0.0;
                                prev_state_[symbol] = std::move(curr_state);
                            }

                            // Forward one-step synthesis & inversion -> predicted_return
                            const size_t hlen = hist.r[0].size();
                            const auto ch_t0 = build_channel_params(hist, slow_ch, is_hyperbolic_, hlen, &signal);
                            const auto ch_t1 = build_channel_params(hist, slow_ch, is_hyperbolic_, hlen - 1);
                            const auto ch_t2 = build_channel_params(hist, slow_ch, is_hyperbolic_, hlen - 2);
                            if (ch_t0.has_value() && ch_t1.has_value() && ch_t2.has_value()) {
                                const double x_t = signal.r() * inv_s0;
                                const QuaternionMTransformDerivatives f0 = eval_quaternion_m_derivs(pde_block_, pde_xi_, pde_c_, *ch_t0, anchor_axis_, x_t);
                                const QuaternionMTransformDerivatives f1 = eval_quaternion_m_derivs(pde_block_, pde_xi_, pde_c_, *ch_t1, anchor_axis_, x_t);
                                const QuaternionMTransformDerivatives f2 = eval_quaternion_m_derivs(pde_block_, pde_xi_, pde_c_, *ch_t2, anchor_axis_, x_t);

                                bool fwd_ok = f0.val.is_finite() && f0.dx.is_finite() && f0.dxx.is_finite()
                                    && f1.val.is_finite() && f2.val.is_finite();
                                Quaternion b_fwd =
                                      (f0.val - 2.0 * f1.val + f2.val) * theta[0]
                                    + (f0.val - f1.val)                * theta[1]
                                    + f0.dxx                           * theta[2]
                                    + f0.dx                            * theta[3];

                                const size_t fwd_start = hlen - (atoms_count_ - 1);
                                for (size_t s = 0; s < atoms_count_ && fwd_ok; ++s) {
                                    optional<QuaternionChannelParams> ch_s;
                                    double x_s = 0.0;
                                    if (s + 1 < atoms_count_) {
                                        const size_t k = fwd_start + s;
                                        ch_s = build_channel_params(hist, slow_ch, is_hyperbolic_, k);
                                        x_s = hist.r[0][k] * inv_s0;
                                    } else {
                                        ch_s = ch_t0;
                                        x_s = x_t;
                                    }
                                    if (!ch_s.has_value()) {
                                        fwd_ok = false;
                                        break;
                                    }
                                    const Quaternion aval = eval_atom(s, *ch_s, x_s);
                                    if (!aval.is_finite()) {
                                        fwd_ok = false;
                                        break;
                                    }
                                    b_fwd += aval * alpha[s];
                                }

                                if (fwd_ok && b_fwd.is_finite()) {
                                    diag.predicted_return = invert_quaternion_chirp_free_return(
                                        b_fwd, rhs_block_.beta, rhs_xi_, rhs_c_, *ch_t0, anchor_axis_, slow_ch[0]->σ
                                    );
                                }
                            }

                            const double p_val = eval_close_channel_cdf(signal, hist, *slow_ch[0], is_hyperbolic_);
                            const bool has_valid_p = isfinite(p_val);
                            diag.p = has_valid_p ? p_val : 0.0;

                            const bool passes_gate =
                                (diag.r_squared > QUAT_R2_THRESHOLD)
                                && has_valid_p
                                && ((diag.p > MAX_P && signal.direction() == SignalDirection::LONG)
                                    || (diag.p < MIN_P && signal.direction() == SignalDirection::SHORT));

                            processed.emplace_back(emit_filtered_signal(signal, passes_gate, diag));
                        }
                    }
                }
            }

            if (!solved) {
                processed.emplace_back(emit_filtered_signal(signal, false, TransformDiagnostics{}));
            }
            append_symbol_observation(signal, hist);
        }

        return processed;
    }

    // --- 4. General Case: QMPT-PDE ---
    GaussianQuaternionPDEMatrixProductTransform::GaussianQuaternionPDEMatrixProductTransform(
        QuaternionPDESolveMode solve_mode,
        double ridge_lambda,
        const MatrixMxM & pde_matrix,
        const MatrixMxM & rhs_matrix
    ) : QuaternionPDETransformBase(
        static_cast<size_t>(QUAT_PDE_MPT_ATOMS),
        default_quat_pde_rows(static_cast<size_t>(QUAT_PDE_MPT_ATOMS), solve_mode),
        false,
        solve_mode,
        ridge_lambda,
        mpt_canonical_sl2(pde_matrix),
        mpt_weyl_shift(pde_matrix, MATRIX_PRODUCT_Z),
        mpt_canonical_sl2(rhs_matrix),
        mpt_weyl_shift(rhs_matrix, MATRIX_PRODUCT_Z),
        QUAT_AXIS_ANCHOR,
        slice_axes(static_cast<size_t>(QUAT_PDE_MPT_ATOMS)),
        make_quat_mpt_omegas(),
        make_quat_mpt_weyl()
    ) {}

    Quaternion GaussianQuaternionPDEMatrixProductTransform::eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const {
        return eval_quaternion_mpt(col, ch, atom_axes_[col], x);
    }

    HyperbolicQuaternionPDEMatrixProductTransform::HyperbolicQuaternionPDEMatrixProductTransform(
        QuaternionPDESolveMode solve_mode,
        double ridge_lambda,
        const MatrixMxM & pde_matrix,
        const MatrixMxM & rhs_matrix
    ) : QuaternionPDETransformBase(
        static_cast<size_t>(QUAT_PDE_MPT_ATOMS),
        default_quat_pde_rows(static_cast<size_t>(QUAT_PDE_MPT_ATOMS), solve_mode),
        true,
        solve_mode,
        ridge_lambda,
        mpt_canonical_sl2(pde_matrix),
        mpt_weyl_shift(pde_matrix, MATRIX_PRODUCT_Z),
        mpt_canonical_sl2(rhs_matrix),
        mpt_weyl_shift(rhs_matrix, MATRIX_PRODUCT_Z),
        QUAT_AXIS_ANCHOR,
        slice_axes(static_cast<size_t>(QUAT_PDE_MPT_ATOMS)),
        make_quat_mpt_omegas(),
        make_quat_mpt_weyl()
    ) {}

    Quaternion HyperbolicQuaternionPDEMatrixProductTransform::eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const {
        return eval_quaternion_mpt(col, ch, atom_axes_[col], x);
    }

    // --- 5. Specialization Case: QPRT-PDE ---
    GaussianQuaternionPDEPrimeRatioTransform::GaussianQuaternionPDEPrimeRatioTransform(
        QuaternionPDESolveMode solve_mode,
        size_t atoms_count,
        double ridge_lambda,
        const PrimeRatioMatrix & pde_matrix,
        const PrimeRatioMatrix & rhs_matrix
    ) : QuaternionPDETransformBase(
        clamp<size_t>(atoms_count, 3, static_cast<size_t>(QUAT_PDE_PRT_ATOMS)),
        default_quat_pde_rows(clamp<size_t>(atoms_count, 3, static_cast<size_t>(QUAT_PDE_PRT_ATOMS)), solve_mode),
        false,
        solve_mode,
        ridge_lambda,
        prt_canonical_sl2(pde_matrix),
        prt_weyl_shift(pde_matrix, PRIME_RATIO_Y),
        prt_canonical_sl2(rhs_matrix),
        prt_weyl_shift(rhs_matrix, PRIME_RATIO_Y),
        QUAT_AXIS_ANCHOR,
        slice_axes(clamp<size_t>(atoms_count, 3, static_cast<size_t>(QUAT_PDE_PRT_ATOMS))),
        make_quat_prt_omegas(clamp<size_t>(atoms_count, 3, static_cast<size_t>(QUAT_PDE_PRT_ATOMS))),
        make_quat_prt_weyl(clamp<size_t>(atoms_count, 3, static_cast<size_t>(QUAT_PDE_PRT_ATOMS)))
    ) {}

    Quaternion GaussianQuaternionPDEPrimeRatioTransform::eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const {
        return eval_quaternion_prt(col, ch, atom_axes_[col], x);
    }

    HyperbolicQuaternionPDEPrimeRatioTransform::HyperbolicQuaternionPDEPrimeRatioTransform(
        QuaternionPDESolveMode solve_mode,
        size_t atoms_count,
        double ridge_lambda,
        const PrimeRatioMatrix & pde_matrix,
        const PrimeRatioMatrix & rhs_matrix
    ) : QuaternionPDETransformBase(
        clamp<size_t>(atoms_count, 3, static_cast<size_t>(QUAT_PDE_PRT_ATOMS)),
        default_quat_pde_rows(clamp<size_t>(atoms_count, 3, static_cast<size_t>(QUAT_PDE_PRT_ATOMS)), solve_mode),
        true,
        solve_mode,
        ridge_lambda,
        prt_canonical_sl2(pde_matrix),
        prt_weyl_shift(pde_matrix, PRIME_RATIO_Y),
        prt_canonical_sl2(rhs_matrix),
        prt_weyl_shift(rhs_matrix, PRIME_RATIO_Y),
        QUAT_AXIS_ANCHOR,
        slice_axes(clamp<size_t>(atoms_count, 3, static_cast<size_t>(QUAT_PDE_PRT_ATOMS))),
        make_quat_prt_omegas(clamp<size_t>(atoms_count, 3, static_cast<size_t>(QUAT_PDE_PRT_ATOMS))),
        make_quat_prt_weyl(clamp<size_t>(atoms_count, 3, static_cast<size_t>(QUAT_PDE_PRT_ATOMS)))
    ) {}

    Quaternion HyperbolicQuaternionPDEPrimeRatioTransform::eval_atom(size_t col, const QuaternionChannelParams & ch, double x) const {
        return eval_quaternion_prt(col, ch, atom_axes_[col], x);
    }

} // namespace filter
