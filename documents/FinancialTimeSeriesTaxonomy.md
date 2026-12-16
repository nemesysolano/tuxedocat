# Financial Time Series Taxonomy

> **Primary Reference:** Ruey S. Tsay, *Analysis of Financial Time Series*, 3rd Edition, Wiley Series in Probability and Statistics, John Wiley & Sons (2010), ISBN 978-0-470-41435-4.

This document synthesizes the full statistical and econometric **taxonomy of financial time series models, processes, diagnostics, and inference paradigms** presented across all 12 chapters of Tsay (3rd ed.), and concludes with a cross-mapping of unexplored research avenues relevant to **TuxedoCat**.

---

## 1. Classification Axes & Master Taxonomy

Financial time series models in Tsay are organized along **five orthogonal axes**:

| Axis | Taxonomic Split | Primary Chapters |
| :--- | :--- | :--- |
| **1. Time Index ($t$)** | Discrete-regular ($t = 1, 2, \dots$) vs. Discrete-irregular / event-time ($t_i$, durations $Δt_i$) vs. Continuous ($t ∈ [0, ∞)$) | Ch. 2–4, 7–12 / Ch. 5 / Ch. 6 |
| **2. State Space (Values)** | Continuous-valued (log returns, yields, volatility) vs. Discrete-valued (tick changes, trade counts, direction) vs. Latent/Unobserved states (regime $s_t$, volatility $σ_t$, trend $μ_t$) | Ch. 1–4, 6–10 / Ch. 5 / Ch. 3, 4, 11, 12 |
| **3. Dimensionality ($k$)** | Univariate ($r_t ∈ ℝ$) vs. Multivariate ($r_t ∈ ℝ^k$) vs. High-Dimensional / Factor-Reduced ($k ≫ 1$ or $k > T$) | Ch. 1–7 / Ch. 8, 10, 12 / Ch. 9–10 |
| **4. Target Dynamic / Moment** | Conditional Mean $μ_t = E(r_t \mid F_{t-1})$ vs. Conditional Variance / Covariance $σ_t^2, Σ_t$ vs. Tail / Extreme Behavior (Quantiles, Maxima, Exceedances) | Ch. 2, 4, 8, 11 / Ch. 3, 10 / Ch. 7 |
| **5. Inference Paradigm** | Frequentist (OLS/GLS, Conditional & Exact MLE, QML, GMM) vs. State-Space Filtering/Smoothing (Kalman) vs. Bayesian Simulation (MCMC, Gibbs, MH, FFBS) | Ch. 2–10 / Ch. 11 / Ch. 12 |

### 1.1 Four-Way Stochastic Process Matrix (Ch. 6)

| | **Continuous State Space** | **Discrete State Space** |
| :--- | :--- | :--- |
| **Discrete Time** | Daily/monthly returns, yields, realized vol (ARMA, GARCH, TAR, VAR, VECM — Ch. 2–4, 8–11) | Tick-size price changes, trade direction, event counts (Ordered Probit, ADS, PCD — Ch. 5) |
| **Continuous Time** | Diffusions, Brownian motion, GBM, Itô processes (Black–Scholes PDE — Ch. 6) | Counting / jump processes (Poisson arrivals in Jump-Diffusions & 2D POT — Ch. 6, 7) |

### 1.2 Master Taxonomy Tree

```mermaid
flowchart LR
    Root["Financial Time Series Models (Tsay, 3rd Ed.)"]

    Root --> UMean["1. Univariate Conditional Mean (Ch. 2, 4)"]
    Root --> Vol["2. Volatility & Covariance (Ch. 3, 10)"]
    Root --> HF["3. High-Frequency & Microstructure (Ch. 5)"]
    Root --> CT["4. Continuous-Time Processes (Ch. 6)"]
    Root --> EVT["5. Tail Risk, Quantiles & EVT (Ch. 7)"]
    Root --> MV["6. Multivariate Mean & Factors (Ch. 8, 9)"]
    Root --> Inf["7. Latent-State & Bayesian Inference (Ch. 11, 12)"]

    UMean --> ULin["Linear (Ch. 2)"]
    UMean --> UNonlin["Nonlinear in Mean (Ch. 4)"]
    ULin --> UStat["Stationary: WN, AR, MA, ARMA, SARIMA, Reg+ARMA"]
    ULin --> UUnit["Unit-Root / I(d): RW, RW+Drift, ARIMA"]
    ULin --> ULMem["Long-Memory: ARFIMA(p,d,q)"]
    UNonlin --> UParam["Parametric: Bilinear, TAR/SETAR, STAR, Markov Switching, NL-SSM"]
    UNonlin --> UNonp["Nonparametric / Semiparametric: Kernel, Local Linear, FAR, NAAR, MARS, NN"]

    Vol --> UVol["Univariate Volatility (Ch. 3)"]
    Vol --> MVol["Multivariate Covariance (Ch. 10)"]
    UVol --> GARCHFam["Deterministic Recursion: ARCH, GARCH, IGARCH, GARCH-M, EGARCH, TGARCH/GJR, CHARMA, RCA"]
    UVol --> SVFam["Stochastic Volatility: SV, LMSV"]
    UVol --> RangeFam["Nonparametric / Range: Realized Vol, Bi-Power Var, Parkinson, GK, RS, Yang-Zhang"]
    MVol --> DirectM["Direct Matrix: EWMA, DVEC, BEKK"]
    MVol --> CorrM["Correlation / Orthogonal: CCC, TV-Corr, DCC, Cholesky-GARCH, Factor-GARCH, MSV"]

    HF --> HFTick["Discrete Price Changes: Ordered Probit, ADS"]
    HF --> HFDur["Point-Process Durations: EACD, WACD, GACD, TWACD, CARR"]
    HF --> HFPCD["Joint Bivariate: Price-Change & Duration (PCD)"]

    CT --> CTDiff["Continuous Paths: Wiener, Gen. Wiener, Ito Diffusion, GBM"]
    CT --> CTJump["Discontinuous Paths: Merton & Kou Jump-Diffusions"]

    EVT --> EVTRisk["Parametric / Semi: RiskMetrics, GARCH-VaR, Quantile Regression"]
    EVT --> EVTBM["Block Maxima: GEV (Gumbel, Frechet, Weibull), Hill, Pickands"]
    EVT --> EVTPOT["Peaks-Over-Thresholds: GPD, 2D Homog./Inhomog. Poisson, Extremal Index"]

    MV --> MVec["Vector Dynamics (Ch. 8): VAR, VMA, VARMA, VECM/Cointegration, Threshold Coint., Pairs"]
    MV --> MFac["Dimension Reduction (Ch. 9): Macro Factors, BARRA, Fama-French, PCA, Latent FA, APCA"]

    Inf --> SSM["Linear Gaussian State-Space (Ch. 11): Kalman Filter, Smoothers, STSM, TVP-CAPM"]
    Inf --> MCMC["Bayesian MCMC (Ch. 12): Gibbs, MH, Griddy Gibbs, FFBS, Data Augmentation"]
```

---

## 2. Foundations: Return Definitions & Marginal Distributions (Ch. 1)

### 2.1 Return Taxonomy

