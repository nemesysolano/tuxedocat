#ifndef __AR_LOG_VOL_GENERATOR_H__
#define __AR_LOG_VOL_GENERATOR_H__
#include "LogVolGenerator.h"

namespace strategy {
    /**
     * 4th signal generator applying AR(3, 50) (via `timeseries::model::ARModel`) to
     * 5-day rolling Yang-Zhang OHLC log-volatility (Tsay Ch. 3.15).
     * Total warmup is `YZ_WINDOW + AR_WINDOW_SIZE = 55 <= MIN_FILTER_BARS (60)`.
     */
    class ARLogVolGenerator: public LogVolGenerator<timeseries::model::ARModel, 3, 50, 5, 20> {
        public:
            static constexpr std::size_t AR_ORDER = MODEL_ORDER;
            static constexpr std::size_t AR_WINDOW_SIZE = MODEL_WINDOW_SIZE;

            using LogVolGenerator::LogVolGenerator;
    };
}

#endif
