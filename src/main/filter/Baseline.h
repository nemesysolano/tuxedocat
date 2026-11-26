#ifndef __BYPASS_FILTER_H__
#define __BYPASS_FILTER_H__
#include "Filter.h"

using namespace std;
using namespace events;
using namespace slice;

namespace filter {
    class Baseline: public Filter {
        public:
            using Filter::Filter;
            vector<events::Signal> process_signals(const vector<events::Signal> & signals) override;
    };
}

#endif