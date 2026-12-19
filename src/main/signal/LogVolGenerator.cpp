#include "LogVolGenerator.h"
#include <array>
#include <cmath>

using namespace std;
using namespace data;

namespace strategy {
    optional<double> yang_zhang_vol(span<const Bar> bars, size_t window) noexcept {
        constexpr size_t MAX_STACK_W = 64;
        if (window < 2 || window > MAX_STACK_W || bars.size() < window + 1) {
            return nullopt;
        }

        const size_t start = bars.size() - window;
        array<double, MAX_STACK_W> lo{};
        array<double, MAX_STACK_W> lc{};
        double sum_lo = 0.0;
        double sum_lc = 0.0;
        double sum_rs = 0.0;

        for (size_t i = 0; i < window; ++i) {
            const double prev_c = bars[start + i - 1].close_price();
            const double o = bars[start + i].open_price();
            const double h = bars[start + i].high_price();
            const double l = bars[start + i].low_price();
            const double c = bars[start + i].close_price();
            if (!isfinite(prev_c) || prev_c <= 0.0
                || !isfinite(o) || o <= 0.0
                || !isfinite(h) || h <= 0.0
                || !isfinite(l) || l <= 0.0
                || !isfinite(c) || c <= 0.0) {
                return nullopt;
            }

            const double log_o = log(o / prev_c);
            const double log_c = log(c / o);
            const double u = log(h / o);
            const double d = log(l / o);
            lo[i] = log_o;
            lc[i] = log_c;
            sum_lo += log_o;
            sum_lc += log_c;
            sum_rs += u * (u - log_c) + d * (d - log_c);
        }

        const double w_dbl = static_cast<double>(window);
        const double mean_lo = sum_lo / w_dbl;
        const double mean_lc = sum_lc / w_dbl;
        double var_o = 0.0;
        double var_c = 0.0;
        for (size_t i = 0; i < window; ++i) {
            const double do_i = lo[i] - mean_lo;
            const double dc_i = lc[i] - mean_lc;
            var_o += do_i * do_i;
            var_c += dc_i * dc_i;
        }
        var_o /= static_cast<double>(window - 1);
        var_c /= static_cast<double>(window - 1);
        const double var_rs = sum_rs / w_dbl;

        const double k = 0.34 / (1.34 + static_cast<double>(window + 1) / static_cast<double>(window - 1));
        const double yz_var = var_o + k * var_c + (1.0 - k) * var_rs;
        if (!isfinite(yz_var) || yz_var <= 1e-12) {
            return nullopt;
        }
        return sqrt(yz_var);
    }
}
