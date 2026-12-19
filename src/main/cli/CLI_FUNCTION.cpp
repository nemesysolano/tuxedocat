#include "CLI_FUNCTION.h"
#include "data/dataframe.h"
#include "feed/DataFrameFeed.h"
#include "utils/names.h"
#include "signal/NormalizedZGenerator.h"
#include "signal/EstimatedDevGenerator.h"
#include "signal/LogVarianceGenerator.h"
#include "signal/ARLogVolGenerator.h"
#include "filter/GeneralFractionalPacket.h"
#include "filter/MatrixProductPacket.h"
#include "filter/PrimeRatioTransform.h"
#include "filter/PDEAndMatrixTransform.h"
#include "filter/QuaternionTransform.h"
#include "filter/Baseline.h"

using namespace std;
using namespace dataframe;
using namespace feed;
using namespace filter;
using namespace strategy;

namespace cli {
    const string PLAY_SMALL_CAPS_STRATEGY("normalized-z");
    const string PLAY_ESTIMATED_STDEV_STRATEGY("estimated-stdev");
    const string PLAY_LOG_VARIANCE_STRATEGY("log-variance");
    const string PLAY_AR_LOG_VOL_STRATEGY("ar-log-vol");

    const string PLAY_BASELINE_FILTER("baseline");
    const string PLAY_GAUSSIAN_GENERAL_FILTER("gaussian-general");
    const string PLAY_HYPERBOLIC_GENERAL_FILTER("hyperbolic-general");
    const string PLAY_GAUSSIAN_MATRIX_PRODUCT_FILTER("gaussian-matrix-product");
    const string PLAY_HYPERBOLIC_MATRIX_PRODUCT_FILTER("hyperbolic-matrix-product");
    const string PLAY_GAUSSIAN_PRIME_RATIO_FILTER("gaussian-prime-ratio");
    const string PLAY_HYPERBOLIC_PRIME_RATIO_FILTER("hyperbolic-prime-ratio");
    const string PLAY_GAUSSIAN_PDE_MATRIX_PRODUCT_FILTER("gaussian-pde-matrix-product");
    const string PLAY_HYPERBOLIC_PDE_MATRIX_PRODUCT_FILTER("hyperbolic-pde-matrix-product");
    const string PLAY_GAUSSIAN_PDE_PRIME_RATIO_FILTER("gaussian-pde-prime-ratio");
    const string PLAY_HYPERBOLIC_PDE_PRIME_RATIO_FILTER("hyperbolic-pde-prime-ratio");
    const string PLAY_GAUSSIAN_QUATERNION_GENERAL_FILTER("gaussian-quaternion-general");
    const string PLAY_HYPERBOLIC_QUATERNION_GENERAL_FILTER("hyperbolic-quaternion-general");
    const string PLAY_GAUSSIAN_QUATERNION_MATRIX_PRODUCT_FILTER("gaussian-quaternion-matrix-product");
    const string PLAY_HYPERBOLIC_QUATERNION_MATRIX_PRODUCT_FILTER("hyperbolic-quaternion-matrix-product");
    const string PLAY_GAUSSIAN_QUATERNION_PRIME_RATIO_FILTER("gaussian-quaternion-prime-ratio");
    const string PLAY_HYPERBOLIC_QUATERNION_PRIME_RATIO_FILTER("hyperbolic-quaternion-prime-ratio");
    const string PLAY_GAUSSIAN_QUATERNION_PDE_MATRIX_PRODUCT_FILTER("gaussian-quaternion-pde-matrix-product");
    const string PLAY_HYPERBOLIC_QUATERNION_PDE_MATRIX_PRODUCT_FILTER("hyperbolic-quaternion-pde-matrix-product");
    const string PLAY_GAUSSIAN_QUATERNION_PDE_PRIME_RATIO_FILTER("gaussian-quaternion-pde-prime-ratio");
    const string PLAY_HYPERBOLIC_QUATERNION_PDE_PRIME_RATIO_FILTER("hyperbolic-quaternion-pde-prime-ratio");

