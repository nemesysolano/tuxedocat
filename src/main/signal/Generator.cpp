#include "Generator.h"
#include "events/SignalEvent.h"
#include "stats/averages.h"
#include "stats/distributions.h"
#include <algorithm>
#include <cmath>
#include <span>
#include <vector>

using namespace std;
using namespace data;
using namespace events;
using namespace stats;

namespace strategy {
    namespace {
        struct DirectionDecision {
            SignalDirection direction = SignalDirection::IDLE;
            SignalReason reason = SignalReason::NONE;
        };

        struct BarrierBounds {
            double x_min = 0.0;
            double x_max = 0.0;
        };

        DirectionDecision classify_direction(
            double last,
            double x_min,
            double x_max,
            double M,
            double δ,
            double velocity,
            double acceleration,
            size_t window_size,
            double base_μ,
            double base_σ
        ) noexcept {
            const double m1 = (base_σ > 0.0) ? (distributions::normal::standard_cdf(base_μ / base_σ) - 0.5) : 0.0;
            const double m2 = (δ > 0.0) ? (distributions::normal::standard_cdf((last - M) / δ) - 0.5) : 0.0;
            const double momentum = velocity + acceleration * window_size;
            const double position = last + velocity * window_size + (acceleration * window_size) / 2;
            const bool bull_zone = (m1 > 0.0 && m2 > 0.0 && m2 < 0.15);
            const bool bear_zone = (m1 < 0.0 && m2 < 0.0 && m2 > -0.15);

            if (bull_zone && momentum > 0 && position > x_max) return {SignalDirection::LONG,  SignalReason::CONTINUATION};
            if (bear_zone && momentum < 0 && position < x_min) return {SignalDirection::SHORT, SignalReason::CONTINUATION};
            if (bull_zone && momentum < 0)                     return {SignalDirection::SHORT, SignalReason::REVERSAL};
            if (bear_zone && momentum > 0)                     return {SignalDirection::LONG,  SignalReason::REVERSAL};
            return {};
        }

        BarrierBounds compute_barriers(
            SignalDirection direction,
            SignalReason reason,
            double center,
            double x_min,
            double x_max,
            double M,
            double velocity,
            double acceleration,
            size_t window_size,
            double μ,
            double σ,
            double base_σ,
            double vol_blend_alpha,
            double m7_k_tp,
            double m7_min_rr
        ) noexcept {
            const double distance = (abs(x_max - M) + abs(M - x_min)) / 2.0;
            const bool is_long = (direction == SignalDirection::LONG);
            const double d_sign = is_long ? 1.0 : -1.0;
            const double w_dbl = static_cast<double>(window_size);
            const double alpha = clamp(vol_blend_alpha, 0.0, 1.0);
            const double phys_σ = (isfinite(base_σ) && base_σ > 0.0) ? base_σ : σ;
            const double sig_dist = center * max(phys_σ, 1e-4) * sqrt(w_dbl);
            const double v_scale = (1.0 - alpha) * distance + alpha * sig_dist;

            double e_move = 0.0;
            if (reason == SignalReason::CONTINUATION) {
                const double log_e = clamp((μ + 0.5 * phys_σ * phys_σ) * w_dbl, -0.25, 0.25);
                e_move = d_sign * (center * (exp(log_e) - 1.0));
            } else {
                const double mean_rev = max(0.0, d_sign * (M - center));
                const double kin_proj = max(0.0, d_sign * (velocity * w_dbl + 0.5 * acceleration * w_dbl));
                e_move = mean_rev + min(kin_proj, v_scale);
            }

            const double tp_dist = max(e_move + m7_k_tp * v_scale, m7_min_rr * v_scale);
            const double sl_dist = v_scale;
            return {
                is_long ? (center - sl_dist) : (center - tp_dist),
                is_long ? (center + tp_dist) : (center + sl_dist)
            };
        }

        bool is_valid_barrier(
            SignalDirection direction,
            double last,
            const BarrierBounds & bounds,
            double m7_min_rr
        ) noexcept {
            if (!(bounds.x_min < bounds.x_max && last > bounds.x_min && last < bounds.x_max && last > 0.0)) {
                return false;
            }
            const bool is_long = (direction == SignalDirection::LONG);
            const double tp_dist = is_long ? (bounds.x_max - last) : (last - bounds.x_min);
            const double sl_dist = is_long ? (last - bounds.x_min) : (bounds.x_max - last);
            return sl_dist > 0.0
                && (tp_dist / sl_dist) >= (m7_min_rr - 1e-9)
                && (tp_dist / last) >= Generator::M7_MIN_TP_PCT;
        }
    } // namespace

    bool Generator::has_window_split_discontinuity(span<const Bar> bars_span, double max_ratio) noexcept {
        if (bars_span.size() < 2 || !isfinite(max_ratio) || max_ratio <= 1.0) {
            return false;
        }
        const double min_ratio = 1.0 / max_ratio;
        for (size_t i = 1; i < bars_span.size(); ++i) {
            const double prev_c = bars_span[i - 1].close_price();
            const double o = bars_span[i].open_price();
            const double h = bars_span[i].high_price();
            const double l = bars_span[i].low_price();
            const double c = bars_span[i].close_price();
            if (!isfinite(prev_c) || prev_c <= 0.0 || !isfinite(o) || o <= 0.0 || !isfinite(c) || c <= 0.0) {
                return true;
            }
            const double o_ratio = o / prev_c;
            const double c_ratio = c / prev_c;
            if (o_ratio >= max_ratio || o_ratio <= min_ratio || c_ratio >= max_ratio || c_ratio <= min_ratio) {
                return true;
            }
            if (isfinite(h) && h > 0.0 && (h / prev_c) >= max_ratio) {
                return true;
            }
            if (isfinite(l) && l > 0.0 && (l / prev_c) <= min_ratio) {
                return true;
            }
        }
        return false;
    }