| Return Type | Definition | Aggregation & Key Property |
| :--- | :--- | :--- |
| **Simple Net Return** | $R_t = \frac{P_t - P_{t-1}}{P_{t-1}}$ | Linear across assets in a portfolio: $R_{p,t} = \sum_{i=1}^k w_i R_{it}$; multiplicative over time: $1 + R_t[k] = \prod_{j=0}^{k-1}(1 + R_{t-j})$. |
| **Continuously Compounded (Log) Return** | $r_t = \ln\left(\frac{P_t}{P_{t-1}}\right) = p_t - p_{t-1}$ | Additive over time: $r_t[k] = \sum_{j=0}^{k-1} r_{t-j}$; approximately linear across assets for short horizons. |
| **Dividend-Adjusted Return** | $R_t = \frac{P_t + D_t}{P_{t-1}} - 1$, $r_t = \ln(P_t + D_t) - \ln(P_{t-1})$ | Required for total-return equity evaluation. |
| **Excess Return** | $Z_t = R_t - R_{0t}$ (or $z_t = r_t - r_{0t}$) | Risk premium over reference/risk-free rate $R_{0t}$ (e.g., 3M T-bill). |

### 2.2 Stylized Empirical Facts
1. Daily equity returns have near-zero mean, strong **leptokurtosis** (excess kurtosis $K - 3 > 0$: sharper peak and heavier tails than Gaussian), and negative skewness on market indices.
2. Market indices exhibit lower daily volatility than individual constituents (diversification).
3. Returns are weakly or un-correlated linearly, yet strongly **serially dependent** in higher moments ($r_t^2$, $|r_t|$): **volatility clustering** and **extreme-event clustering**.
4. Interest rates and bond yields display maturity-dependent levels/volatilities, near-unit-root persistence, and positive excess kurtosis.

### 2.3 Marginal Return Distribution Taxonomy

| Distribution Family | Mathematical Form / Mechanism | Strengths | Limitations |
| :--- | :--- | :--- | :--- |
| **Normal (Gaussian)** | $R_t \sim N(μ, σ^2)$ | Analytically tractable; closed under portfolio weighted sums. | Violates lower bound $R_t \ge -1$; not closed under multiperiod compounding; misses fat tails. |
| **Lognormal** | $r_t = \ln(1 + R_t) \sim N(μ, σ^2)$ | Respects $1 + R_t > 0$; closed under multiperiod compounding. | Portfolio sum of lognormals is not lognormal; still misses excess kurtosis. |
| **Stable ($α$-Stable / Cauchy)** | Characteristic exponent $α ∈ (0, 2]$ | Closed under addition; naturally heavy-tailed. | Infinite variance for all $α < 2$; difficult estimation and unbounded risk moments. |
| **Scale / Finite Mixture of Normals** | $r_t \sim (1 - X)N(μ, σ_1^2) + X N(μ, σ_2^2)$ or $σ_t^2 \sim \text{Inv-Gamma} \Rightarrow \text{Student-}t$ | Finite higher moments; captures leptokurtosis and regime-like variance shifts. | Requires regime or latent-scale inference; marginal mixture alone ignores temporal clustering. |

---

## 3. Univariate Conditional Mean Models (Ch. 2 & Ch. 4)

A general univariate series is decomposed around its conditional expectation and conditional standard deviation given information set $F_{t-1}$:

$$
r_t = μ_t + a_t = g(F_{t-1}) + \sqrt{h(F_{t-1})}\,ε_t, \qquad E(ε_t \mid F_{t-1}) = 0,\quad \text{Var}(ε_t \mid F_{t-1}) = 1.
$$

- **Linear in mean:** $g(F_{t-1})$ is a linear combination of past observations and shocks (Ch. 2).
- **Nonlinear in mean:** $g(F_{t-1})$ is nonlinear in past values/shocks or driven by latent regimes (Ch. 4).

### 3.1 Linear Univariate Models (Ch. 2)

Every weakly stationary linear series admits a Wold / $\text{MA}(∞)$ representation $r_t = μ + \sum_{i=0}^{∞} ψ_i a_{t-i}$ ($ψ_0 = 1$, $\sum ψ_i^2 < ∞$).

| Subfamily | Model | Canonical Equation | Stationarity / Memory & Key Properties |
| :--- | :--- | :--- | :--- |
| **Baseline** | **White Noise (WN)** | $r_t = a_t,\; \text{iid }(0, σ_a^2)$ | Zero ACF at all lags $ℓ > 0$; Gaussian WN when $a_t \sim N(0, σ_a^2)$. |
| **Stationary Short-Memory** | **$\text{AR}(p)$** | $r_t = φ_0 + \sum_{i=1}^p φ_i r_{t-i} + a_t$ | Stationary iff all roots of $1 - \sum φ_i B^i = 0$ lie outside unit circle. PACF cuts off at lag $p$. Complex conjugate roots induce stochastic cycles of period $k = 2π / \arccos(φ_1 / (2\sqrt{-φ_2}))$. $\text{AR}(1)$ half-life: $ℓ = \ln(0.5)/\ln(|φ_1|)$. |
| **Stationary Short-Memory** | **$\text{MA}(q)$** | $r_t = c_0 + a_t - \sum_{i=1}^q θ_i a_{t-i}$ | Always weakly stationary; finite memory (ACF cuts off after lag $q$; forecasts revert to $c_0$ for horizon $ℓ > q$). Invertible iff zeros of $θ(B)$ lie outside unit circle. |
| **Stationary Short-Memory** | **$\text{ARMA}(p, q)$** | $φ(B)r_t = φ_0 + θ(B)a_t$ | Parsimonious blend of AR and MA. Three equivalent views: compact $\text{ARMA}$, $\text{AR}(∞)$ ($π$-weights), and $\text{MA}(∞)$ ($ψ$-weights / impulse response). Identified via **EACF** vertex at $(p, q)$. |
| **Unit-Root Nonstationary** | **Random Walk (RW)** | $p_t = p_{t-1} + a_t$ | $I(1)$ process; shocks are permanent ($ψ_i = 1$); forecast variance $ℓ σ_a^2 \to ∞$. |
| **Unit-Root Nonstationary** | **RW with Drift** | $p_t = μ + p_{t-1} + a_t$ | Stochastic trend + deterministic slope $t μ$; variance grows linearly as $t σ_a^2$. |
| **Deterministic Trend** | **Trend-Stationary** | $p_t = β_0 + β_1 t + r_t$ | Stationary fluctuations $r_t$ around deterministic trend; bounded variance $\text{Var}(r_t)$ (contrast with RW+drift). |
| **Unit-Root Nonstationary** | **$\text{ARIMA}(p, d, q)$** | $φ(B)(1 - B)^d r_t = φ_0 + θ(B)a_t$ | Differencing $d$ times removes stochastic unit roots; tested via **DF / ADF**. |
| **Seasonal** | **Multiplicative $\text{SARIMA}$ / Airline Model** | $(1 - B)(1 - B^s)x_t = (1 - θB)(1 - ΘB^s)a_t$ | Captures regular + seasonal stochastic persistence (e.g., quarterly EPS); deterministic calendar/January/weekday dummies correspond to the $Θ = 1$ boundary. |
| **Exogenous** | **Regression with TS Errors** | $y_t = x_t'β + e_t,\; φ(B)e_t = θ(B)a_t$ | Joint MLE (or Cochrane–Orcutt); first-difference if residuals contain a unit root; **White HC** & **Newey–West HAC** covariance estimators for robust inference. |
| **Long-Memory** | **$\text{ARFIMA}(p, d, q)$** | $φ(B)(1 - B)^d x_t = θ(B)a_t,\; -0.5 < d < 0.5$ | Fractional differencing produces hyperbolic/polynomial ACF decay $ρ_k \sim k^{2d-1}$ and spectral density $f(ω) \sim ω^{-2d} \to ∞$ as $ω \to 0$. Empirically ubiquitous in $|r_t|$ and volatility. |

