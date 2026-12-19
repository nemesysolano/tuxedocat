#ifndef __MODEL_H__
#define __MODEL_H__
#include <cmath>
#include <concepts>
#include <vector>
#include <Eigen/Dense>

using namespace std;

namespace timeseries::model {
    /**
     * Base class for all streaming time series models (linear conditional mean,
     * conditional heteroscedastic volatility, state-space, etc.).
     */
    class Model {
        protected:
            double σ_;
            double μ_;
            Model(double μ_init = NAN, double σ_init = NAN) : σ_(σ_init), μ_(μ_init) {}
            Model(const Model&) = default;
            Model(Model&&) noexcept = default;
            Model& operator=(const Model&) = default;
            Model& operator=(Model&&) noexcept = default;
        public:
            virtual ~Model() = default;
            virtual bool push(double value) = 0;
            virtual bool is_ready() const = 0;
            virtual int ν() const = 0;
            inline double σ() const { return σ_; }
            inline double μ() const { return μ_; }
    };

    /**
     * Base class for linear time series models such as Autoregressive AR(p).
     */
    class LinearModel: public Model {
        protected:
            size_t size_; /* lag order (e.g. p for AR(p)) */
            double r2_;   /* in-sample coefficient of determination R^2 */
            LinearModel(const LinearModel&) = default;
            LinearModel(LinearModel&&) noexcept = default;
            LinearModel& operator=(const LinearModel&) = default;
            LinearModel& operator=(LinearModel&&) noexcept = default;
        public:
            LinearModel(size_t size_);
            inline size_t size() const { return size_; }
            inline double r2() const { return r2_; }
            virtual double mean_forecast(size_t horizon) const noexcept = 0;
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
            bool valid_fit_;

            inline double buffered_at(size_t idx) const {
                return buffer_[(head_ + idx) % T_];
            }

            ARModel(size_t size_, size_t T_);
        public:
            /**
             * Factory method creating an AR(p) model with pre-allocated OLS storage $(X, y)$.
             * parameters:
             *  size_: Lag order $p$ in the AR(p) model ($X$ has $p + 1$ columns: intercept $φ_0$ + $p$ lags).
             *  T_: Total observations required ($T \ge 2p + 2$), yielding $T - p$ regression rows and
             *      $ν = T - 2p - 1 \ge 1$ residual degrees of freedom.
             * throws:
             *  std::invalid_argument if $T\_ < 2 \cdot size\_ + 2$.
             */
            static ARModel create(size_t size_, size_t T_);

            /**
             * Convenience factory using the minimum unbiased sample size $T = 2p + 2$
             * ($ν = 1$ residual degree of freedom).
             */
            inline static ARModel create(size_t size_) { return create(size_, 2 * size_ + 2); }

            ARModel(const ARModel&) = default;
            ARModel(ARModel&&) noexcept = default;
            ARModel& operator=(const ARModel&) = default;
            ARModel& operator=(ARModel&&) noexcept = default;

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
            bool push(double value) override;

            inline bool is_ready() const override { return expected_returns == 0 && valid_fit_; }
            inline size_t window_size() const { return T_; }
            inline const Eigen::VectorXd & coefficients() const { return φ; }
            int ν() const override { return static_cast<int>(T_ - 2 * size_ - 1); }

            /**
             * Computes the average daily conditional drift $\frac{1}{H}\sum_{k=1}^{H} \hat{r}_{t+k \mid t}$
             * by iterating the fitted AR(p) recursion forward $H$ steps from the current ring buffer.
             * Falls back to 1-step `μ()` if the rolling OLS recursion becomes explosive.
             */
            double mean_forecast(size_t horizon) const noexcept override;
            
    };

    static_assert(std::copyable<ARModel> && std::movable<ARModel>);
}

#endif