    const set<string> generator_names({PLAY_SMALL_CAPS_STRATEGY, PLAY_ESTIMATED_STDEV_STRATEGY, PLAY_LOG_VARIANCE_STRATEGY, PLAY_AR_LOG_VOL_STRATEGY});
    const set<string> filter_names({
        PLAY_BASELINE_FILTER,
        PLAY_GAUSSIAN_GENERAL_FILTER,
        PLAY_HYPERBOLIC_GENERAL_FILTER,
        PLAY_GAUSSIAN_MATRIX_PRODUCT_FILTER,
        PLAY_HYPERBOLIC_MATRIX_PRODUCT_FILTER,
        PLAY_GAUSSIAN_PRIME_RATIO_FILTER,
        PLAY_HYPERBOLIC_PRIME_RATIO_FILTER,
        PLAY_GAUSSIAN_PDE_MATRIX_PRODUCT_FILTER,
        PLAY_HYPERBOLIC_PDE_MATRIX_PRODUCT_FILTER,
        PLAY_GAUSSIAN_PDE_PRIME_RATIO_FILTER,
        PLAY_HYPERBOLIC_PDE_PRIME_RATIO_FILTER,
        PLAY_GAUSSIAN_QUATERNION_GENERAL_FILTER,
        PLAY_HYPERBOLIC_QUATERNION_GENERAL_FILTER,
        PLAY_GAUSSIAN_QUATERNION_MATRIX_PRODUCT_FILTER,
        PLAY_HYPERBOLIC_QUATERNION_MATRIX_PRODUCT_FILTER,
        PLAY_GAUSSIAN_QUATERNION_PRIME_RATIO_FILTER,
        PLAY_HYPERBOLIC_QUATERNION_PRIME_RATIO_FILTER,
        PLAY_GAUSSIAN_QUATERNION_PDE_MATRIX_PRODUCT_FILTER,
        PLAY_HYPERBOLIC_QUATERNION_PDE_MATRIX_PRODUCT_FILTER,
        PLAY_GAUSSIAN_QUATERNION_PDE_PRIME_RATIO_FILTER,
        PLAY_HYPERBOLIC_QUATERNION_PDE_PRIME_RATIO_FILTER
    });
    
    journal_map create_journal_map(const vector<Signal> & signals, const DataFrameFeed & dataframe_feed) {
        journal_map journal;

        // Grouping signals by symbol into `journal` map.
        for(const Signal & signal: signals) {
            const auto dataframe_result = dataframe_feed.dataframe(signal.symbol());
            const DataFrame & dataframe = dataframe_result.value().get();
            const std::chrono::sys_seconds timestamp = signal.timestamp();

            if(!dataframe.timestamps().contains(timestamp)) {
                continue;
            }

            const string & symbol = signal.symbol();
            if(!journal.contains(symbol)) {
                journal.emplace(symbol, map<std::chrono::sys_seconds, pair<Bar, Signal>>());
            }
            map<std::chrono::sys_seconds, pair<Bar, Signal>> & entries = journal.at(signal.symbol());

            entries.emplace(timestamp, pair<Bar, Signal>(
                Bar(
                    timestamp,
                    symbol,
                    dataframe[timestamp, names::OPEN_PRICE].value(),
                    dataframe[timestamp, names::HIGH_PRICE].value(),
                    dataframe[timestamp, names::LOW_PRICE].value(),
                    dataframe[timestamp, names::CLOSE_PRICE].value(),
                    (int)dataframe[timestamp, names::VOLUME].value()
                ),
                Signal(signal)
            ));
        }

        return journal;
    }

    unique_ptr<Generator> generator_factory(const string & name) {
        if(name == PLAY_SMALL_CAPS_STRATEGY) {
            return make_unique<NormalizedZGenerator>();
        }else if (name == PLAY_ESTIMATED_STDEV_STRATEGY) {
            return make_unique<EstimatedDevGenerator>();
        }else if (name == PLAY_LOG_VARIANCE_STRATEGY) {
            return make_unique<LogVarianceGenerator>();
        }else if (name == PLAY_AR_LOG_VOL_STRATEGY) {
            return make_unique<ARLogVolGenerator>();
        }

        return nullptr;
    }

