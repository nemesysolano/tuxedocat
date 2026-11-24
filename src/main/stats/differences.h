#ifndef __DIFFERENCES_H__
#define __DIFFERENCES_H__
#include <optional>
#include <span>
#include <string>
#include <vector>

using namespace std;
namespace stats {
    optional<vector<double>> first_order_diff(span<const double> series);
    optional<vector<double>> second_order_diff(span<const double> series);

}
#endif