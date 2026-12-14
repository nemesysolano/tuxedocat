#ifndef __GENERATOR_H__
#define __GENERATOR_H__
#include <functional>
#include <map>
#include <optional>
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
    enum class BarrierMode {
        LEGACY_SWING,   ///< Original swing distance * (2 + delta/acc/vel ratios)
        M7_PARAMETRIC,  ///< Regime-aware expected return + blended (distance, S*sigma*sqrt(W))
    };

    class Generator {
        protected:
            map<string, vector<Bar>> bars_;
            BarrierMode barrier_mode_;
            double vol_blend_alpha_;
            double m7_k_tp_;
            double m7_min_rr_;

            using MomentsTransform = function<optional<stats::Moments>(
                double x_log_min,
                double x_log_max,
                const stats::LogReturnMoments & log_moments
            )>;

            /// Populate continuous rolling (μ, σ, r, M, δ) on every bar while gating direction on MIN_AVERAGE_BARS.
            void emit_signal(
                const string & symbol,
                vector<Signal> & signals,
                const MomentsTransform & transform_moments = {}
            );
        public:
            /// Maximum bar-to-bar price ratio inside the 60-bar lookback before flagging an unadjusted split/spin-off.
            static constexpr double SPLIT_DISCONTINUITY_WINDOW_RATIO = 1.85;
            /// Minimum M7 TP % move required to emit a raw directional signal (kept at 4% so Layer 2 baseline retains full history;
            /// stricter horizon-vol / amplitude gates are applied at Layer 3 in portfolio-backtest.py).
            static constexpr double M7_MIN_TP_PCT = 0.04;
            static constexpr double LEGACY_MIN_TP_PCT = 0.04;
            static constexpr double LEGACY_MIN_RR = 1.15;

            /// Returns true if any adjacent bar pair in `bars_span` exhibits a split/spin-off discontinuity (>= max_ratio or <= 1/max_ratio).
            static bool has_window_split_discontinuity(
                span<const Bar> bars_span,
                double max_ratio = SPLIT_DISCONTINUITY_WINDOW_RATIO
            ) noexcept;

            Generator(
#ifdef GENERATOR_BARRIER_LEGACY
                BarrierMode barrier_mode = BarrierMode::LEGACY_SWING,
#else
                BarrierMode barrier_mode = BarrierMode::M7_PARAMETRIC,
#endif
                double vol_blend_alpha = 1.0,
                double m7_k_tp = 1.0,
                double m7_min_rr = 1.5
            )
                : bars_({}),
                  barrier_mode_(barrier_mode),
                  vol_blend_alpha_(vol_blend_alpha),
                  m7_k_tp_(m7_k_tp),
                  m7_min_rr_(m7_min_rr) {}

            inline void set_barrier_mode(
                BarrierMode mode,
                double vol_blend_alpha = 1.0,
                double m7_k_tp = 1.0,
                double m7_min_rr = 1.5
            ) {
                barrier_mode_ = mode;
                vol_blend_alpha_ = vol_blend_alpha;
                m7_k_tp_ = m7_k_tp;
                m7_min_rr_ = m7_min_rr;
            }
            inline BarrierMode barrier_mode() const { return barrier_mode_; }
            virtual void add_signal(const string & symbol, vector<Signal> & signals) = 0;
            virtual unique_ptr<SignalEvent> process_market(const MarketEvent & market_event);
            inline const map<string, vector<Bar>> & bars() { return bars_;}
            virtual ~Generator(){}
            
    };
}

#endif