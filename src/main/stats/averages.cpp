#include "averages.h"
#include <algorithm>
#include <cmath>
#include "data/D2.h"
#include <vector>
#include <ranges>
#include <span>
#include "stats/differences.h"
#include "utils/constants.h"

using namespace std;
using namespace data;
using namespace stats;
using namespace constants;

namespace stats {
    optional<Extreme> nearest_higher_high(span<const Bar> series){
        if (series.size() < 2) {
            return {};
        }

        const double current_price = series.back().high_price();
        if (!isfinite(current_price) || current_price <= 0.0) {
            return {};
        }
        for (size_t distance = 1; distance < series.size(); ++distance) {
            const Bar& bar_t = series[series.size() - 1 - distance];
            const double higher_price = bar_t.high_price();

            if (isfinite(higher_price) && higher_price > current_price) {
                return Extreme(distance, higher_price, log(higher_price / current_price));
            }
        }

        return {};
    }
    
    optional<Extreme> nearest_lower_low(span<const Bar> series){
        if (series.size() < 2) {
            return {};
        }

        const double current_price = series.back().low_price();        
        if (!isfinite(current_price) || current_price <= 0.0) {
            return {};
        }
        for (size_t distance = 1; distance < series.size(); ++distance) {
            const Bar& bar_t = series[series.size() - 1 - distance];
            const double lower_price = bar_t.low_price();

            if (isfinite(lower_price) && lower_price > 0.0 && lower_price < current_price) {
                return Extreme{distance, lower_price, log(lower_price / current_price)};
            }
        }

        return {};
    }
    
    expected<LogReturnMoments, TuxedoError> log_return_moments(span<const Bar> series) {
        if(series.size() < MIN_AVERAGE_BARS) {
            return unexpected(TuxedoError::ERR_ARR_INDEX_OUT_OF_BOUNDS);
        }
        auto series_prev = series.begin();
        auto series_next = series_prev + 1;
        auto series_end = series.end();     
        vector<double> log_series;
        double log_sum = 0;
        double log_return = 0;

        while(series_next != series_end) {
            log_return = log(series_next->close_price()/series_prev->close_price());
            log_sum += log_return;
            log_series.emplace_back(log_return);
            series_prev++;
            series_next++;
        }

        double μ = log_sum / series.size(); // Mean
        double diff_sum = 0;
        auto log_end = log_series.end();
        for(auto iterator = log_series.begin(); iterator != log_end; iterator++) {
            diff_sum += (*iterator - μ) * (*iterator - μ);
        }
        double σ = sqrt(diff_sum / (series.size()-1));
        int ν = (int)(series.size()-1);

        const auto [velocity, acceleration] = weighted_kinematics(
            series,
            [](const Bar & bar) { return bar.close_price(); }
        );
        return LogReturnMoments(μ, σ, ν, velocity, acceleration, log_series);         
    }

    pair<double, double> weighted_kinematics(span<const double> series) {
        const optional<vector<double>> diff_1 = first_order_diff(series);
        if (!diff_1.has_value() || diff_1->empty()) {
            return {0.0, 0.0};
        }
        const double velocity = weighted_average(diff_1.value());

        const optional<vector<double>> diff_2 = first_order_diff(diff_1.value());
        if (!diff_2.has_value() || diff_2->empty()) {
            return {velocity, 0.0};
        }
        const double acceleration = weighted_average(diff_2.value());
        return {velocity, acceleration};
    }

    pair<double, double> weighted_kinematics(span<const Bar> series, function<double(const Bar&)> mapper) {
        const optional<vector<double>> diff_1 = first_order_diff(series, std::move(mapper));
        if (!diff_1.has_value() || diff_1->empty()) {
            return {0.0, 0.0};
        }
        const double velocity = weighted_average(diff_1.value());

        const optional<vector<double>> diff_2 = first_order_diff(diff_1.value());
        if (!diff_2.has_value() || diff_2->empty()) {
            return {velocity, 0.0};
        }
        const double acceleration = weighted_average(diff_2.value());
        return {velocity, acceleration};
    }

    expected<Moments, TuxedoError> simple_moving_moments(span<const double> series) {
        if(series.size() < MIN_AVERAGE_BARS) {
            return unexpected(TuxedoError::ERR_ARR_INDEX_OUT_OF_BOUNDS);
        }

        double sum = 0;
        auto end = series.end();
        for(auto iterator = series.begin(); iterator != end; iterator++) {
            sum += *iterator;
        }
        double μ = sum / series.size(); // Mean

        double diff_sum = 0;
        for(auto iterator = series.begin(); iterator != end; iterator++) {
            diff_sum += (*iterator - μ) * (*iterator - μ);
        }
        double σ = sqrt(diff_sum / (series.size()-1));
        int ν = (int)(series.size()-1);
        const auto [velocity, acceleration] = weighted_kinematics(series);

        return Moments(μ, σ, ν, velocity, acceleration);

    }

    expected<Moments, TuxedoError> simple_moving_moments(span<const Bar> series, function<double(const Bar&)> mapper) {
        vector<double> v;
        v.reserve(series.size());
        
        for(const Bar & bar: series) {
            v.emplace_back(mapper(bar));
        }
        span<const double> series_span(v);
        return simple_moving_moments(series_span);
    }

    expected<Moments, TuxedoError> d2_moments(double x_min, double x_max, span<const double> series) {
        size_t n = series.size() > D2_TABLE.size() ? D2_TABLE.size() : series.size();
        const double & d2 = D2_TABLE.at(n-1);
        const double μ = (x_max + x_min) / 2;
        const double R = abs(x_max - x_min);
        const double σ = R / d2;
        int ν = (int)(series.size()-1);
        const auto [velocity, acceleration] = weighted_kinematics(series);

        return Moments(μ, σ, ν, velocity, acceleration);
    }

    expected<Moments, TuxedoError> log_variance_moments(double x_min, double x_max, span<const double> series) {
        if (!isfinite(x_min) || !isfinite(x_max)) {
            return unexpected(TuxedoError::ERR_BAD_INPUT);
        }
        double R = exp(x_max / x_min);
        double divisor = exp(2 * sqrt(log(2)));

        if(x_max < 0 || x_min < 0) {
            R = exp(R);
            divisor = exp(divisor);
        }

        const double μ = (x_max + x_min) / 2;
        const double σ = R / divisor;
        int ν = (int)(series.size()-1);
        const auto [velocity, acceleration] = weighted_kinematics(series);

        return Moments(μ, σ, ν, velocity, acceleration);
    }
}