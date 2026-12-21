# Return Distributions for TuxedoCat Transform Filters ($u(x)$)

This document specifies the mathematical formulations of every probability density $u(x)$ plugged into TuxedoCat's Linear Canonical Transform (LCT), Matrix Product Transform (MPT), Prime Ratio Transform (PRT), and Quaternion Matrix Product PDE Packet (QMPT-PDE) filters:

1. **Gaussian $\mathcal{N}(\mu, v)$** — implemented and **discarded** in production.
2. **Generalized Hyperbolic / Normal Inverse Gaussian ($\text{NIG}$, $\lambda = -\tfrac{1}{2}$)** — **active production** distribution across all 5 `hyperbolic-*` filters.
3. **Two-Component Gaussian Mixture ($\text{GMM}_2$)** — **proposed candidate 1** (exact $O(1)$ closed form, bimodal regime-switching).
4. **Skew-Student-$t$** — **proposed candidate 2** (true power-law tails via Inverse-Gamma normal scale-mixture).

---

## 1. Unified Transform Interface & Normal-Mixture Master Identity

Given a symplectic block $L = \begin{pmatrix} a & b \\ c & d \end{pmatrix} \in SL(2, ℝ)$ ($ad - bc = 1$), Weyl shift $\xi = \frac{z^T (M - I) z}{\|z\|_2^2}$, and prefactor $c_b = \frac{1}{\sqrt{2\pi i b}}$, the Matrix Product Transform of a density $u(t)$ is:

$$\mathcal{M}_{(M, z)}[u](x) = \begin{cases}
\dfrac{\exp\!\big(i [\frac{c}{2a}x^2 + \frac{\xi}{a}x]\big)}{\sqrt{a}}\, u\!\left(\dfrac{x}{a}\right), & b = 0, \\[10pt]
c_b \displaystyle\int_{-\infty}^{\infty} \exp\!\left(\frac{i}{2b}\Big(a t^2 - 2(x - b\xi) t + d x^2\Big)\right) u(t)\,dt, & b \ne 0.
\end{cases}$$

For Formulation C PDE filters (`PDEAndMatrixTransform`, `QMPT-PDE`), the operator also requires the spatial derivatives $\partial_x u(t)$ and $\partial_{xx} u(t)$ under the same integral kernel.

### Master Identity for Normal Mean-Variance Mixtures

Suppose $u(t)$ is a **normal mean-variance mixture** over a positive mixing random variable $W > 0$ with density $g(w)$:

$$X \mid (W = w) \;\sim\; \mathcal{N}\!\big(\mu + \beta w,\; \sigma^2 w\big), \qquad u(t) = \int_{0}^{\infty} \mathcal{N}\!\big(t;\; \mu + \beta w,\; \sigma^2 w\big)\, g(w)\,dw.$$

By Fubini's theorem and linearity of $\mathcal{M}_{(M, z)}$, the transform of **any** normal mean-variance mixture reduces to a 1D integral over the exact $O(1)$ closed-form Gaussian transform `eval_gaussian_mpt_variance`:

$$\mathcal{M}_{(M, z)}[u](x) = \int_{0}^{\infty} \mathcal{M}_{(M, z)}\!\big[\mathcal{N}(\mu + \beta w,\; \sigma^2 w)\big](x)\, g(w)\,dw.$$

Furthermore, because Gaussian spatial derivatives are Hermite polynomials of the same Gaussian,

$$\partial_t \mathcal{N}(t; m, v) = -\frac{t - m}{v}\,\mathcal{N}(t; m, v), \qquad \partial_{tt} \mathcal{N}(t; m, v) = \left(\frac{(t - m)^2}{v^2} - \frac{1}{v}\right)\mathcal{N}(t; m, v),$$

their LCT/MPT transforms are also closed-form under the exact same mixing integral. **NIG**, **$\text{GMM}_2$**, and **Skew-Student-$t$** are all instances of this master identity (with $W \sim \text{IGauss}$, $W \sim \text{Bernoulli}$, and $W \sim \text{InvGamma}$, respectively).

