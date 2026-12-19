#ifndef __MODEL_H__
#define __MODEL_H__
#include <expected>
#include <concepts>
#include <string>
#include <vector>
#include <Eigen/Dense>

using namespace std;

namespace timeseries::model {
    struct Error{
        const int code;
        const string description;
    };

    /*
    * Base class for `R` return type of `R Model::operator ()(const I & input)` and `R Model::operator ()(const I && input)`.
    */
    class BaseResult {        
    };

    /*
    * Base class for `I` argument of `R Model::operator ()(const I & input)` and `R Model::operator ()(const I && input)` .
    */
    class BaseInput {
    };


    /*
    * Base class for all time series models.
    */
    template<typename I, typename R> requires std::derived_from<I, BaseInput> && std::derived_from<R, BaseResult> class Model {
        protected:
            Model() = default;
            Model(const Model&) = default;
            Model(Model&&) noexcept = default;
            Model& operator=(const Model&) = default;
            Model& operator=(Model&&) noexcept = default;
        public:
            virtual ~Model() = default;

            /*
            * This `call` operator evaluates `input`.
            * parameters:
            *   `input`: A subclass of `BaseInput`.
            * returns:
            *   A copiable/moveable instance of `R` or `Error` if model is not ready for use.
            */
            virtual expected<R, Error> operator ()(const I & input) const = 0;

            /*
            * See `virtual expected<R, Error> operator ()(const I & input) const`.
            */
            inline expected<R, Error> operator ()(const I && input) const {return (*this)(input);}
    };


    /**
     * Argument for `LinearModel` call operator.
     */
    class LinearModelResult: public BaseResult {
        public:
            const double v;
            inline LinearModelResult(double v_): v(v_){}
            const double operator()(double) {return v;}
    };

    class LinearModelInput: public BaseInput{
        public:
            const double v;
            inline LinearModelInput(double v_): v(v_){}
            const double operator()(double) {return v;}
    };

    /**
     * Base class for Autoregressive AR(p) and Moving Average MA(q) and other upcoming linear models.
     */

    class LinearModel: public Model<LinearModelInput, LinearModelResult> {
        protected:
            size_t size_; /* p for AR(p) or q for MA(q) */
            double r2_; /* r squared */
            LinearModel(const LinearModel&) = default;
            LinearModel(LinearModel&&) noexcept = default;
            LinearModel& operator=(const LinearModel&) = default;
            LinearModel& operator=(LinearModel&&) noexcept = default;
        public:
            LinearModel(size_t size_);
            inline size_t size() const { return size_; }
            inline double r2() const { return r2_; }
    };

    /**
     * Autoregressive Model AR(p):
     * $r_t = φ_0 + φ_1 r_{t-1} + \cdots + φ_p r_{t-p} + a_t$
     * where $p$ is `this->size()` (non-negative integer), $a_t$ is the zero-mean
     * white-noise innovation (residual), and $t = p + 1, \cdots, T$.
     *
     * The last $p$ lagged returns $r_{t-i}\ (i = 1, \cdots, p)$ jointly determine
     * the conditional expectation of $r_t$ given past data. Collecting $T$ scalar
     * observations $r_1, \cdots, r_T$ ($T \ge 2p + 1$) forms the multiple linear
     * regression system $y = Xφ + a$ with:
     *  - $X \in ℝ^{(T - p) \times (p + 1)}$: column 0 is $1$ (intercept $φ_0$),
     *    columns $1 \cdots p$ are lagged values $r_{t-1}, \cdots, r_{t-p}$.
     *  - $y \in ℝ^{T - p}$: target observations $r_{p+1}, \cdots, r_T$.
     *  - $φ = (φ_0, φ_1, \cdots, φ_p)^T \in ℝ^{p + 1}$: coefficients estimated via OLS.
     */
    class ARModel: public LinearModel {
        private:
            size_t T_;
            size_t expected_returns;
            vector<double> buffer_;
            size_t head_;
            size_t count_;
            Eigen::MatrixXd X;
            Eigen::VectorXd y;
            Eigen::MatrixXd XtX_;
            Eigen::VectorXd Xty_;
            Eigen::LDLT<Eigen::MatrixXd> ldlt_;
            Eigen::VectorXd φ;
            Eigen::VectorXd residual_;

            inline double buffered_at(size_t idx) const {
                return buffer_[(head_ + idx) % T_];
            }

            ARModel(size_t size_, size_t T_);
        public:
            /**
             * Factory method creating an AR(p) model with pre-allocated OLS storage $(X, y)$.
             * parameters:
             *  size_: Lag order $p$ in the AR(p) model ($X$ has $p + 1$ columns: intercept $φ_0$ + $p$ lags).
             *  T_: Total observations required ($T \ge 2p + 1$), yielding $T - p$ regression rows for $t = p + 1, \cdots, T$.
             * throws:
             *  std::invalid_argument if $T\_ < 2 \cdot size\_ + 1$.
             */
            static ARModel create(size_t size_, size_t T_);

            /**
             * Convenience factory using the minimum determined sample size $T = 2p + 1$
             * ($p + 1$ regression rows for $p + 1$ parameters).
             */
            inline static ARModel create(size_t size_) { return create(size_, 2 * size_ + 1); }

            ARModel(const ARModel&) = default;
            ARModel(ARModel&&) noexcept = default;
            ARModel& operator=(const ARModel&) = default;
            ARModel& operator=(ARModel&&) noexcept = default;

            /**
             * Evaluates the 1-step-ahead conditional expectation
             * $\hat{r}_{t+1} = φ_0 + φ_1 \cdot \text{input.v} + \sum_{i=2}^{p} φ_i r_{t-i+1}$
             * using `input.v` as the latest observation $r_t$ and the most recent $(p - 1)$
             * pushed observations from the rolling buffer (call before `push(r_t)` for causal evaluation).
             */
            virtual expected<LinearModelResult, Error> operator ()(const LinearModelInput & input) const;

            /**
             * Pushes the next return observation $r_t$ into the model.
             * Once $T$ observations have been pushed, populates $(X, y)$ with overlapping
             * 1-bar lagged rows and estimates $φ$ via OLS (sliding the $T$-observation
             * window on subsequent pushes).
             * parameters:
             *  value: Next return observation $r_t$.
             * returns:
             *  `true` once $T$ observations have been collected and $φ$ is fitted; `false` otherwise.
             */
            bool push(double value);

            inline bool is_ready() const { return expected_returns == 0; }
            inline size_t window_size() const { return T_; }
            inline const Eigen::VectorXd & coefficients() const { return φ; }
            
    };

    static_assert(std::copyable<ARModel> && std::movable<ARModel>);
}

#endif