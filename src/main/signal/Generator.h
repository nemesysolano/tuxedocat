#ifndef __GENERATOR_H__
#define __GENERATOR_H__
#include <map>
#include <optional>
#include <span>
#include <vector>
#include <string>
#include "data/Bar.h"
#include "events/MarketEvent.h"
#include "events/SignalEvent.h"
#include "stats/averages.h"

using namespace std;
using namespace data;
using namespace events;

namespace strategy {
    class Generator {
        protected:
            map<string, vector<Bar>> bars_;
            double vol_blend_alpha_;
            double m7_k_tp_;
            double m7_min_rr_;

            /// Virtual hook invoked on every bar (once series.size() >= 2) before the MIN_FILTER_BARS gate,
            /// allowing stateful subclasses (e.g. ARModel-backed generators) to warm up in parallel.
            virtual void on_bar(const string & /*symbol*/, span<const Bar> /*series*/, double /*r*/) {}

            /// Virtual hook to transform base log-return moments (e.g. d2 or log-variance).
            /// Default returns the base log-return moments unchanged (used by NormalizedZGenerator).
            virtual optional<stats::Moments> transform_moments(
                double /*x_log_min*/,
                double /*x_log_max*/,
                const stats::LogReturnMoments & log_moments
            ) const {
                return stats::Moments(log_moments);
            }

            /// Virtual hook resolving distribution moments (μ, σ, ν) used for signal gating and barriers.
            /// Default applies `transform_moments` when extremes are present.
            virtual optional<stats::Moments> resolve_return_moments(
                const string & symbol,
                span<const Bar> bars_span,
                bool has_extremes,
                double x_log_min,
                double x_log_max,
                const stats::LogReturnMoments & base_moments
            ) const;

            /// Populate continuous rolling (μ, σ, r, M, δ) on every bar while gating direction on MIN_AVERAGE_BARS.
            void emit_signal(const string & symbol, vector<Signal> & signals);
        public:
            /// Maximum bar-to-bar price ratio inside the 60-bar lookback before flagging an unadjusted split/spin-off.
            static constexpr double SPLIT_DISCONTINUITY_WINDOW_RATIO = 1.85;
            /// Minimum M7 TP % move required to emit a raw directional signal (kept at 4% so Layer 2 baseline retains full history;
            /// stricter horizon-vol / amplitude gates are applied at Layer 3 in portfolio-backtest.py).
            static constexpr double M7_MIN_TP_PCT = 0.04;

            /// Returns true if any adjacent bar pair in `bars_span` exhibits a split/spin-off discontinuity (>= max_ratio or <= 1/max_ratio).
            static bool has_window_split_discontinuity(
                span<const Bar> bars_span,
                double max_ratio = SPLIT_DISCONTINUITY_WINDOW_RATIO
            ) noexcept;

            Generator(
                double vol_blend_alpha = 1.0,
                double m7_k_tp = 1.0,
                double m7_min_rr = 1.5
            )
                : bars_({}),
                  vol_blend_alpha_(vol_blend_alpha),
                  m7_k_tp_(m7_k_tp),
                  m7_min_rr_(m7_min_rr) {}

            virtual void add_signal(const string & symbol, vector<Signal> & signals) {
                emit_signal(symbol, signals);
            }
            virtual unique_ptr<SignalEvent> process_market(const MarketEvent & market_event);
            inline const map<string, vector<Bar>> & bars() { return bars_;}
            virtual ~Generator() = default;
            
    };
}

#endif