---

## 2. Discarded: Univariate Gaussian $\mathcal{N}(\mu, v)$

### 2.1 Density & Moments

$$u_{\mathcal{N}}(t;\, \mu, v) = \frac{1}{\sqrt{2\pi v}}\exp\!\left(-\frac{(t - \mu)^2}{2v}\right), \qquad v = \sigma^2 > 0.$$

$$\mathbb{E}[X] = \mu, \qquad \operatorname{Var}(X) = v, \qquad S = 0, \qquad \kappa_{\text{ex}} = 0.$$

### 2.2 Exact $O(1)$ Closed-Form Transform (`eval_gaussian_mpt_variance`)

Let $t_{\text{eff}} = x - b\xi$. For $b \ne 0$:

$$\mathcal{M}_{(M, z)}[\mathcal{N}(\mu, v)](x) = \frac{c_b}{\sqrt{1 - i \frac{a}{b} v}} \exp\!\big(\operatorname{Re} + i\operatorname{Im}\big)$$

where:

$$\operatorname{Re} = -\frac{v\,(a\mu - t_{\text{eff}})^2}{2\,(b^2 + a^2 v^2)}, \qquad \operatorname{Im} = \frac{a\mu^2 - 2\mu t_{\text{eff}} + d x^2}{2b} - \frac{a v^2 (a\mu - t_{\text{eff}})^2}{2b\,(b^2 + a^2 v^2)}.$$

### 2.3 Why It Was Discarded

Because $S \equiv 0$ and $\kappa_{\text{ex}} \equiv 0$ identically, the Gaussian kernel is blind to return asymmetry (crash skew vs. rally skew) and heavy tails. Across all 5 transform families in TuxedoCat's ensemble backtests, `gaussian-*` filters underperformed `hyperbolic-*` filters and were retired from `TRANSFORM_FILTER_NAMES`. However, `eval_gaussian_mpt_variance` remains the **exact algebraic building block** for $\text{GMM}_2$ and Skew-Student-$t$.

---

## 3. Production: Generalized Hyperbolic / Normal Inverse Gaussian ($\text{NIG}$, $\lambda = -\tfrac{1}{2}$)

### 3.1 Density & Characteristic Function

The Generalized Hyperbolic density with $\lambda = -\tfrac{1}{2}$ (Normal Inverse Gaussian, Barndorff-Nielsen 1997) with location $\mu$, scale $\sigma > 0$, tail steepness $\alpha > 0$, skewness $\beta \in (-\alpha, \alpha)$, and $\gamma = \sqrt{\alpha^2 - \beta^2} > 0$ is:

$$u_{\text{NIG}}(t;\, \mu, \sigma, \alpha, \beta) = c \cdot \frac{K_{\lambda - 1/2}\!\left(\alpha\sqrt{\sigma^2 + (t - \mu)^2}\right)}{\left(\sqrt{\sigma^2 + (t - \mu)^2}\right)^{1/2 - \lambda}} \exp\!\big(\beta(t - \mu)\big)$$

with normalizer (implemented in `nig_shape_parameters` across `GeneralFractionalPacket.cpp`, `MatrixProductPacket.cpp`, and `PDEAndMatrixTransform.cpp`):

$$c = \frac{\gamma^{\lambda}}{\sqrt{2\pi}\,\alpha^{\lambda - 1/2}\,\sigma^{\lambda}\,K_{\lambda}(\sigma\gamma)}, \qquad \lambda = -\frac{1}{2}.$$

Since $K_{-1/2}(z) = \sqrt{\frac{\pi}{2z}} e^{-z}$ and $K_{-1}(z) = K_1(z)$, this simplifies to the standard NIG density with **semi-heavy exponential tails**:

$$u_{\text{NIG}}(t) \;\sim\; |t|^{-3/2} \exp\!\big(-(\alpha \mp \beta)|t|\big) \quad \text{as } t \to \pm\infty.$$

