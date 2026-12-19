  #ifndef __ESTIMATED_DEV_GENERATOR_H__
#define  __ESTIMATED_DEV_GENERATOR_H__
#include "Generator.h"
#include "data/Bar.h"
#include "stats/averages.h"
#include <string>
#include <unordered_map>

using namespace std;
using namespace data;
using namespace events;
using namespace stats;

namespace strategy {
    class EstimatedDevGenerator: public Generator {
        protected:
            optional<stats::Moments> transform_moments(
                double x_log_min,
                double x_log_max,
                const stats::LogReturnMoments & log_moments
            ) const override;
        public:
            using Generator::Generator;
    };
}
#endif