### 3.2 Nonlinear-in-Mean Univariate Models (Ch. 4)

| Branch | Model | Formulation | Distinctive Financial Behavior |
| :--- | :--- | :--- | :--- |
| **Parametric** | **Bilinear** (Granger–Andersen) | $x_t = c + \sum φ_i x_{t-i} - \sum θ_j a_{t-j} + \sum\sum β_{ij} x_{t-i} a_{t-j} + a_t$ | 2nd-order Volterra/Taylor expansion around linear ARMA; captures sudden bursty excursions. |
| **Parametric** | **Threshold AR ($\text{TAR} / \text{SETAR}$ / Open-Loop TAR)** (Tong; Tsay) | $x_t = φ_0^{(j)} + \sum_{i=1}^p φ_i^{(j)} x_{t-i} + σ^{(j)} ε_t$ for $γ_{j-1} \le z_{t-d} < γ_j$ | Piecewise linear dynamics partitioned in **threshold space** (self-exciting $z = x$ or exogenous $z$). Captures asymmetric rise/fall, time-irreversibility, and limit cycles. |
| **Parametric** | **Smooth Transition AR ($\text{LSTAR} / \text{ESTAR}$)** (Chan–Tong; Teräsvirta) | $x_t = φ_1' X_{t-1} + F\left(\frac{x_{t-d} - Δ}{s}\right) φ_2' X_{t-1} + a_t$ | Replaces hard step indicator in TAR with smooth logistic/exponential transition $F(·) ∈ [0,1]$. |
| **Parametric** | **Markov Switching AR ($\text{MSA}$)** (Hamilton 1989) | Regime $s_t ∈ \{1,\dots,k\}$ evolves as latent Markov chain $P(s_t = j \mid s_{t-1} = i) = p_{ij}$ | Stochastic regime shifts (bull/bear, expansion/contraction); expected regime duration $1/(1-p_{ii})$; extendable to time-varying logistic/probit transitions (McCulloch–Tsay). |
| **Parametric** | **Nonlinear State-Space** (Kitagawa; Carlin–Polson–Stoffer) | $S_t = f_t(S_{t-1}) + u_t,\quad x_t = g_t(S_t) + v_t$ | Fully general latent-state dynamics; solved via numerical integration or MCMC/particle filters. |
| **Nonparametric** | **Kernel Regression (Nadaraya–Watson)** | $\hat{m}(x) = \frac{\sum K_h(x - x_t) y_t}{\sum K_h(x - x_t)}$ | Distribution-free smoothing (Gaussian or Epanechnikov kernel); bandwidth $h$ chosen via plug-in MISE or leave-one-out CV. |
| **Nonparametric** | **Local Linear / LOWESS** (Fan; Cleveland) | Locally weighted linear regression around $x$ | Eliminates boundary bias of Nadaraya–Watson; used to estimate nonlinear diffusion drift $μ(x)$ and vol $σ(x)$. |
| **Semiparametric** | **Functional Coefficient AR ($\text{FAR}$)** (Chen–Tsay) | $x_t = \sum_{i=1}^p f_i(X_{t-1}) x_{t-i} + a_t$ | Unifies TAR and STAR by letting AR coefficients vary smoothly as functions of past state. |
| **Semiparametric** | **Nonlinear Additive AR ($\text{NAAR}$)** (Chen–Tsay) | $x_t = f_0(t) + \sum_{i=1}^p f_i(x_{t-i}) + a_t$ | Avoids curse of dimensionality via 1D additive backfitting. |
| **Semiparametric** | **$\text{MARS}$** (Lewis–Stevens) | Adaptive hinge-spline basis functions | Automatic variable & interaction selection in moderate dimensions. |
| **Semiparametric** | **Feed-Forward Neural Networks ($\text{MLP}$ / Skip-Layer)** | $y = f_o\left(α_0 + \sum_i α_i x_i + \sum_j w_j f_j(α_{0j} + \sum_i w_{ij} x_i)\right)$ | Universal function approximator; Tsay emphasizes severe estimation-variance / overfitting risk on low-SNR financial returns without strict out-of-sample CV. |

> **Multistep Forecasting Note (Ch. 4):** Unlike linear models, closed-form multistep expectations for nonlinear models rarely exist because $E[g(x_{T+1})] \neq g(E[x_{T+1}])$. Tsay recommends **parametric Monte Carlo / bootstrap simulation** ($M \approx 3000$ paths) evaluated across three dimensions: **Directional** ($2 \times 2$ contingency $χ^2$), **Magnitude** (MSE, MAD, MAPE), and **Distributional** (Probability Integral Transform / Kolmogorov–Smirnov uniformity).

---

## 4. Conditional Volatility & Covariance Models (Ch. 3 & Ch. 10)

### 4.1 Univariate Volatility Taxonomy (Ch. 3)

Volatility is latent, clusters persistently, evolves mostly continuously, stays bounded/stationary over long horizons, and reacts asymmetrically to negative vs. positive shocks (**leverage effect**). Tsay divides univariate volatility into **three branches**:

#### A. Exact / Deterministic Variance Recursions (GARCH & Random-Coefficient Family)

Conditional innovations $ε_t$ may be Gaussian $N(0,1)$, standardized Student-$t$ ($ν > 2$), skew-Student-$t$, Generalized Error Distribution (**GED**; Gaussian at $ν=2$, heavy-tailed for $ν<2$), or skew-GED.