Its exact closed-form Fourier / characteristic function is:

$$\phi_{\text{NIG}}(\omega) = \exp\!\left(i\mu\omega + \sigma\!\left(\gamma - \sqrt{\alpha^2 - (\beta + i\omega)^2}\right)\right).$$

### 3.2 Method-of-Moments Calibration (`nig_shape_parameters`)

Given fast-window scale $\sigma > 0$ and slow-window skewness $S$ and excess kurtosis $\kappa_{\text{ex}} > 0$:

$$\gamma = \frac{\sqrt{3}}{\sigma\sqrt{\kappa_{\text{ex}}}}, \qquad \beta = \frac{3S}{\sigma\sqrt{\kappa_{\text{ex}}}}, \qquad \alpha = \sqrt{\beta^2 + \gamma^2}.$$

### 3.3 Transform Evaluation (`eval_hyperbolic_mpt`)

- **Singular branch ($b = 0$):** direct scaled density evaluation via $K_1$.
- **Chirp-free branch ($a = 0, b \ne 0$):** exact $O(1)$ evaluation via $\phi_{\text{NIG}}$ at shifted frequency $u = \xi - x/b$:
  $$\mathcal{M}_{(M, z)}[u_{\text{NIG}}](x) = c_b\sqrt{2\pi}\,\exp\!\left(\frac{i d}{2b}x^2\right) \phi_{\text{NIG}}\!\left(\xi - \frac{x}{b}\right).$$
- **General branch ($a \ne 0, b \ne 0$):** numerical quadrature over the chirp-modulated kernel (or equivalently over the Inverse-Gaussian mixing variable $W \sim \text{IGauss}(\sigma/\gamma, \sigma^2)$).

### 3.4 Portfolio-Layer Extensions (Already Active in `portfolio-backtest.py`)

- **Multivariate NIG (`FourFactorMNIGEngine`):** 4-factor joint NIG density across Market, Sector, Style, and Idiosyncratic returns for Layer 3/4 regime sizing.
- **Affine Canonical Hyperbolic (`OscillatorACHEngine`):** 4-oscillator spherical-tail hyperbolic model (`RSI14`, `ADX14`, `ln(ATR14/ATR60)`, Wick) for volatility-blowout vetoing.

---

## 4. Proposed Candidate 1: Two-Component Gaussian Mixture ($\text{GMM}_2$)

### 4.1 Motivation & Density

NIG is strictly **unimodal**. Equity return windows ($60\text{–}120$ bars) frequently mix a **calm low-volatility core** and a **stressed / jump regime**. A two-component Gaussian mixture captures arbitrary **skewness, excess kurtosis, and bimodality**:

$$u_{\text{GMM2}}(t;\, p, \mu_1, v_1, \mu_2, v_2) = p\,\mathcal{N}(t;\, \mu_1, v_1) + (1 - p)\,\mathcal{N}(t;\, \mu_2, v_2)$$

with $p \in (0, 1)$, $v_1 = \sigma_1^2 > 0$, $v_2 = \sigma_2^2 > 0$, and identifiability ordering $v_1 \le v_2$ (component 1 = calm core, component 2 = jump/stress regime).

### 4.2 Exact Moments

Let $\bar{\mu} = p\mu_1 + (1-p)\mu_2$ and $\Delta_j = \mu_j - \bar{\mu}$ for $j \in \{1, 2\}$:

$$\begin{aligned}
\text{Mean:} \quad & \bar{\mu} = p\mu_1 + (1 - p)\mu_2, \\
\text{Variance:} \quad & \bar{v} = p(v_1 + \Delta_1^2) + (1 - p)(v_2 + \Delta_2^2), \\
\text{3rd Central Moment:} \quad & m_3 = p\Delta_1(3v_1 + \Delta_1^2) + (1 - p)\Delta_2(3v_2 + \Delta_2^2), \\
\text{4th Central Moment:} \quad & m_4 = p(3v_1^2 + 6v_1\Delta_1^2 + \Delta_1^4) + (1 - p)(3v_2^2 + 6v_2\Delta_2^2 + \Delta_2^4).
\end{aligned}$$

