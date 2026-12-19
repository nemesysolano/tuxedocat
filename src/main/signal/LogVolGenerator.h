#ifndef __LOG_VOL_GENERATOR_H__
#define __LOG_VOL_GENERATOR_H__
#include <algorithm>
#include <cmath>
#include <concepts>
#include <optional>
#include <span>
#include <string>
#include <unordered_map>
#include "Generator.h"
#include "timeseries/model/Model.h"

namespace strategy {
    /// Computes rolling Yang-Zhang (2000) daily OHLC volatility over the trailing `window` bar transitions
    /// (requires `window >= 2` and `bars.size() >= window + 1`). Returns `nullopt` if prices are non-positive or non-finite.
    std::optional<double> yang_zhang_vol(std::span<const data::Bar> bars, std::size_t window) noexcept;

    /**
     * Reusable Generator template applying a rolling `timeseries::model::LinearModel`
     * (e.g. `ARModel`, `MAModel`) to `YZWindow`-day rolling Yang-Zhang OHLC log-volatility
     * (Tsay Ch. 3.15).
     *
     * Keeps the smooth 60-bar log-return drift `μ` while replacing `σ` with the
     * Jensen-corrected `Horizon`-step log-volatility forecast whenever `model.r2() >= MIN_R2`.
     */
    template<
        typename ModelT,
        std::size_t Order,
        std::size_t WindowSize = 50,
        std::size_t YZWindow = 5,
        std::size_t Horizon = 20
    >
        requires std::derived_from<ModelT, timeseries::model::LinearModel>
    class LogVolGenerator: public Generator {
        protected:
            std::unordered_map<std::string, ModelT> models_;

            void on_bar(const std::string & symbol, std::span<const data::Bar> series, double /*r*/) override {
                const std::optional<double> yz = yang_zhang_vol(series, YZWindow);
                if (!yz.has_value()) {
                    return;
                }

                auto it = models_.find(symbol);
                if (it == models_.end()) {
                    it = models_.emplace(symbol, ModelT::create(Order, WindowSize)).first;
                }
                it->second.push(std::log(*yz));
            }

            std::optional<stats::Moments> resolve_return_moments(
                const std::string & symbol,
                std::span<const data::Bar> /*bars_span*/,
                bool /*has_extremes*/,
                double /*x_log_min*/,
                double /*x_log_max*/,
                const stats::LogReturnMoments & base_moments
            ) const override {
                const auto it = models_.find(symbol);
                if (it == models_.end() || !it->second.is_ready() || !(it->second.r2() >= MIN_R2)) {
                    return std::nullopt;
                }

                const ModelT & model = it->second;
                const double multi_lv = model.mean_forecast(Horizon);
                const double lv_hat = std::isfinite(multi_lv) ? multi_lv : model.μ();
                if (!std::isfinite(lv_hat)) {
                    return std::nullopt;
                }

                const double sig_a = model.σ();
                const double jensen_corr = std::isfinite(sig_a) ? (0.5 * sig_a * sig_a) : 0.0;
                const double sigma_hat = std::exp(std::clamp(lv_hat + jensen_corr, -8.0, 0.0));
                if (!std::isfinite(sigma_hat) || sigma_hat <= 0.0) {
                    return std::nullopt;
                }

                return stats::Moments(base_moments.μ, sigma_hat, model.ν(), base_moments.v, base_moments.a);
            }

        public:
            static constexpr std::size_t YZ_WINDOW = YZWindow;
            static constexpr std::size_t MODEL_ORDER = Order;
            static constexpr std::size_t MODEL_WINDOW_SIZE = WindowSize;
            static constexpr std::size_t FORECAST_HORIZON = Horizon;
            static constexpr double MIN_R2 = 0.70;

            using Generator::Generator;
    };
}

#endif