| Model | Variance / Dynamics Equation | Key Properties & Limitations |
| :--- | :--- | :--- |
| **$\text{ARCH}(m)$** (Engle 1982) | $σ_t^2 = α_0 + \sum_{i=1}^m α_i a_{t-i}^2$ | Generates excess kurtosis ($3(1-α_1^2)/(1-3α_1^2)$ for $\text{ARCH}(1)$, needing $α_1^2 < 1/3$); symmetric to $\pm$ shocks; requires high lag $m$ for persistence. |
| **$\text{GARCH}(m, s)$** (Bollerslev 1986) | $σ_t^2 = α_0 + \sum_{i=1}^m α_i a_{t-i}^2 + \sum_{j=1}^s β_j σ_{t-j}^2$ | Parsimonious persistence ($\sum(α_i + β_i) < 1$ for weak stationarity); equivalent to an $\text{ARMA}$ process for $a_t^2$ with noise $η_t = a_t^2 - σ_t^2$. Still symmetric. |
| **$\text{IGARCH}(1, 1)$** (Nelson 1990) | $σ_t^2 = α_0 + β_1 σ_{t-1}^2 + (1 - β_1) a_{t-1}^2$ | Unit-root variance persistence ($α_1 + β_1 = 1$). Special case $α_0 = 0$ is **EWMA / RiskMetrics**. |
| **$\text{GARCH-M}$** (GARCH-in-Mean) | $r_t = μ + c\,g(σ_t) + a_t,\; g(σ_t) ∈ \{σ_t^2, σ_t, \ln(σ_t^2)\}$ | Embeds time-varying risk-return premium into conditional mean (induces serial correlation in $r_t$). |
| **$\text{EGARCH}(m, s)$** (Nelson 1991) | $\ln(σ_t^2) = α_0 + \frac{1 + β_1 B + \dots}{1 - α_1 B - \dots} g(ε_{t-1})$, $g(ε_t) = θ ε_t + γ[|ε_t| - E(|ε_t|)]$ | Models $\ln(σ_t^2)$ (no positivity constraints); captures **leverage effect** when $θ < 0$. |
| **$\text{TGARCH} / \text{GJR-GARCH}$** (Glosten–Jagannathan–Runkle; Zakoian) | $σ_t^2 = α_0 + \sum (α_i + γ_i N_{t-i}) a_{t-i}^2 + \sum β_j σ_{t-j}^2,\; N_{t-i} = \mathbf{1}\{a_{t-i} < 0\}$ | Simple piecewise-threshold leverage asymmetry ($γ_i > 0$ amplifies negative shocks). |
| **$\text{CHARMA}(m)$** (Tsay 1987) | $a_t = \sum_{i=1}^m δ_{it} a_{t-i} + η_t,\; δ_t \sim (0, Ω) \implies σ_t^2 = σ_η^2 + a_{t-1}' Ω a_{t-1}$ | Guarantees positivity automatically; allows lag cross-products ($a_{t-1} a_{t-2}$) and exogenous covariates. |
| **$\text{RCA}(p)$** (Nicholls–Quinn 1982) | $r_t = φ_0 + \sum (φ_i + δ_{it}) r_{t-i} + a_t$ | Conditional variance is quadratic in observed lagged returns $r_{t-i}$ rather than innovations $a_{t-i}$. |

#### B. Stochastic Volatility (Two-Shock Latent Volatility)

| Model | Specification | Properties & Estimation |
| :--- | :--- | :--- |
| **Stochastic Volatility ($\text{SV}$)** | $a_t = σ_t ε_t,\quad (1 - \sum α_i B^i)\ln(σ_t^2) = α_0 + v_t$ | Independent return shock $ε_t$ and volatility shock $v_t$ (or correlated $ρ$ for leverage); higher flexibility than GARCH; estimated via QML/Kalman filter or Bayesian MCMC (Ch. 12). |
| **Long-Memory SV ($\text{LMSV}$)** | $σ_t = σ \exp(u_t/2),\quad (1 - B)^d u_t = η_t,\; 0 < d < 0.5$ | Captures hyperbolic decay in volatility autocorrelation (Tsay reports median $d \approx 0.38$ across S&P 500 stocks, with common sector long-memory components). |

#### C. Nonparametric Realized & Daily OHLC Range-Based Volatility Estimators (Sec. 3.15)

| Estimator | Formula / Basis | Efficiency & Tradeoffs |
| :--- | :--- | :--- |
| **Realized Volatility ($\text{RV}$)** (Andersen–Bollerslev–Diebold–Labys) | $\text{RV}_t = \sum_{i=1}^n r_{t,i}^2$ (intraday returns, typically 4–15 min) | Model-free ex-post variance proxy; sampling interval balances precision vs. microstructure noise; $\ln(\text{RV}_t)$ behaves like $\text{ARIMA}(0,1,q)$. |
| **Bi-Power Variation** (Barndorff-Nielsen–Shephard) | $\text{BV}_t = \frac{π}{2}\sum_{i=2}^n |r_{t,i}||r_{t,i-1}|$ | Robust to jumps; $\text{RV}_t - \text{BV}_t$ isolates discrete jump variance from continuous diffusive variance. |
| **Parkinson (1980)** | $\hat{σ}_P^2 = \frac{1}{4 n \ln 2}\sum_{i=1}^n (\ln H_i - \ln L_i)^2$ | $5.2\times$ more efficient than close-to-close variance; assumes zero drift and no overnight gaps. |
| **Garman–Klass (1980)** | Uses $(O_i, H_i, L_i, C_i)$ ($\hat{σ}_1 \dots \hat{σ}_6$): e.g. $\frac{1}{2}(h_i - l_i)^2 - (2\ln 2 - 1)c_i^2$ | Up to $8.4\times$ efficiency over close-to-close; assumes zero drift and continuous trading. |
| **Rogers–Satchell (1991)** | $\hat{σ}_{\text{rs}}^2 = \frac{1}{n}\sum [u_i(u_i - c_i) + d_i(d_i - c_i)]$ ($u=\ln H/O$, $d=\ln L/O$, $c=\ln C/O$) | **Drift-independent** (handles trending stocks); still ignores overnight open-to-prev-close jumps. |
| **Yang–Zhang (2000)** | $\hat{σ}_{\text{yz}}^2 = \hat{σ}_o^2 + k\hat{σ}_c^2 + (1 - k)\hat{σ}_{\text{rs}}^2$ | Minimum-variance estimator that handles **both nonzero drift and overnight jumps** — gold standard for daily OHLC equities. |

---

### 4.2 Multivariate Volatility / Conditional Covariance Taxonomy (Ch. 10)

Modeling $Σ_t = \text{Cov}(a_t \mid F_{t-1}) ∈ ℝ^{k \times k}$ faces two obstacles: $k(k+1)/2$ dynamic series and **positive-definiteness (PD)** at every $t$.

| Family | Model | Parameterization | PD Guarantee / Dimensionality / Notes |
| :--- | :--- | :--- | :--- |
| **Exponential Smoothing** | **Multivariate EWMA** | $\hat{Σ}_t = (1 - λ) a_{t-1} a'_{t-1} + λ \hat{Σ}_{t-1}$ | Guaranteed PD if $Σ_0 \succ 0$; single scalar $λ$ across all assets (RiskMetrics). |
| **Direct Matrix GARCH** | **Diagonal VEC ($\text{DVEC}$)** (Bollerslev–Engle–Wooldridge) | $Σ_t = A_0 + \sum A_i \odot (a_{t-i}a'_{t-i}) + \sum B_j \odot Σ_{t-j}$ | Simple elementwise recursion; no cross-asset spillovers; PD not guaranteed without extra constraints. |
| **Direct Matrix GARCH** | **$\text{BEKK}(m, s)$** (Engle–Kroner) | $Σ_t = A A' + \sum A_i (a_{t-i}a'_{t-i}) A'_i + \sum B_j Σ_{t-j} B'_j$ | Automatically PD and captures volatility spillovers, but $k^2(m+s) + k(k+1)/2$ parameters become intractable for large $k$. |
| **Correlation Decomposition** ($Σ_t = D_t ρ_t D_t$) | **$\text{CCC-GARCH}$** (Bollerslev 1990) | Constant $ρ$, univariate/vector GARCH for $D_t = \text{diag}(σ_{ii,t})$ | PD guaranteed if $ρ \succ 0$ and $σ_{ii,t} > 0$; testable via **Tse (2000) LM test** (often rejected in crises). |
| **Correlation Decomposition** | **Bivariate Time-Varying Corr** | Fisher-$z$ $q_t = \ln\frac{1+ρ_t}{1-ρ_t}$ driven by GARCH(1,1) | Flexible 2-asset correlation tracking; hard to generalize directly to $k > 2$. |
| **Correlation Decomposition** | **$\text{DCC-GARCH}$** (Tse–Tsui 2002; Engle 2002; Tsay 2006) | Engle: $Q_t = (1-θ_1-θ_2)\bar{Q} + θ_1 ε_{t-1}ε'_{t-1} + θ_2 Q_{t-1}$, $ρ_t = J_t Q_t J_t$ | Scalable 2-step estimation; Tsay (2006) adds **multivariate Student-$t$** tails and **asymmetric leverage** $L_{t-1}^2$. |
| **Orthogonal Factorization** | **Cholesky-GARCH** (Pourahmadi 1999; Tsay Ch. 10.5) | $Σ_t = L_t G_t L'_t$, $b_t = L_t^{-1} a_t$, $\text{Cov}(b_t) = G_t = \text{diag}(g_{ii,t})$ | **Unconstrained PD** ($g_{ii,t} > 0$ only), diagonal log-likelihood (no matrix inversion), naturally yields time-varying correlations & sequential high-$k$ estimation; depends on asset ordering. |
| **Dimension Reduction** | **Factor-Volatility (PCA-GARCH)** | Fit univariate GARCH to top $m$ PCs of $a_t$; map back to $Σ_t$ | Scales cleanly to large equity universes ($k \gg 10$). |
| **Latent Covariance** | **Multivariate SV ($\text{MSV}$)** (Ch. 12) | Cholesky factors $q_{ij,t}$ and log-variances $\ln(g_{ii,t})$ follow latent AR/RW | Estimated via MCMC/FFBS; avoids spurious GARCH spikes and captures smooth stochastic correlation drift. |