### 4.3 Exact $O(1)$ Closed-Form LCT / MPT / QMPT (Zero Quadrature!)

By linearity of $\mathcal{M}_{(M, z)}$, the transform of $\text{GMM}_2$ is an **exact 2-term sum** of the existing `eval_gaussian_mpt_variance` function:

$$\mathcal{M}_{(M, z)}[u_{\text{GMM2}}](x) = p\,\mathcal{M}_{(M, z)}[\mathcal{N}(\mu_1, v_1)](x) + (1 - p)\,\mathcal{M}_{(M, z)}[\mathcal{N}(\mu_2, v_2)](x).$$

Similarly, for Formulation C PDE filters, the spatial derivatives $\partial_x u_{\text{GMM2}}$ and $\partial_{xx} u_{\text{GMM2}}$ are exact closed-form sums of the two Gaussian derivative transforms (using $\mathcal{M}_{(M,z)}[\partial_t \mathcal{N}]$ and $\mathcal{M}_{(M,z)}[\partial_{tt} \mathcal{N}]$ via differentiation of the Gaussian quadratic exponent with respect to $\mu_j$ and $v_j$):

$$\partial_\mu \mathcal{N}(t; \mu, v) = -\partial_t \mathcal{N}(t; \mu, v), \qquad 2\,\partial_v \mathcal{N}(t; \mu, v) = \partial_{tt} \mathcal{N}(t; \mu, v).$$

Hence **no numerical quadrature and no Bessel functions are required** — $\text{GMM}_2$ runs at $O(1)$ per matrix atom (~$10\times$ faster than NIG quadrature).

### 4.4 Fast Causal 1D EM Calibration (Per Rolling Window $\{r_1, \dots, r_N\}$)

1. **Initialization:** Sort window returns or split by $|r_k - \bar{r}| \le \hat{\sigma}$ (core, $p^{(0)} = 0.80$, $v_1^{(0)} = 0.5\hat{\sigma}^2$) vs. tails ($1 - p^{(0)} = 0.20$, $v_2^{(0)} = 2.5\hat{\sigma}^2$).
2. **E-step** ($k = 1, \dots, N$):
   $$\gamma_k = \frac{p\,\mathcal{N}(r_k; \mu_1, v_1)}{p\,\mathcal{N}(r_k; \mu_1, v_1) + (1 - p)\,\mathcal{N}(r_k; \mu_2, v_2)}.$$
3. **M-step** (with variance floor $v_{\min} = 0.05\,\hat{\sigma}^2$ and weight clamp $p \in [0.05, 0.95]$ to prevent singularity collapse):
   $$N_1 = \sum_{k=1}^{N} \gamma_k, \qquad p \leftarrow \operatorname{clamp}\!\left(\frac{N_1}{N},\, 0.05,\, 0.95\right),$$
   $$\mu_1 \leftarrow \frac{1}{N_1}\sum_{k=1}^{N} \gamma_k r_k, \qquad v_1 \leftarrow \max\!\left(\frac{1}{N_1}\sum_{k=1}^{N} \gamma_k (r_k - \mu_1)^2,\; v_{\min}\right),$$
   $$\mu_2 \leftarrow \frac{1}{N - N_1}\sum_{k=1}^{N} (1 - \gamma_k) r_k, \qquad v_2 \leftarrow \max\!\left(\frac{1}{N - N_1}\sum_{k=1}^{N} (1 - \gamma_k)(r_k - \mu_2)^2,\; v_{\min}\right).$$
4. **Convergence:** $8\text{–}15$ iterations (warm-started from bar $t - 1$ for $O(1)$ amortized cost). Enforce $v_1 \le v_2$ by swapping labels if needed.

---

## 5. Proposed Candidate 2: Skew-Student-$t$ (GH Power-Law Limit)

### 5.1 Motivation & Normal Scale-Mixture Representation

