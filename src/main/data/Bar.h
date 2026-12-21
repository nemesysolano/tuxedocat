#ifndef __BAR_H__
#define __BAR_H__
#include <chrono>
#include "timeseries/timeseries.h"
#include <optional>
#include <span>
#include <cstddef>
#include "Result.h"

using namespace std::chrono;
using namespace std;

namespace data {
#ifdef _WIN32
    using volume_t = long long;
#else
    using volume_t = long;
#endif

    class Bar {

        private:
            sys_seconds timestamp_;
            const string symbol_;
            double open_price_;
            double high_price_;
            double low_price_;
            double close_price_;
            volume_t volume_;

        public:
            inline Bar(sys_seconds timestamp,
                const string & symbol,
                double open_price,
                double high_price,
                double low_price,
                double close_price,
                volume_t volume
            )
                : timestamp_(timestamp),
                  symbol_(symbol),
                  open_price_(open_price),
                  high_price_(high_price),
                  low_price_(low_price),
                  close_price_(close_price),
                  volume_(volume) {}

            inline Bar(const string & symbol): Bar(sys_seconds::min(), symbol, 0, 0, 0, 0, 0) {}
            
            sys_seconds timestamp() const { return timestamp_; }
            const string & symbol() const {return symbol_;}
            double open_price() const { return open_price_; }
            double high_price() const { return high_price_; }
            double low_price() const { return low_price_; }
            double close_price() const { return close_price_; }
            volume_t volume() const { return volume_; }

            inline void update(
                sys_seconds timestamp, 
                double open_price, 
                double high_price, 
                double low_price, 
                double close_price, 
                volume_t volume  
            ) {
                this->timestamp_ = timestamp;
                this->open_price_ = open_price; 
                this->high_price_ = high_price; 
                this->low_price_ = low_price; 
                this->close_price_ = close_price; 
                this->volume_ = volume;                 
            }
            ~Bar() = default;
     };
}
#endif