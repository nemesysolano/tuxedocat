#ifndef __SIGNAL_EVENT_H__
#define __SIGNAL_EVENT_H__
#include "Event.h"
#include "data/Bar.h"
#include <string>
#include <chrono>
#include <format>
#include <string_view>
#include <unordered_map>
#include <vector>
#include "data/SignalDirection.h"
#include "data/SignalReason.h"

using namespace std;
using namespace std::chrono;
using namespace data;

namespace events {
    class Signal {
        private:
            sys_seconds timestamp_;
            string symbol_;
            SignalDirection direction_;
            SignalReason reason_;
            double μ_;
            double σ_;
            double r_;
            size_t window_size_;
            double p_;
            double x_min_;
            double x_max_;
            double x_log_min_;
            double x_log_max_;
            int ν_;
            double M_;
            double δ_;
            double a_;
            double r_squared_;
            double predicted_return_;
            double weyl_bias_;
            double spectral_centroid_;
            double coeff_drift_;
        public:
            Signal(
                sys_seconds timestamp, const string & symbol, SignalDirection direction, SignalReason reason,
                double μ, double σ, double r, size_t window_size, double p,
                double x_min, double x_max, double x_log_min, double x_log_max,
                int ν, double M, double δ, double a,
                double r_squared = 0.0,
                double predicted_return = 0.0,
                double weyl_bias = 0.0,
                double spectral_centroid = 0.0,
                double coeff_drift = 0.0
            ): timestamp_(timestamp), symbol_(symbol), direction_(direction), reason_(reason),
               μ_(μ), σ_(σ), r_(r), window_size_(window_size), p_(p),
               x_min_(x_min), x_max_(x_max), x_log_min_(x_log_min), x_log_max_(x_log_max),
               ν_(ν), M_(M), δ_(δ), a_(a),
               r_squared_(r_squared),
               predicted_return_(predicted_return),
               weyl_bias_(weyl_bias),
               spectral_centroid_(spectral_centroid),
               coeff_drift_(coeff_drift) {}


            sys_seconds timestamp() const { return timestamp_; }
            const string & symbol() const { return symbol_; }
            SignalDirection direction() const { return direction_; }
            SignalReason reason() const { return reason_; }
            double μ() const { return μ_; }
            size_t window_size() const { return window_size_; }
            double σ() const { return σ_; }
            double p() const { return p_; }
            double r() const { return r_; }
            double x_min() const { return x_min_; }
            double x_max() const { return x_max_; }
            double x_log_min() const { return x_log_min_; }
            double x_log_max() const { return x_log_max_; }
            int ν() const { return ν_; }
            double M() const { return M_;}
            double δ() const { return δ_; }
            double a() const { return a_; }
            double r_squared() const { return r_squared_; }
            double predicted_return() const { return predicted_return_; }
            double weyl_bias() const { return weyl_bias_; }
            double spectral_centroid() const { return spectral_centroid_; }
            double coeff_drift() const { return coeff_drift_; }
    };

    class SignalEvent: public Event {    
        private:
            vector<Signal> signals_;
        public:
            inline SignalEvent(const vector<Signal> & signals ):Event(EventType::SIGNAL), signals_(signals){}
            inline SignalEvent(vector<Signal> && signals):Event(EventType::SIGNAL), signals_(std::move(signals)){}
            inline unique_ptr<Event> clone() const override {
                return make_unique<SignalEvent>(signals_);
            }
            inline const vector<Signal> & signals() const { return signals_;}

    };
}


#endif