NIG has exponential tails ($e^{-(\alpha \mp \beta)|t|}$), which can underestimate extreme market crashes when empirical equity tails follow a **power law** $|t|^{-(\nu + 1)}$ with $\nu \in (3, 6)$. The Generalized Hyperbolic Skew-Student-$t$ (Aas & Haff 2006; GH limit $\lambda = -\nu/2$, $\alpha \to |\beta|$) is an exact normal mean-variance mixture over an **Inverse-Gamma** mixing variable:

$$X = \mu + \beta W + \sigma \sqrt{W}\, Z, \qquad Z \sim \mathcal{N}(0, 1), \qquad W \sim \operatorname{InvGamma}\!\left(\frac{\nu}{2},\; \frac{\nu}{2}\right)$$

where $\nu > 2$ is the tail degrees of freedom, $\sigma > 0$ is scale, and $\beta \in ℝ$ is the skewness parameter. The mixing density on $w > 0$ is:

$$g_{\text{IG}}(w;\, \nu) = \frac{(\nu/2)^{\nu/2}}{\Gamma(\nu/2)}\, w^{-(\nu/2 + 1)} \exp\!\left(-\frac{\nu}{2w}\right).$$

### 5.2 Closed-Form Density & Power-Law Tail Decay

For $\beta = 0$, $u_t$ reduces to the symmetric Student-$t$ density. For $\beta \ne 0$:

$$u_{\text{Skew-}t}(t;\, \mu, \sigma, \beta, \nu) = \frac{2^{1 - (\nu+1)/2}\, \sigma^{\nu}\, |\beta|^{(\nu+1)/2}\, K_{(\nu+1)/2}\!\left(|\beta|\sqrt{\sigma^2 + (t-\mu)^2}/\sigma\right)}{\Gamma(\nu/2)\sqrt{\pi}\,\sigma\,\left(\sqrt{\sigma^2 + (t-\mu)^2}\right)^{(\nu+1)/2}} \exp\!\left(\frac{\beta(t-\mu)}{\sigma^2}\right)$$

with **asymmetric polynomial tail decay**:
- Heavy tail (sign matching $\beta$): $u_{\text{Skew-}t}(t) \sim |t|^{-(\nu/2 + 1)}$ (true power law!)
- Opposite tail: $u_{\text{Skew-}t}(t) \sim |t|^{-(\nu/2 + 1)} \exp(-2|\beta||t|/\sigma^2)$ (exponentially dampened).

### 5.3 Transform Evaluation via 1D Gauss–Laguerre Quadrature

Substitute $s = \dfrac{\nu}{2w} \in (0, \infty) \iff w(s) = \dfrac{\nu}{2s}$, so $g_{\text{IG}}(w)\,dw = \dfrac{1}{\Gamma(\nu/2)}\, s^{\nu/2 - 1} e^{-s}\,ds$. Applying the Normal-Mixture Master Identity (Section 1):

$$\mathcal{M}_{(M, z)}[u_{\text{Skew-}t}](x) = \frac{1}{\Gamma(\nu/2)} \int_{0}^{\infty} s^{\nu/2 - 1} e^{-s}\, \mathcal{M}_{(M, z)}\!\Big[\mathcal{N}\!\big(\mu + \beta w(s),\; \sigma^2 w(s)\big)\Big](x)\,ds.$$

Using $Q$-point **Generalized Gauss–Laguerre** quadrature $\{(s_q, \omega_q)\}_{q=1}^{Q}$ (or standard Gauss–Laguerre $e^{-s}$ with $Q = 12\text{–}16$ fixed nodes):

$$\mathcal{M}_{(M, z)}[u_{\text{Skew-}t}](x) \approx \frac{1}{\Gamma(\nu/2)} \sum_{q=1}^{Q} \omega_q\, s_q^{\nu/2 - 1}\, \mathcal{M}_{(M, z)}\!\Big[\mathcal{N}\!\big(\mu + \beta w_q,\; \sigma^2 w_q\big)\Big](x), \qquad w_q = \frac{\nu}{2 s_q}.$$

