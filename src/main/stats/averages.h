#ifndef __AVERAGES_H__
#define __AVERAGES_H__
#include "timeseries/timeseries.h"
#include <optional>
#include <span>
#include <functional>
#include "data/Result.h"
#include "data/Bar.h"
#include "events/SignalEvent.h"
#include "utils/constants.h"

using namespace std;
using namespace data;
using namespace constants;

namespace stats {
    
    class Moments {
        public:
            inline Moments(double μ_, double σ_, int ν_, double v_, double a_) :μ(μ_), σ(σ_), ν(ν_), v(v_), a(a_){}
            const double μ; // Mean
            const double σ; // Standard Deviation
            const int ν; // degrees of freedom.
            const double v; // velocity
            const double a; // acceleration
    };    

    class LogReturnMoments: public Moments {
        
        public:            
            LogReturnMoments(double μ_, double σ_, int ν_, double v_, double a_, vector<double> & log_returns_): Moments(μ_, σ_, ν_, v_, a_), log_returns(std::move(log_returns_)){}
            const vector<double> log_returns;
    };
    
    class Extreme {
        public:
            const size_t index;
            const double price;
            const double log_return;

            inline Extreme(size_t index_, double price_, double log_return_): index(index_), price(price_), log_return(log_return_) {}
    };    
    
    optional<Extreme> nearest_higher_high(span<const Bar> series); // $x_{\max}(t)$
    optional<Extreme> nearest_lower_low(span<const Bar> series);
    expected<Moments, TuxedoError> simple_moving_moments(span<const double> series);
    expected<LogReturnMoments, TuxedoError> log_return_moments(span<const Bar> series);
    expected<Moments, TuxedoError> d2_moments(double x_min, double x_max, span<const double> series);
    expected<Moments, TuxedoError> log_variance_moments(double x_min, double x_max, span<const double> series);
    expected<Moments, TuxedoError> simple_moving_moments(span<const Bar> series, function<double(const Bar&)> mapper);
    
    inline double sum(span<const double> series) {
        double total = 0.0;
        for (const double value : series) {
            total += value;
        }
        return total;
    }
    inline double sum(const vector<double> & series) {
        span<const double> series_(series);
        return sum(series_);
    }

    inline double weighted_average(span<const double> series) {
        if (series.empty()) {
            return 0.0;
        }
        double weighted_sum = 0.0;
        const size_t n = series.size();
        for (size_t i = 0; i < n; ++i) {
            weighted_sum += static_cast<double>(i + 1) * series[i];
        }
        const double weight_total = static_cast<double>(n * (n + 1)) / 2.0;
        return weighted_sum / weight_total;
    }

    inline double weighted_average(const vector<double> & series) {
        return weighted_average(span<const double>(series));
    }

    pair<double, double> weighted_kinematics(span<const double> series);
    pair<double, double> weighted_kinematics(span<const Bar> series, function<double(const Bar&)> mapper);

    inline double sign(double value) {
        return (value > 0.0) ? 1.0 : ((value < 0.0) ? -1.0 : 0.0);
    }

    inline double signum(double value) {
        return sign(value);
    }
}

#endif