---

## 5. High-Frequency Data & Market Microstructure Models (Ch. 5)

Transaction-level (tick) data violate standard discrete-regular assumptions through four phenomena: **unequally spaced trade times** (durations $Δt_i$, including zero durations), **discrete tick-size price grids** (massive point mass at $ΔP_i = 0$), **strong intraday diurnal U-shape** (e.g., period 78 in 5-min bars), and **microstructure distortions**:

- **Nonsynchronous Trading** (Lo–MacKinlay 1990): Random no-trade probability $π$ induces spurious lag-1 cross-correlation between liquid/illiquid stocks, positive lag-1 portfolio autocorrelation, and negative single-stock autocorrelation $\text{Cov}(r_t^o, r_{t-j}^o) = -μ^2 π^j$.
- **Bid–Ask Bounce** (Roll 1984): Observed price $P_t = P_t^* + I_t(S/2)$ induces an artificial $\text{MA}(1)$ negative lag-1 autocorrelation $ρ_1(ΔP_t) = -0.5$ (or $-S^2/[4(S^2/2 + σ^2)]$ when $P_t^*$ is a random walk).

### 5.1 High-Frequency Model Taxonomy

| Category | Model | Structure | Key Features |
| :--- | :--- | :--- | :--- |
| **Discrete Price Change** | **Ordered Probit** (Hausman–Lo–MacKinlay 1992) | Latent $y_i^* = x_i β + ε_i$, $\text{Var}(ε_i) = g(w_i)$, mapped via thresholds $α_j$ to discrete ticks $s_1,\dots,s_k$ | Links trade size, spread, and duration covariates directly to tick-change probabilities. |
| **Discrete Price Change** | **ADS Decomposition** (Rydberg–Shephard 2003; McCulloch–Tsay) | $y_i = A_i D_i S_i$: Activity $A_i ∈ \{0,1\}$ (logit), Direction $D_i ∈ \{-1, +1\} \mid A_i=1$ (logit), Size $S_i = 1 + \text{Geom}(λ_{u/d,i})$ | Decouples zero-change spike, directional pressure, and asymmetric up/down tick magnitudes. |
| **Point-Process Duration** | **$\text{ACD}(r, s)$** (Engle–Russell 1998) | Diurnally adjusted $x_i = Δt_i / f(t_i) = ψ_i ε_i$, $ψ_i = ω + \sum γ_j x_{i-j} + \sum ω_j ψ_{i-j}$ | GARCH analogue for positive inter-trade durations. Subtypes by innovation $ε_i$ & hazard $h(x)$: **EACD** (Exponential, flat hazard), **WACD** (Weibull, monotone hazard), **GACD** (Generalized Gamma, U / inverted-U hazard). |
| **Nonlinear Duration / Range** | **$\text{T-ACD} / \text{TWACD}$ & $\text{CARR}$** | Threshold-switching ACD across heavy vs. thin trading regimes; ACD applied to daily log price range + **Box–Tiao Intervention Analysis** | Captures structural regime breaks (e.g., 2001 decimalization impact on daily range). |
| **Joint Bivariate** | **Price-Change & Duration ($\text{PCD}$)** (McCulloch–Tsay 2000) | Chained conditional models on price-change events $(Δt_i, N_i, D_i, S_i)$: log-AR for $Δt_i$, hurdle-logit + geometric for no-change count $N_i$, sign-normal for $D_i$, shifted Poisson for $S_i$ | Jointly models trading intensity and price impact in event time. |

---

## 6. Continuous-Time Stochastic Processes & Diffusions (Ch. 6)

Continuous-time models describe asset dynamics over infinitesimal increments $dt$ via **Itô stochastic calculus** (where $(dw_t)^2 = dt$):

| Process | Stochastic Differential Equation (SDE) | Solution / Properties & Applications |
| :--- | :--- | :--- |
| **Standard Wiener / Brownian Motion** | $Δw_t = ε\sqrt{Δt},\; ε \sim N(0,1)$ | Continuous, nowhere-differentiable paths; stationary independent increments $w_t - w_0 \sim N(0, t)$. |
| **Generalized Wiener Process** | $dx_t = μ\,dt + σ\,dw_t$ | Constant drift $μ$ and diffusion $σ$. |
| **Itô Process / Diffusion** | $dx_t = μ(x_t, t)\,dt + σ(x_t, t)\,dw_t$ | State- and time-dependent drift/vol; generalizes to $k$-dim correlated Brownian motions ($ρ_{ij}$). |
| **Geometric Brownian Motion (GBM)** | $dP_t = μ P_t\,dt + σ P_t\,dw_t$ | Via **Itô's Lemma**: $d\ln P_t = (μ - σ^2/2)dt + σ dw_t$; $P_t$ is lognormal; foundation of the **Black–Scholes PDE**, delta hedging, and risk-neutral pricing. |
| **Jump Diffusion** (Merton 1976; **Kou 2002**) | $\frac{dP_t}{P_t} = μ\,dt + σ\,dw_t + d\left[\sum_{i=1}^{n_t}(J_i - 1)\right]$ | Compound Poisson arrivals $n_t \sim \text{Poisson}(λt)$ + jump sizes $J_i$ (lognormal in Merton; **double-exponential / Laplacian** in Kou). Reproduces leptokurtosis, skew, and option volatility smile; incomplete market. |

**Discrete-Data Estimation of Continuous-Time Diffusions (Sec. 6.10):** Quasi-MLE (Kessler), GMM (Conley–Hansen–Luttmer–Scheinkman), Nonparametric transition density / local linear (Aït-Sahalia), Efficient Method of Moments / EMM (Gallant–Tauchen), and Bayesian MCMC data augmentation of missing sub-intervals (Eraker; Elerian–Chib–Shephard).

---

## 7. Tail Risk, Quantiles & Extreme Value Theory (Ch. 7)

