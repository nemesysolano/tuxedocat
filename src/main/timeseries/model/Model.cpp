#include "Model.h"
#include <cmath>
#include <limits>
#include <stdexcept>

using namespace std;
namespace timeseries::model {
    const Error INSUFFICIENT_OBSERVATIONS {
        .code = -1,
        .description = "ARModel is not ready because it has insufficient observations"
    };

    LinearModel::LinearModel(size_t size_): size_(size_), r2_(NAN) {
    }

    ARModel ARModel::create(size_t size_, size_t T_) {
        if (T_ < 2 * size_ + 1) {
            throw invalid_argument("ARModel requires T >= 2 * p + 1");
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
        residual_(T_ - size_) {
        X.col(0).setOnes();
    }

    expected<LinearModelResult, Error> ARModel::operator ()(const LinearModelInput & input) const {
        if (expected_returns > 0) {
            return unexpected(INSUFFICIENT_OBSERVATIONS);
        }
        double prediction = φ(0);
        if (size_ >= 1) {
            prediction += φ(1) * input.v;
            for (size_t lag = 2; lag <= size_; ++lag) {
                prediction += φ(lag) * buffered_at(T_ - (lag - 1));
            }
        }
        return LinearModelResult(prediction);
    }

    /*
    * Populates `this->X` and `this->y` using overlapping 1-bar lagged rows
    * from the fixed-size ring buffer, then solves normal equations in-place via LDLT
    * with zero heap allocations.
    */
    bool ARModel::push(double value) {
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
        φ = Xty_;
        ldlt_.solveInPlace(φ);
        residual_.noalias() = X * φ;
        residual_ = y - residual_;
        const double ss_res = residual_.squaredNorm();
        const double y_mean = y.mean();
        const double ss_tot = (y.array() - y_mean).square().sum();
        r2_ = (ss_tot > 0.0) ? (1.0 - ss_res / ss_tot) : NAN;
        return true;
    }
}