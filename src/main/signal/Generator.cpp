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

    void Generator::emit_signal(
        const string & symbol,
        vector<Signal> & signals,
        const MomentsTransform & transform_moments
    ) {
        if (!bars_.contains(symbol) || bars_.at(symbol).size() <= MIN_FILTER_BARS) {
            return;
        }

        const auto & series = bars_.at(symbol);
        const span<const Bar> bars_span = span<const Bar>(series).subspan(series.size() - MIN_FILTER_BARS, MIN_FILTER_BARS);
        const auto lower_low = nearest_lower_low(bars_span);
        const auto higher_high = nearest_higher_high(bars_span);
        const double x_log_min = lower_low.has_value() ? lower_low->log_return : 0.0;
        const double x_log_max = higher_high.has_value() ? higher_high->log_return : 0.0;
        double x_min = lower_low.has_value() ? lower_low->price : 0.0;
        double x_max = higher_high.has_value() ? higher_high->price : 0.0;
        const sys_seconds timestamp = series.back().timestamp();
        const bool has_extremes = lower_low.has_value() && higher_high.has_value();
        const size_t window_size = has_extremes ? max(lower_low.value().index, higher_high.value().index) : 0;
        auto iterator = series.rbegin();
        const double last = series.rbegin()->close_price(); ++iterator;
        const double second_to_last = (*iterator).close_price();;        
        double M = 0.0;
        double δ = 0.0;
        double μ_ = 0.0;
        double σ_ = 0.0;
        int ν = 0;
        const double r_ = (last > 0.0 && second_to_last > 0.0) ? log(last / second_to_last) : 0.0;
        SignalDirection direction_ = SignalDirection::IDLE;
        double acceleration = 0;
        double velocity = 0;
        SignalReason reason_ = SignalReason::NONE;        
        const auto log_return_result = log_return_moments(bars_span);
        const auto price_moment_result = simple_moving_moments(bars_span, [](const Bar & bar) { return bar.close_price(); });

        if (price_moment_result.has_value()) {
            M = price_moment_result->μ;
            δ = price_moment_result->σ;
            acceleration = price_moment_result->a;
            velocity = price_moment_result->v;
        }

        bool has_dist_moments = false;
        if (log_return_result.has_value()) {
            const auto & base_moments = log_return_result.value();
            ν = base_moments.ν;
            μ_ = base_moments.μ;
            σ_ = base_moments.σ;
            has_dist_moments = isfinite(μ_) && isfinite(σ_) && σ_ > 0.0;

            if (has_extremes && transform_moments) {
                const optional<Moments> transformed = transform_moments(x_log_min, x_log_max, base_moments);
                if (transformed.has_value() && isfinite(transformed->μ) && isfinite(transformed->σ) && transformed->σ > 0.0) {
                    ν = transformed->ν;
                    μ_ = transformed->μ;
                    σ_ = transformed->σ;
                    has_dist_moments = true;
                } else {
                    has_dist_moments = false;
                }
            }
        }

        const bool has_split_discontinuity = has_window_split_discontinuity(bars_span);

        if (!has_split_discontinuity && window_size > MIN_WINDOW_SIZE && log_return_result.has_value() && price_moment_result.has_value() && has_dist_moments) {
            const double base_σ = log_return_result->σ;
            const double m1 = (base_σ > 0.0) ? (distributions::normal::standard_cdf(log_return_result->μ / base_σ) - 0.5) : 0.0;
            const double m2 = (δ > 0.0) ? (distributions::normal::standard_cdf((last - M) / δ) - 0.5) : 0.0;
            const double momentum = velocity + acceleration * window_size;
            const double position = last + velocity * window_size + (acceleration * window_size) / 2;

            if (position > x_max && momentum > 0 && m1 > 0.0 && m2 > 0.0 && m2 < 0.15) {
                direction_ = SignalDirection::LONG;
                reason_ = SignalReason::CONTINUATION;
            } else if (position < x_min && momentum < 0 && m1 < 0.0 && m2 < 0.0 && m2 > -0.15) {
                direction_ = SignalDirection::SHORT;
                reason_ = SignalReason::CONTINUATION;
            } else if (momentum < 0 && m1 > 0.0 && m2 > 0.0 && m2 < 0.15) {
                direction_ = SignalDirection::SHORT;
                reason_ = SignalReason::REVERSAL;
            } else if (momentum > 0 && m1 < 0.0 && m2 < 0.0 && m2 > -0.15) {
                direction_ = SignalDirection::LONG;
                reason_ = SignalReason::REVERSAL;
            }

            if (direction_ != SignalDirection::IDLE) {
                const double center = last;
                const double d_min = abs(M - x_min);
                const double d_max = abs(x_max - M);
                const double distance = (d_max + d_min) / 2.0;
                double x_min_adjusted = x_min;
                double x_max_adjusted = x_max;

                if (barrier_mode_ == BarrierMode::M7_PARAMETRIC) {
                    const double d_sign = (direction_ == SignalDirection::LONG) ? 1.0 : -1.0;
                    const double w_dbl = static_cast<double>(window_size);
                    const double alpha = clamp(vol_blend_alpha_, 0.0, 1.0);
                    const double phys_σ = (isfinite(base_σ) && base_σ > 0.0) ? base_σ : σ_;
                    const double sig_dist = center * max(phys_σ, 1e-4) * sqrt(w_dbl);
                    const double v_scale = (1.0 - alpha) * distance + alpha * sig_dist;

                    double e_move = 0.0;
                    if (reason_ == SignalReason::CONTINUATION) {
                        const double log_e = clamp((μ_ + 0.5 * phys_σ * phys_σ) * w_dbl, -0.25, 0.25);
                        e_move = d_sign * (center * (exp(log_e) - 1.0));
                    } else {
                        const double mean_rev = max(0.0, d_sign * (M - center));
                        const double kin_proj = max(0.0, d_sign * (velocity * w_dbl + 0.5 * acceleration * w_dbl));
                        e_move = mean_rev + min(kin_proj, v_scale);
                    }

                    const double tp_dist_m7 = max(e_move + m7_k_tp_ * v_scale, m7_min_rr_ * v_scale);
                    const double sl_dist_m7 = v_scale;
                    x_min_adjusted = (direction_ == SignalDirection::LONG) ? (center - sl_dist_m7) : (center - tp_dist_m7);
                    x_max_adjusted = (direction_ == SignalDirection::LONG) ? (center + tp_dist_m7) : (center + sl_dist_m7);
                } else {
                    const double delta_ratio = (M != 0.0 ? δ / abs(M) : 0.0);
                    const double acceleration_ratio = (M != 0.0 ? (abs(acceleration) * window_size) / (2*abs(M)) : 0.0);
                    const double velocity_ratio = (M != 0.0 ? (abs(velocity) * window_size) / abs(M) : 0.0);
                    x_min_adjusted = center - (direction_ == SignalDirection::SHORT ? distance * (2 + delta_ratio + acceleration_ratio + velocity_ratio) : distance);
                    x_max_adjusted = center + (direction_ == SignalDirection::LONG  ? distance * (2 + delta_ratio + acceleration_ratio + velocity_ratio) : distance);
                }

                const double tp_dist = (direction_ == SignalDirection::LONG) ? (x_max_adjusted - center) : (center - x_min_adjusted);
                const double sl_dist = (direction_ == SignalDirection::LONG) ? (center - x_min_adjusted) : (x_max_adjusted - center);
                const bool valid_rr = (barrier_mode_ == BarrierMode::M7_PARAMETRIC)
                    ? ((sl_dist > 0.0 && last > 0.0)
                        && ((tp_dist / sl_dist) >= m7_min_rr_)
                        && ((sl_dist / last) >= M7_MIN_HORIZON_VOL)
                        && ((tp_dist / last) >= M7_MIN_TP_PCT))
                    : ((sl_dist > 0.0 && last > 0.0)
                        && ((tp_dist / sl_dist) >= LEGACY_MIN_RR)
                        && ((tp_dist / last) >= LEGACY_MIN_TP_PCT));
                direction_ = (x_min_adjusted < x_max_adjusted) && (last > x_min_adjusted && last < x_max_adjusted) && valid_rr ? direction_ : SignalDirection::IDLE;
                if (direction_ == SignalDirection::IDLE) {
                    reason_ = SignalReason::NONE;
                }
                x_min = x_min_adjusted;
                x_max = x_max_adjusted;
            }
        }
        
        signals.emplace_back(Signal(timestamp, symbol, direction_, reason_, μ_, σ_, r_, window_size, 0, x_min, x_max, x_log_min, x_log_max, ν, M, δ, acceleration));
    }

    unique_ptr<SignalEvent> Generator::process_market(const MarketEvent & market_event) {
        const unordered_map<string,Bar> & bars = market_event.bars;
        vector<Signal> signals;
        
        for (const auto & [symbol, bar] : bars) {

            if(!bars_.contains(symbol)) {
                bars_.emplace(symbol, vector<Bar>());
            }

            vector<Bar> & bars = bars_.at(symbol);
            bars.emplace_back(bar);
            add_signal(symbol, signals);
        }

        SignalEvent signal_event(signals);
        
        return make_unique<SignalEvent>(std::move(signal_event));
    }
}