### 7.1 Risk Measure Taxonomy
- **Value at Risk ($\text{VaR}_p$):** Upper $p$-quantile of loss over horizon $ℓ$. Simple, widely regulated, but **not coherent** (violates sub-additivity) and blind to severity beyond the threshold.
- **Expected Shortfall ($\text{ES}_q$ / CVaR):** $E(L \mid L > \text{VaR}_q)$. Coherent risk measure capturing tail severity.
- **Return Level ($L_{n,g}$):** Loss threshold exceeded on average once every $g$ blocks of length $n$.

### 7.2 Taxonomy of Tail & VaR Approaches

| Family | Method / Model | Mathematical Basis | Strengths & Weaknesses |
| :--- | :--- | :--- | :--- |
| **Exponential Smoothing** | **RiskMetrics** | Driftless $\text{IGARCH}(1,1)$ ($α \approx 0.94$) + Gaussian; $\text{VaR}(k) = \sqrt{k}\,\text{VaR}(1)$ | Fast, zero-friction; $\sqrt{k}$ scaling breaks if $μ \neq 0$, mean-reversion exists, or tails are non-Gaussian. |
| **Econometric Volatility** | **ARMA + GARCH-VaR** | Conditional mean via $\text{MA}(∞)$ $ψ$-weights + GARCH recursion + $t$/GED quantiles | Adapts quickly to volatility regimes; still assumes one parametric innovation shape across center and tail. |
| **Nonparametric Quantiles** | **Empirical Order Stats** | Sample quantile $r_{(ℓ)}$ | Distribution-free; cannot extrapolate beyond historical worst loss; noisy in deep tails. |
| **Conditional Quantiles** | **Quantile Regression** (Koenker–Bassett 1978) | Minimize asymmetric pinball loss $\sum w_p(y_t - x_t'β)$ | Models conditional quantile $\hat{q}_p \mid F_{t-1}$ directly without assuming a global distribution. |
| **Traditional EVT (Block Maxima)** | **Generalized Extreme Value ($\text{GEV}$)** | $F_*(x) = \exp[-(1 + ξ x)^{-1/ξ}]$; tail index $α = 1/ξ$. Three domains: **Type I Gumbel** ($ξ = 0$, thin/exp), **Type II Fréchet** ($ξ > 0$, power-law/fat — equities), **Type III Weibull** ($ξ < 0$, finite upper bound). | Asymptotically rigorous for extreme tails; yields **$α$-root-of-time rule** $\text{VaR}(ℓ) = ℓ^ξ \text{VaR}(1)$. Estimated via block MLE, or nonparametric **Hill** (Fréchet) & **Pickands** estimators. Wastes non-max extreme data within blocks. |
| **Modern EVT (Peaks Over Thresholds)** | **Generalized Pareto ($\text{GPD}$)** | Exceedances $r - η \mid r > η \sim G_{ξ, ψ(η)}$; threshold $η$ chosen via linear **Mean Excess Plot** $e_T(η)$ | Uses **all** exceedances above $η$; closed-form formulas for both $\text{VaR}$ and **Expected Shortfall**. |
| **Dynamic Point-Process EVT** | **2D Poisson Process** (Smith 1989; Tsay 1999) | Joint intensity of exceedance times & sizes $(t_i, r_{t_i})$: **Homogeneous** (constant $ξ, α, β$) vs. **Inhomogeneous** ($ξ_t, \ln α_t, β_t$ driven by GARCH vol, recent exceedance count, calendar/macro covariates) | Unifies volatility clustering with fat-tailed EVT; directly models time-varying crash probability and severity. |
| **Dependent Extremes** | **Extremal Index ($θ ∈ (0, 1]$)** (Leadbetter) | $F_*(x) = \tilde{F}_*^θ(x)$; mean cluster size $= 1/θ$ (estimated via **Blocks** or **Runs** method) | Corrects stationary-series $\text{VaR}$ for **clustered crashes** (consecutive extreme days) via $-n θ \ln(1-p)$. |

---

## 8. Multivariate Mean, Cointegration & Factor Models (Ch. 8 & Ch. 9)

### 8.1 Multivariate Vector Dynamics (Ch. 8)

For a $k$-dimensional series $r_t ∈ ℝ^k$, lag-$ℓ$ Cross-Correlation Matrices (**CCM**, $ρ_ℓ = ρ'_{-ℓ}$, asymmetric for $ℓ > 0$) identify four dynamic coupling patterns: **uncoupled**, **concurrent only**, **unidirectional lead-lag** (Granger causality), and **bidirectional feedback**.

| Model | Equation | Key Properties & Financial Applications |
| :--- | :--- | :--- |
| **$\text{VAR}(p)$ (Reduced & Structural)** | $r_t = φ_0 + \sum_{i=1}^p Φ_i r_{t-i} + a_t$; Structural via Cholesky $Σ = L G L'$ | Stationary iff all companion-matrix eigenvalues $< 1$ in modulus. Order via sequential LR $M(i)$, AIC, BIC, HQ. Orthogonalized **Impulse Response Functions** $Ψ_i^* = Ψ_i L$ (ordering-sensitive). |
| **$\text{VMA}(q)$** | $r_t = θ_0 + Θ(B) a_t$ | Finite cross-correlation cutoff at lag $q$; exact MLE critical when series are overdifferenced. |
| **$\text{VARMA}(p, q)$** | $Φ(B) r_t = φ_0 + Θ(B) a_t$ | Parsimonious, but suffers from **identifiability** issues (requires canonical/structural specification: Tiao–Tsay 1989). Marginal components can be up to $\text{ARMA}[kp, (k-1)p+q]$. |
| **Cointegration & $\text{VECM}$ / $\text{ECM}$** | $Δx_t = μ_t + α β' x_{t-1} + \sum_{i=1}^{p-1} Φ_i^* Δx_{t-i} + a_t$, $\text{Rank}(Π = αβ') = m < k$ | $k$ nonstationary $I(1)$ prices share $k - m$ common stochastic trends ($α_⊥' x_t$) and $m$ stationary long-run equilibria ($w_t = β' x_t$). Tested via **Johansen Trace & Max-Eigenvalue** tests across 5 deterministic trend specs. |
| **Threshold Cointegration** (Balke–Fomby; Tsay 1998) | 3-regime multivariate $\text{TAR-ECM}$ around transaction-cost band $[γ_1, γ_2]$ | Error-correction pull activates only when spread exits the no-arbitrage band (e.g., index futures vs. cash cost-of-carry). |
| **Statistical Arbitrage / Pairs Trading** (Sec. 8.8) | Cointegrated log-price spread $w_t = p_{1t} - γ p_{2t}$ with $α_1 < 0, α_2 > 0$ | Enter spread when $|w_t - μ_w| \ge Δ$ (requiring $2Δ > η$ transaction costs); unwind upon mean reversion. |

### 8.2 Cross-Sectional Factor & Dimension-Reduction Models (Ch. 9)

General linear factor structure: $r_t = α + β f_t + ε_t \implies \text{Cov}(r_t) = β Σ_f β' + D$, reducing $O(k^2)$ covariance parameters to $O(km)$.

| Family | Observability | Method / Model | Estimation & Use Case |
| :--- | :--- | :--- | :--- |
| **Macroeconometric** | Observed $f_t$, unknown $β$ | **Single-Factor Market Model (CAPM)**; **Multifactor Surprise Models** (Chen–Roll–Ross) | Time-series OLS/MLR using macro VAR residuals (unexpected CPI/employment shocks); evaluated via **Global Minimum Variance Portfolio (GMVP)**. |
| **Fundamental (Cross-Sectional)** | Known attributes $β$, unknown $f_t$ | **BARRA Approach** (Rosenberg; Grinold–Kahn) | Sector/style/size attributes form loading matrix $β$; factor returns $\hat{f}_t$ estimated cross-sectionally at each $t$ via 2-step OLS $\to$ WLS/GLS, yielding **Factor-Mimicking Portfolios**. |
| **Fundamental (Portfolio-Sorted)** | Constructed $f_t$, unknown $β$ | **Fama–French Approach** (Market, SMB, HML) | Rank assets on fundamentals $\to$ form long-top / short-bottom factor portfolios $\to$ estimate asset $β_i$ via time-series regression. |
| **Statistical (Observed Linear Combos)** | Data-driven eigenvectors | **Principal Component Analysis ($\text{PCA}$)** | Eigen-decomposition of $Σ_r$ or $ρ_r$; selects top $m$ orthogonal variance-maximizing components via **Scree plot**. |
| **Statistical (Latent Factors)** | Both $β$ and $f_t$ unobserved | **Orthogonal Statistical Factor Analysis** | Decomposes variance into **communality** $c_i^2$ + **uniqueness** $σ_i^2$; estimated via PC method or Gaussian MLE ($LR(m)$ adequacy test); interpreted via orthogonal **Varimax / Quartimax rotation**. |
| **High-Dimensional ($k > T$)** | Both unobserved, $k \gg T$ | **Asymptotic PCA ($\text{APCA}$)** (Connor–Korajczyk) | Eigen-analysis of $T \times T$ matrix $\hat{Ω}_T = \frac{1}{k}(R - \mathbf{1}\bar{r}')(R - \mathbf{1}\bar{r}')'$ with heteroscedastic rescaling; factor count chosen via **Bai & Ng (2002)** criteria $C_{p1}, C_{p2}$. |

---

## 9. State-Space Models, Kalman Filter & Bayesian MCMC (Ch. 11 & Ch. 12)

### 9.1 Linear Gaussian State-Space Unification (Ch. 11)

$$
\begin{aligned}
s_{t+1} &= d_t + T_t s_t + R_t η_t, & η_t &\sim N(0, Q_t) \quad &\text{(State / Transition Equation)}\\
y_t     &= c_t + Z_t s_t + e_t,     & e_t &\sim N(0, H_t) \quad &\text{(Observation / Measurement Equation)}
\end{aligned}
$$

State-space form **unifies** many earlier branches under a single recursive engine:
1. **Local-Level / Local-Trend Model:** $y_t = μ_t + e_t$, $μ_{t+1} = μ_t + η_t$ (equivalent to $\text{ARIMA}(0,1,1)$ with $θ > 0$; used to denoise $\ln\text{RV}_t$).
2. **Time-Varying Parameter Regression / TVP-CAPM:** $α_t, β_t$ evolve as random walks or AR processes.
3. **$\text{ARMA}(p, q)$ & Regression with ARMA Errors:** Exact Akaike/Harvey/Aoki state representations.
4. **Structural Time Series / Unobserved Component Model ($\text{STSM}$):** $y_t = μ_t + γ_t + \bar{ω}_t + e_t$ (stochastic level + stochastic slope + seasonal + damped trigonometric cycle + irregular).

**Core Algorithms:**
- **Kalman Filter:** Forward 1-step recursion yielding forecast error $v_t$, variance $V_t$, Kalman gain $K_t$, filtered state $s_{t|t}$, predicted state $s_{t+1|t}$, exact prediction-error log-likelihood, and implicit Cholesky factorization of $\text{Cov}(y)$. Handles missing values natively ($v_t = 0, K_t = 0$) and nonstationary states via **diffuse initialization** ($Σ_{1|0} \to ∞$).
- **Fixed-Interval State Smoother** (de Jong 1989) & **Disturbance Smoother** (Koopman 1993): Backward recursions computing full-sample conditional expectations $s_{t|T}, e_{t|T}, η_{t|T}$.

### 9.2 Bayesian MCMC Simulation Paradigm (Ch. 12)

Evaluates posterior $f(θ \mid X) \propto f(X \mid θ) P(θ)$ using **Data Augmentation** (treating latent volatility $H$, regime paths $S$, missing data, and outliers as augmented parameters):

| Algorithm | Mechanism | Primary Financial Use in Tsay |
| :--- | :--- | :--- |
| **Gibbs Sampler** | Iteratively samples each parameter block from its exact full conditional distribution | Conjugate Bayesian linear/AR regression, missing-value imputation, joint **Additive Outlier Detection** ($y_t = δ_t β_t + x_t$). |
| **Metropolis & Metropolis–Hastings (MH)** | Accept/reject candidate draws from proposal $J_t$; normalizing constants cancel | Non-conjugate parameters in SV, GARCH, and heavy-tailed models. |
| **Griddy Gibbs** (Tanner 1996) | Evaluates univariate conditional density on a discrete grid and inverts numerical CDF | Nonlinear parameters in Markov-switching GARCH-M and threshold models. |
| **Forward Filtering & Backward Sampling ($\text{FFBS}$)** | Kalman forward filter + backward state draw (plus Kim–Shephard–Chib 7-normal mixture for $\ln ε_t^2$) | **Univariate & Multivariate Cholesky Stochastic Volatility** (including leverage $ρ$ via Artigas–Tsay approximation). |
| **Bayesian Predictive Forecasting** | Simulates future paths from every post-burn-in MCMC draw $θ^{(j)}$ | Integrates **parameter uncertainty** directly into return, volatility, and VaR predictive distributions (avoiding plug-in MLE overconfidence). |

---

## 10. Diagnostic Tests & Model-Selection Matrix

| Diagnostic Test | Null Hypothesis ($H_0$) | Statistic / Reference | Model Triggered on Rejection |
| :--- | :--- | :--- | :--- |
| **Jarque–Bera ($\text{JB}$)** (Ch. 1) | Normality ($S=0, K=3$) | $\frac{\hat{S}^2}{6/T} + \frac{(\hat{K}-3)^2}{24/T} \sim χ_2^2$ | Student-$t$, GED, mixture, or EVT tail models |
| **Ljung–Box $Q(m)$** (Ch. 2) | No serial correlation up to lag $m \approx \ln T$ | $T(T+2)\sum \hat{ρ}_ℓ^2/(T-ℓ) \sim χ_{m-g}^2$ | $\text{AR} / \text{MA} / \text{ARMA}$ conditional mean |
| **DF / Augmented Dickey–Fuller ($\text{ADF}$)** (Ch. 2) | Unit root ($β = 1$, nonstationary $I(1)$) | Nonstandard Dickey–Fuller $t$-ratio | Stationary ARMA (reject) vs. ARIMA / Cointegration (fail to reject) |
| **McLeod–Li $Q(m)$ & Engle ARCH-LM** (Ch. 3) | No conditional heteroscedasticity ($a_t^2$ uncorrelated) | $Q(m)$ on $a_t^2$; $F$-test on lagged $a_t^2$ | GARCH / EGARCH / TGARCH / SV |
| **Bispectral Test** (Hinich, Ch. 4) | Linear (constant bispectrum) / Gaussian (zero) | Normalized 3rd-order frequency spectrum | Nonlinear-in-mean models |
| **BDS Test** (Brock–Dechert–Scheinkman, Ch. 4) | Observations are iid ($C_k(δ) = [C_1(δ)]^k$) | Asymptotic $N(0,1)$ on correlation integral | Nonlinear mean, volatility, or residual misspecification |
| **RESET / Keenan / Tsay Ori-$F$ / LST** (Ch. 4) | Linear AR($p$) specification | $F$-tests on quadratic/cubic cross-terms | Bilinear, STAR, or general nonlinear AR |
| **Tsay TAR-$F$ & Sup-LR** (Ch. 4) | Linear AR vs. threshold regime change | Arranged-AR recursive-LS $F$-test | $\text{TAR} / \text{SETAR}$ |
| **Mean Excess Plot $e_T(η)$** (Ch. 7) | Linear slope above threshold $η$ | Visual diagnostic of $\frac{1}{N_η}\sum (r_i - η)$ | GPD / Peaks-Over-Thresholds EVT |
| **Multivariate Portmanteau $Q_k(m)$** (Ch. 8) | Zero cross-correlation matrices $ρ_1=\dots=ρ_m=0$ | Hosking / Li–McLeod $χ^2_{k^2(m-p-q)}$ | $\text{VAR} / \text{VARMA}$ |
| **Johansen Trace & Max-Eigenvalue** (Ch. 8) | At most $m$ cointegrating vectors | Canonical correlation $LR_{\text{tr}}(m), LR_{\max}(m)$ | $\text{VECM}$ / Cointegrated pairs trading |
| **Bai & Ng $C_{p1}, C_{p2}$** (Ch. 9) | Optimal number of latent factors $m$ ($k > T$) | Penalized residual variance criteria | High-dimensional APCA factor model |
| **Tse (2000) LM Test** (Ch. 10) | Constant conditional correlation ($\text{CCC}$) | LM $χ^2$ on standardized cross-products | $\text{DCC}$ / Cholesky-GARCH / MSV |
| **PIT / Kolmogorov–Smirnov** (Ch. 4) | Predictive distribution is well-calibrated | Uniformity of predictive percentiles $u_T(ℓ)$ | Recalibrate innovation distribution or nonlinear dynamics |

---

## 11. Inspiration & Cross-Pollination Opportunities for TuxedoCat

TuxedoCat's current architecture spans **Layer 1** (C++ spectral/hyperbolic/PDE/quaternion/fractional transform filters in `bin/tuxedocat`), **Layer 2** (causal walk-forward symbol gating), and **Layers 3–6** (`toolchain/portfolio-backtest.py`: 3-sleeve orthogonal engine combining Complex+Quaternion PDE `h5`, `6-1-sharpe` Momentum, and `5d` Residual Mean Reversion, plus 4F-MNIG sizing, 4Osc-ACH oscillator overlay, vol targeting, correlation throttle, sector caps, and drawdown circuit breaker).

Mapping Tsay's econometric taxonomy against TuxedoCat reveals clear **complementarity** and several concrete, testable research ideas:

| Tsay Family & Chapter | Current TuxedoCat Coverage | Unexplored / High-Leverage Inspiration for TuxedoCat |
| :--- | :--- | :--- |
| **OHLC Range-Based Volatility** (Yang–Zhang / Rogers–Satchell, Ch. 3.15) | Uses close-to-close realized vol (`base_σ`) for `M7_PARAMETRIC` barriers, vol targeting, and `MinHVol`. | **Yang–Zhang (2000)** daily OHLC estimator is up to $5\text{–}8\times$ more statistically efficient than close-to-close vol while handling both trend drift and overnight gaps — directly testable on existing OHLC data for sharper barrier calibration and faster vol-target response without intraday feeds. |
| **Asymmetric Volatility / Leverage** (EGARCH / TGARCH-GJR, Ch. 3.8–3.9) | Symmetric historical vol + discrete bear-regime gate for shorts. | A lightweight **GJR-GARCH / EGARCH** volatility & asymmetry filter reacts immediately to negative-return shocks (leverage effect), potentially tightening long sizing and opening short gates earlier than a trailing close-to-close SMA/vol window. |
| **Threshold & Markov-Switching Regimes** (TAR / STAR / MSA, Ch. 4.1) | Fixed-threshold bear gate + `4Osc-ACH` directional density overlay. | Replacing binary regime thresholds with a **2-state Markov Switching** or **LSTAR** smooth transition probability $P(s_t = \text{stress} \mid F_{t-1})$ (filtered causally via Hamilton filter) could smoothly modulate sleeve weights (PDE vs. Momentum vs. MR vs. T-bills) instead of cliff-edge switches. |
| **EVT / POT / GPD & Extremal Index** (Ch. 7.5–7.8) | Drawdown circuit breaker + `4F-MNIG` heavy-tail sizing (symmetric/skewed 4D log-return geometry). | **Inhomogeneous 2D Poisson POT** (with GARCH vol & recent exceedance count as covariates) + **Extremal Index $θ$** explicitly detects **tail-crash clustering** ($1/θ > 1$), giving a principled early-warning brake for correlated equity selloffs before a fixed DD breaker trips. |
| **Cointegration & Threshold-ECM Pairs Sleeve** (Ch. 8.6–8.8) | Orthogonal sleeves are directional PDE, cross-sectional Momentum, and single-stock `5d` residual MR. | A **4th market-neutral sleeve** built on intra-sector **Johansen cointegrated pairs** with a **3-regime Threshold-ECM** no-arbitrage transaction-cost band (`[γ_1, γ_2]`) would generate genuinely beta-neutral, low-correlation alpha orthogonal to all three existing sleeves. |
| **Statistical / APCA & BARRA Factor Neutralization** (Ch. 9) | GICS sector gross/net caps (`30% / 25%`). | **APCA** ($k > T$) or **BARRA-style cross-sectional factor exposures** (size, beta, vol, sector) can detect hidden latent factor crowding across different GICS sectors (e.g., high-beta tech + consumer discretionary moving together) that static sector caps miss. |
| **DCC / Cholesky-GARCH Dynamic Correlation** (Ch. 10.3–10.5) | Rolling sample correlation throttle across active holdings. | **Engle/Tsay DCC** (with asymmetric leverage term) or **Cholesky-GARCH** updates correlation matrices smoothly without rolling-window "ghosting" artifacts (sudden jumps when an old crash bar drops out of the lookback window). |
| **Kalman Filter State-Space** (Local Trend / TVP-CAPM, Ch. 11) | Fixed-window rolling statistics (`MinW`, EWMA/SMA). | A causal **Kalman Filter** for (a) **Time-Varying Beta ($β_t$)** to dynamically hedge/neutralize residual market exposure in the MR sleeve, or (b) **Local-Level denoising** of $\ln(\text{Yang–Zhang vol})$ as a clean, adaptive state estimate with native missing-bar handling. |
| **Bayesian Predictive Uncertainty & Outlier Detection** (Ch. 12) | Point-estimate walk-forward Layer 2 filters (`PF >= 1.00`). | **Bayesian shrinkage / predictive intervals** on Layer 2 symbol eligibility (shrinking noisy small-sample PF estimates toward the cross-sectional prior) and **Additive Outlier detection** ($δ_t β_t$) to guard against unadjusted splits or one-off earnings gaps corrupting volatility and filter calibration. |
