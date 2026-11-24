#include "differences.h"
#include <cmath>
#include "data/Bar.h"

using namespace std;
using namespace data;

namespace stats {
    optional<vector<double>> first_order_diff(span<const Bar> series, function<double(const Bar&)> mapper) {
        if (series.size() < 2 || !mapper) {
            return nullopt;
        }

        span<const Bar>::iterator prev = series.begin();
        span<const Bar>::iterator next = prev + 1;
        span<const Bar>::iterator end = series.end();
        vector<double> diffs;
        diffs.reserve(series.size() - 1);

        while(next != end) {
            const Bar & prev_bar = *prev;
            const Bar & next_bar = *next;

            double a = mapper(prev_bar);
            double b = mapper(next_bar);

            diffs.push_back(b-a);
            prev ++;
            next ++;
        }

        return diffs;        
    }

    optional<vector<double>> first_order_diff(span<const double> series) {
        if (series.size() < 2 || !isfinite(series[0])) {
            return nullopt;
        }

        vector<double> diffs;
        diffs.reserve(series.size() - 1);
        for (size_t i = 1; i < series.size(); ++i) {
            if (!isfinite(series[i])) {
                return nullopt;
            }
            diffs.emplace_back(series[i] - series[i - 1]);
        }

        return diffs;
    }

    optional<vector<double>> second_order_diff(span<const double> series) {
        if (series.size() < 3) {
            return nullopt;
        }

        const auto first_diffs = first_order_diff(series);
        if (!first_diffs.has_value()) {
            return nullopt;
        }

        return first_order_diff(*first_diffs);
    }
}