    unique_ptr<Filter> filter_factory(const string & name){
        if(name == PLAY_BASELINE_FILTER) {
            return make_unique<Baseline>();
        } else if (name == PLAY_GAUSSIAN_GENERAL_FILTER) {
            return make_unique<GaussianGeneralFractionalPacket>();
        } else if (name == PLAY_HYPERBOLIC_GENERAL_FILTER) {
            return make_unique<HyperbolicGeneralFractionalPacket>();
        } else if (name == PLAY_GAUSSIAN_MATRIX_PRODUCT_FILTER) {
            return make_unique<GaussianMatrixProductPacket>();
        } else if (name == PLAY_HYPERBOLIC_MATRIX_PRODUCT_FILTER) {
            return make_unique<HyperbolicMatrixProductPacket>();
        } else if (name == PLAY_GAUSSIAN_PRIME_RATIO_FILTER) {
            return make_unique<GaussianPrimeRatioTransform>();
        } else if (name == PLAY_HYPERBOLIC_PRIME_RATIO_FILTER) {
            return make_unique<HyperbolicPrimeRatioTransform>();
        } else if (name == PLAY_GAUSSIAN_PDE_MATRIX_PRODUCT_FILTER) {
            return make_unique<GaussianPDEMatrixProductTransform>();
        } else if (name == PLAY_HYPERBOLIC_PDE_MATRIX_PRODUCT_FILTER) {
            return make_unique<HyperbolicPDEMatrixProductTransform>();
        } else if (name == PLAY_GAUSSIAN_PDE_PRIME_RATIO_FILTER) {
            return make_unique<GaussianPDEPrimeRatioTransform>();
        } else if (name == PLAY_HYPERBOLIC_PDE_PRIME_RATIO_FILTER) {
            return make_unique<HyperbolicPDEPrimeRatioTransform>();
        } else if (name == PLAY_GAUSSIAN_QUATERNION_GENERAL_FILTER) {
            return make_unique<GaussianQuaternionGeneralPacket>();
        } else if (name == PLAY_HYPERBOLIC_QUATERNION_GENERAL_FILTER) {
            return make_unique<HyperbolicQuaternionGeneralPacket>();
        } else if (name == PLAY_GAUSSIAN_QUATERNION_MATRIX_PRODUCT_FILTER) {
            return make_unique<GaussianQuaternionMatrixProductPacket>();
        } else if (name == PLAY_HYPERBOLIC_QUATERNION_MATRIX_PRODUCT_FILTER) {
            return make_unique<HyperbolicQuaternionMatrixProductPacket>();
        } else if (name == PLAY_GAUSSIAN_QUATERNION_PRIME_RATIO_FILTER) {
            return make_unique<GaussianQuaternionPrimeRatioPacket>();
        } else if (name == PLAY_HYPERBOLIC_QUATERNION_PRIME_RATIO_FILTER) {
            return make_unique<HyperbolicQuaternionPrimeRatioPacket>();
        } else if (name == PLAY_GAUSSIAN_QUATERNION_PDE_MATRIX_PRODUCT_FILTER) {
            return make_unique<GaussianQuaternionPDEMatrixProductTransform>();
        } else if (name == PLAY_HYPERBOLIC_QUATERNION_PDE_MATRIX_PRODUCT_FILTER) {
            return make_unique<HyperbolicQuaternionPDEMatrixProductTransform>();
        } else if (name == PLAY_GAUSSIAN_QUATERNION_PDE_PRIME_RATIO_FILTER) {
            return make_unique<GaussianQuaternionPDEPrimeRatioTransform>();
        } else if (name == PLAY_HYPERBOLIC_QUATERNION_PDE_PRIME_RATIO_FILTER) {
            return make_unique<HyperbolicQuaternionPDEPrimeRatioTransform>();
        }        
        return nullptr;
    }    
}