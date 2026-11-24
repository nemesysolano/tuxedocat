#ifndef __DIFFERENCES_H__
#define __DIFFERENCES_H__
#include <optional>
#include <span>
#include <vector>
#include <algorithm>
#include <functional>
#include "data/Bar.h"

using namespace std;
using namespace data;
namespace stats {
    optional<vector<double>> first_order_diff(span<const Bar> series, function<double(const Bar&)> mapper);
    optional<vector<double>> first_order_diff(span<const double> series);
    optional<vector<double>> second_order_diff(span<const double> series);

}
#endif