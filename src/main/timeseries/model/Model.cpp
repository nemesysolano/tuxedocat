#include "Model.h"
#include <array>
#include <cmath>
#include <limits>
#include <stdexcept>

using namespace std;
namespace timeseries::model {
    LinearModel::LinearModel(size_t size_): Model(), size_(size_), r2_(NAN) {
    }

    ARModel ARModel::create(size_t size_, size_t T_) {
        if (T_ < 2 * size_ + 2) {
            throw invalid_argument("ARModel requires T >= 2 * p + 2");
        }
        return ARModel(size_, T_);
    }

    ARModel::ARModel(size_t size_, size_t T_):
        LinearModel(size_),
        T_(T_),
        expected_returns(T_),
        buffer_(T_, 0.0),
        head_(0),
        count_(0),
        X(T_ - size_, size_ + 1),
        y(T_ - size_),
        XtX_(size_ + 1, size_ + 1),
        Xty_(size_ + 1),
        ldlt_(size_ + 1),
        φ(Eigen::VectorXd::Zero(size_ + 1)),
        residual_(T_ - size_),
        valid_fit_(false) {
        X.col(0).setOnes();
    }

    double ARModel::mean_forecast(size_t horizon) const noexcept {
        if (!is_ready() || horizon == 0 || !isfinite(μ_)) {
            return NAN;
        }
        if (horizon == 1 || size_ == 0) {
            return μ_;
        }

        constexpr size_t MAX_STACK_P = 32;
        if (size_ > MAX_STACK_P) {
            return μ_;
        }

        array<double, MAX_STACK_P> state{};
        for (size_t lag = 0; lag < size_; ++lag) {
            state[lag] = buffered_at(T_ - 1 - lag);
        }

        const double anchor = buffered_at(T_ - 1);
        const double max_dev = max(0.5, isfinite(σ_) ? (20.0 * σ_) : 0.5);
        double sum = 0.0;
        for (size_t step = 0; step < horizon; ++step) {
            double next = φ(0);
            for (size_t lag = 0; lag < size_; ++lag) {
                next += φ(lag + 1) * state[lag];
            }
            if (!isfinite(next) || abs(next - anchor) > max_dev) {
                return μ_;
            }
            sum += next;
            for (size_t lag = size_ - 1; lag > 0; --lag) {
                state[lag] = state[lag - 1];
            }
            state[0] = next;
        }
        return sum / static_cast<double>(horizon);
    }

    /*
    * Populates `this->X` and `this->y` using overlapping 1-bar lagged rows
    * from the fixed-size ring buffer, then solves normal equations in-place via LDLT
    * with zero heap allocations.
    */
    bool ARModel::push(double value) {
        if (!isfinite(value)) {
            valid_fit_ = false;
            μ_ = NAN;
            σ_ = NAN;
            r2_ = NAN;
            return false;
        }

        buffer_[head_] = value;
        head_ = (head_ + 1) % T_;
        if (count_ < T_) {
            ++count_;
            expected_returns = T_ - count_;
            if (count_ < T_) {
                return false;
            }
        }

        expected_returns = 0;
        const size_t n_rows = T_ - size_;
        for (size_t row = 0; row < n_rows; ++row) {
            const size_t t = size_ + row;
            y(row) = buffered_at(t);
            for (size_t lag = 1; lag <= size_; ++lag) {
                X(row, lag) = buffered_at(t - lag);
            }
        }
        XtX_.noalias() = X.transpose() * X;
        Xty_.noalias() = X.transpose() * y;
        ldlt_.compute(XtX_);
        if (ldlt_.info() != Eigen::Success) {
            valid_fit_ = false;
            μ_ = NAN;
            σ_ = NAN;
            r2_ = NAN;
            return false;
        }

        φ = Xty_;
        ldlt_.solveInPlace(φ);
        if (!φ.allFinite()) {
            valid_fit_ = false;
            μ_ = NAN;
            σ_ = NAN;
            r2_ = NAN;
            return false;
        }

        residual_.noalias() = X * φ;
        residual_ = y - residual_;
        const double ss_res = residual_.squaredNorm();
        const double y_mean = y.mean();
        const double ss_tot = (y.array() - y_mean).square().sum();
        const double dof = static_cast<double>(ν());

        // 1-step-ahead conditional expectation E[r_{t+1} | F_t]
        double pred = φ(0);
        for (size_t lag = 1; lag <= size_; ++lag) {
            pred += φ(lag) * buffered_at(T_ - lag);
        }

        μ_ = isfinite(pred) ? pred : NAN;
        σ_ = (isfinite(ss_res) && ss_res >= 0.0 && dof > 0.0) ? sqrt(ss_res / dof) : NAN;
        r2_ = (ss_tot > 0.0 && isfinite(ss_res)) ? (1.0 - ss_res / ss_tot) : NAN;
        valid_fit_ = isfinite(μ_) && isfinite(σ_) && σ_ > 0.0;
        return valid_fit_;
    }
}