    optional<Moments> Generator::resolve_return_moments(
        const string & /*symbol*/,
        span<const Bar> /*bars_span*/,
        bool has_extremes,
        double x_log_min,
        double x_log_max,
        const LogReturnMoments & base_moments
    ) const {
        if (!has_extremes) {
            return Moments(base_moments);
        }
        return transform_moments(x_log_min, x_log_max, base_moments);
    }

    void Generator::emit_signal(const string & symbol, vector<Signal> & signals) {
        const auto it = bars_.find(symbol);
        if (it == bars_.end() || it->second.size() < 2) {
            return;
        }

        const auto & series = it->second;
        const double last = series.back().close_price();
        const double second_to_last = series[series.size() - 2].close_price();
        const double r_ = (last > 0.0 && second_to_last > 0.0) ? log(last / second_to_last) : 0.0;

        on_bar(symbol, series, r_);

        if (series.size() <= MIN_FILTER_BARS) {
            return;
        }

        const span<const Bar> bars_span = span<const Bar>(series).subspan(series.size() - MIN_FILTER_BARS, MIN_FILTER_BARS);
        const auto lower_low = nearest_lower_low(bars_span);
        const auto higher_high = nearest_higher_high(bars_span);
        const bool has_extremes = lower_low.has_value() && higher_high.has_value();
        const double x_log_min = lower_low.has_value() ? lower_low->log_return : 0.0;
        const double x_log_max = higher_high.has_value() ? higher_high->log_return : 0.0;
        double x_min = lower_low.has_value() ? lower_low->price : 0.0;
        double x_max = higher_high.has_value() ? higher_high->price : 0.0;
        const size_t window_size = has_extremes ? max(lower_low->index, higher_high->index) : 0;

        const sys_seconds timestamp = series.back().timestamp();
        const auto log_return_result = log_return_moments(bars_span);
        const auto price_moment_result = simple_moving_moments(bars_span, [](const Bar & bar) { return bar.close_price(); });
        const double M = price_moment_result.has_value() ? price_moment_result->μ : 0.0;
        const double δ = price_moment_result.has_value() ? price_moment_result->σ : 0.0;
        const double velocity = price_moment_result.has_value() ? price_moment_result->v : 0.0;
        const double acceleration = price_moment_result.has_value() ? price_moment_result->a : 0.0;

        double μ_ = 0.0;
        double σ_ = 0.0;
        int ν = 0;
        bool has_dist_moments = false;
        if (log_return_result.has_value()) {
            const auto & base = log_return_result.value();
            ν = base.ν;
            μ_ = base.μ;
            σ_ = base.σ;
            has_dist_moments = isfinite(μ_) && isfinite(σ_) && σ_ > 0.0;

            const optional<Moments> resolved = resolve_return_moments(
                symbol, bars_span, has_extremes, x_log_min, x_log_max, base
            );
            if (resolved.has_value() && isfinite(resolved->μ) && isfinite(resolved->σ) && resolved->σ > 0.0) {
                ν = resolved->ν;
                μ_ = resolved->μ;
                σ_ = resolved->σ;
                has_dist_moments = true;
            } else {
                has_dist_moments = false;
            }
        }

        DirectionDecision decision;
        if (!has_window_split_discontinuity(bars_span)
            && window_size > MIN_WINDOW_SIZE
            && log_return_result.has_value()
            && price_moment_result.has_value()
            && has_dist_moments) {
            const double base_σ = log_return_result->σ;
            decision = classify_direction(
                last, x_min, x_max, M, δ, velocity, acceleration, window_size, log_return_result->μ, base_σ
            );

            if (decision.direction != SignalDirection::IDLE) {
                const BarrierBounds bounds = compute_barriers(
                    decision.direction, decision.reason,
                    last, x_min, x_max, M, velocity, acceleration, window_size,
                    μ_, σ_, base_σ, vol_blend_alpha_, m7_k_tp_, m7_min_rr_
                );
                if (!is_valid_barrier(decision.direction, last, bounds, m7_min_rr_)) {
                    decision = {};
                }
                x_min = bounds.x_min;
                x_max = bounds.x_max;
            }
        }

        signals.emplace_back(
            timestamp, symbol, decision.direction, decision.reason,
            μ_, σ_, r_, window_size, 0, x_min, x_max, x_log_min, x_log_max, ν, M, δ, acceleration
        );
    }

    unique_ptr<SignalEvent> Generator::process_market(const MarketEvent & market_event) {
        const unordered_map<string,Bar> & bars = market_event.bars;
        vector<Signal> signals;
        
        for (const auto & [symbol, bar] : bars) {
            bars_[symbol].emplace_back(bar);
            add_signal(symbol, signals);
        }

        SignalEvent signal_event(signals);
        return make_unique<SignalEvent>(std::move(signal_event));
    }
}