- **Reuses `eval_gaussian_mpt_variance` verbatim** across LCT, MPT, PRT, and QMPT-PDE.
- **No Bessel $K_{(\nu+1)/2}$ evaluation required** during transform integration, eliminating numerical overflow at high $\nu$ or extreme kurtosis.

### 5.4 Moment Calibration ($\nu > 4$ Finite-Kurtosis Regime)

The first four moments of $X = \mu + \beta W + \sigma\sqrt{W} Z$ (using $\mathbb{E}[W] = \frac{\nu}{\nu-2}$, $\operatorname{Var}(W) = \frac{2\nu^2}{(\nu-2)^2(\nu-4)}$) are:

$$\begin{aligned}
\mathbb{E}[X] &= \mu + \beta\,\frac{\nu}{\nu - 2}, \\
\operatorname{Var}(X) &= \sigma^2\,\frac{\nu}{\nu - 2} + \beta^2\,\frac{2\nu^2}{(\nu - 2)^2(\nu - 4)}.
\end{aligned}$$

For fast causal bar-by-bar calibration from sample $(\hat{\mu}, \hat{\sigma}, \hat{S}, \hat{\kappa}_{\text{ex}})$:
1. **Symmetric initial $\nu$ from excess kurtosis** (clamped to $\nu \in [4.5, 30.0]$):
   $$\nu_0 = \operatorname{clamp}\!\left(4 + \frac{6}{\max(\hat{\kappa}_{\text{ex}},\, 0.25)},\; 4.5,\; 30.0\right).$$
2. **Skewness parameter $\beta$** via 2–3 Newton/secant steps matching sample skewness $\hat{S}$ (with guardrail $|\beta| \le 0.5\,\hat{\sigma}$ so $\sigma^2 > 0$ remains well-conditioned).
3. **Rescale $\sigma$ and shift $\mu$** to match $\operatorname{Var}(X) = \hat{\sigma}^2$ and $\mathbb{E}[X] = \hat{\mu}$ exactly.

---

## 6. Comparative Summary & Integration Guidance

| Distribution $u(x)$ | Status | Tail Decay | Modality | Skew / Kurtosis | Transform Cost | Orthogonality to NIG |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Gaussian** $\mathcal{N}(\mu, v)$ | Discarded | Super-exponential ($e^{-t^2/2v}$) | Unimodal | $S = 0, \kappa_{\text{ex}} = 0$ | $O(1)$ exact | Low (fails on tails/skew) |
| **NIG** (GH, $\lambda = -\tfrac{1}{2}$) | **Production (`h5_g4`)** | Semi-heavy exponential | Unimodal | Full $(S, \kappa_{\text{ex}} > 0)$ | $O(1)$ ($a=0$) / Quad ($a \ne 0$) | Baseline |
| **$\text{GMM}_2$** | **Candidate 1** | Mixture Gaussian | **Bimodal** | Full $(S, \kappa_{\text{ex}} > 0)$ | **$O(1)$ exact (2× Gaussian)** | **High** (regime-switching / bimodal) |
| **Skew-Student-$t$** | **Candidate 2** | **Power-law** ($|t|^{-(\nu/2+1)}$) | Unimodal | Full (incl. extreme $\kappa_{\text{ex}}$) | 12–16× Gaussian (Gauss–Laguerre) | **High** (polynomial tail physics) |

### Recommended Validation Sequence
1. **Prototype $\text{GMM}_2$ first** (lowest implementation complexity: exact 2-term wrapper around `eval_gaussian_mpt_variance`, no Bessel functions, ~10× faster than NIG).
2. **Benchmark orthogonality before changing `h5_g4`:** measure standalone 20d OOS edge and signal correlation against the 5 active `hyperbolic-*` filters, then run a full `portfolio-backtest.py` A/B sweep over `--min-filter-votes` (avoiding the consensus vote-dilution seen when adding a redundant 6th filter).
