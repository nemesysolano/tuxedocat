# Prime Ratio Transform #

We develop a number-theoretic variant of the [Matrix Product Transform](MatrixProductTransform.md) that replaces the rank-1 geometric binomial progression $Z$ with a **consecutive-prime rational sequence $Y$**, pairing its positive $m$-vector $y \in ℝ_{>0}^m$ with an $m \times m$ unimodular matrix $M \in SL(m, ℝ)$ ($m \ge 4$) to **strictly encompass the [Linear Canonical Transform (LCT)](LinearCanonicalTransform.md)** ($\text{LCT} \subsetneq \text{PRT}$).

---

## Prime-Ratio Sequence $Y$ and Vector $y$ ##

Let $ℙ_{m+3} = \{p_0, p_1, \dots, p_{m+3}\}$ denote the sequence of the first $m + 4$ prime numbers ($p_0 = 2, p_1 = 3, p_2 = 5, p_3 = 7, \dots$). Define the $(m + 1)$-element prime-ratio sequence $Y = \{y_0, y_1, \dots, y_m\}$ by

$$Y = \{y_0, \dots, y_m\} = \left\{{m \choose 0} \left(\frac{p_0}{p_1}\right)^0 \left(\frac{p_2}{p_3}\right)^m,\; \dots,\; {m \choose i} \left(\frac{p_i}{p_{i+1}}\right)^i \left(\frac{p_{i+2}}{p_{i+3}}\right)^{m - i},\; \dots,\; {m \choose m} \left(\frac{p_m}{p_{m+1}}\right)^m \left(\frac{p_{m+2}}{p_{m+3}}\right)^0\right\}$$

and extract the $m$-dimensional coordinate vector

$$y = [y_1, \dots, y_m]^T \in ℝ_{>0}^m, \qquad y_i = {m \choose i} \left(\frac{p_i}{p_{i+1}}\right)^i \left(\frac{p_{i+2}}{p_{i+3}}\right)^{m - i} > 0 \quad (i = 1, \dots, m)$$

### Structural Properties of $Y$ and $y$ ###

1. **Bounded Rational Factors & Zero Overflow:** Because $p_k < p_{k+1}$ for every $k \ge 0$, every prime ratio lies strictly inside the unit interval:

   $$\frac{2}{3} \le \frac{p_k}{p_{k+1}} < 1 \qquad \forall\, k \ge 0$$

   Every entry $y_i$ is therefore strictly positive, finite, and bounded away from both underflow and IEEE-754 overflow across practical dimensions (e.g., for $m = 20$ using $ℙ_{23} = \{2, 3, \dots, 89\}$, $y_i \in [0.002237,\; 29794.02]$ and $\|y\|_2 \approx 53486.27$).

2. **Veronese Symmetry Breaking via Unique Prime Factorization:** In the classical binomial vector $z_i = \binom{m}{i} a^{m-i} b^i$, unbinomialized entries follow a constant geometric ratio $\frac{z_i / \binom{m}{i}}{z_{i-1} / \binom{m}{i-1}} = \frac{b}{a}$ along a 1D Veronese curve. In $y$, each entry $y_i$ carries a unique prime support $\{p_i, p_{i+1}, p_{i+2}, p_{i+3}\}$ by the Fundamental Theorem of Arithmetic, eliminating algebraic power dependencies across coordinates.

3. **Twin-Prime Interior Mode Localization & Subspace Decoupling ($m = 20$):** By the Prime Number Theorem, $\frac{p_i}{p_{i+1}} = 1 - \frac{p_{i+1} - p_i}{p_{i+1}} \to 1$, while $\binom{m}{i}$ peaks near $i \approx m/2$ and prime gaps $g_k = p_{k+1} - p_k$ modulate individual modes: twin-prime pairs $(29, 31)$, $(41, 43)$, and $(59, 61)$ create a **4-mode interior plateau** across $y_9 = 29794.02$ ($31.0\%$), $y_{10} = 19559.25$ ($13.4\%$), $y_{11} = 24385.84$ ($20.8\%$), and $y_{12} = 27203.69$ ($25.9\%$) with effective participation ratio $N_{\text{eff}} \approx 4.40$. At $m = 20$, **$91.1\%$ of $\|y\|_2^2$ resides in $y_9, \dots, y_{12}$ and $99.81\%$ resides in interior modes $y_6, \dots, y_{15}$**, while $(y_1, y_2) = (0.002237, 4.7928)$ carry $8.03 \times 10^{-7}\%$ of $\|y\|_2^2$ (still $13$ orders of magnitude above machine epsilon). Consequently, the leading $2 \times 2$ canonical block $\widehat{L}(M)$ and the interior quadratic form $y^T M y$ act on **nearly orthogonal subspaces** of $SL(m, ℝ)$.

---

## Why Rayleigh Normalization Is Essential for $Y$ ##

Because $\binom{m}{m/2} \sim \frac{2^m}{\sqrt{π m / 2}}$ grows exponentially while $y_0 = \left(\frac{p_2}{p_3}\right)^m = \left(\frac{5}{7}\right)^m$ decays exponentially, the unnormalized ratio $\frac{\|y\|_2^2}{y_0}$ reaches $2.39 \times 10^{12}$ at $m = 20$ — which would drive Gaussian envelopes $\exp(-\frac{1}{2} β_M^2 ξ^2)$ to floating-point zero if $y_0$ were used in the denominator.

Normalizing instead by the **Rayleigh quotient** $ρ_{(M, y)} = \frac{y^T M y}{y^T y}$ defines the scale-invariant Heisenberg–Weyl phase-space displacement:

$$ρ_{(M, y)} = \frac{y^T M y}{y^T y} \in ℝ \setminus \{0\}, \qquad ξ_{(M, y)} = ρ_{(M, y)} - 1 = \frac{y^T M y}{y^T y} - 1 = \frac{y^T (M - I_m) y}{\|y\|_2^2} \in ℝ$$

For $S_M = \frac{1}{2}(M + M^T)$, Courant–Fischer guarantees for **every** $m \ge 4$:

$$λ_{\min}(S_M) - 1 \le ξ_{(M, y)} \le λ_{\max}(S_M) - 1, \qquad ξ_{(I_m, y)} = 0$$

keeping $ξ_{(M, y)} = \mathcal{O}(1)$ cleanly inside the standardized return passband.

---

## The Transform Kernel $K_{(M, y)}(t, x)$ and Transform Definition ##

To ensure unitarity and invertibility on $L^1(ℝ) \cap L^2(ℝ)$, require:

1. $\det(M) = 1$ ($M \in SL(m, ℝ)$, $m \ge 4$)
2. Positive leading $2 \times 2$ symplectic minor $Δ_2(M) = M_{00} M_{11} - M_{01} M_{10} > 0$, inducing

   $$\widehat{L}(M) = \frac{1}{\sqrt{Δ_2(M)}} \begin{pmatrix} M_{00} & M_{01} \\ M_{10} & M_{11} \end{pmatrix} = \begin{pmatrix} α_M & β_M \\ γ_M & δ_M \end{pmatrix} \in SL(2, ℝ), \qquad α_M δ_M - β_M γ_M = 1$$

3. $y^T M y \neq 0$ (equivalently $ρ_{(M, y)} \neq 0$)

For $β_M \neq 0$, the kernel $K_{(M, y)}(t, x)$ of the **Prime Ratio Transform** is:

$$K_{(M, y)}(t, x) = \frac{1}{\sqrt{2 π i β_M}}\,\exp\!\left(\frac{i}{2 β_M}\left[α_M x^2 - 2 x t + δ_M t^2\right] + i\left(\frac{y^T M y}{y^T y} - 1\right) x\right)$$

For $f \in L^1(ℝ) \cap L^2(ℝ)$ and $t \in ℝ$, the **Prime Ratio Transform** $\mathcal{P}_{(M, y)}[f](t)$ is defined across both branches as:

$$\mathcal{P}_{(M, y)}[f](t) = \begin{cases}
\dfrac{1}{\sqrt{2 π i β_M}} \displaystyle\int_ℝ f(x)\,\exp\!\left(\frac{i}{2 β_M}\left[α_M x^2 - 2 x t + δ_M t^2\right] + i ξ_{(M, y)} x\right) dx & \text{if } β_M \neq 0, \\[12pt]
\dfrac{1}{\sqrt{α_M}}\,\exp\!\left(\dfrac{i γ_M t^2}{2 α_M} + \dfrac{i ξ_{(M, y)} t}{α_M}\right) f\!\left(\dfrac{t}{α_M}\right) & \text{if } β_M = 0.
\end{cases}$$

---

## Proof That LCT Is a Proper Subclass of PRT ($\text{LCT} \subsetneq \text{PRT}$) ##

Given **any** $L = \begin{pmatrix} a_L & b_L \\ c_L & d_L \end{pmatrix} \in SL(2, ℝ)$ ($a_L d_L - b_L c_L = 1$), because $y_3 y_4 > 0$ (specifically $y_3 y_4 \approx 1287.19$ at $m = 20$, whereas $y_1^2 + y_2^2 \approx 22.97$), all large interior prime-ratio squares $\sum_{k=3}^{m} y_k^2$ cancel identically in $y^T \iota_y(L) y - y^T y$, giving the tiny, well-conditioned shear parameter:

$$τ_L = -\frac{(a_L - 1) y_1^2 + (b_L + c_L) y_1 y_2 + (d_L - 1) y_2^2}{y_3 y_4} = \mathcal{O}(10^{-2})$$

and the basepoint-preserving unimodular embedding ($\iota_y(I_2) = I_m$):

$$\iota_y(L) = \operatorname{diag}\!\left(\begin{pmatrix} a_L & b_L \\ c_L & d_L \end{pmatrix},\; \begin{pmatrix} 1 & τ_L \\ 0 & 1 \end{pmatrix},\; I_{m - 4}\right) \in SL(m, ℝ)$$

Then $\det(\iota_y(L)) = 1$, $\widehat{L}(\iota_y(L)) = L$, and $ξ_{(\iota_y(L), y)} = 0$ to full 53-bit IEEE-754 precision, yielding:

$$\mathcal{P}_{(\iota_y(L), y)}[f](t) \equiv \mathcal{L}_L[f](t) \qquad \forall\, L \in SL(2, ℝ),\; \forall\, f \in L^1(ℝ) \cap L^2(ℝ),\; \forall\, t \in ℝ$$

Conversely, whenever $y^T M y \neq y^T y$ ($ξ_{(M, y)} \neq 0$) and $β_M \neq 0$, $\big|\mathcal{P}_{(M, y)}[\mathcal{N}(0, σ^2)](t)\big|$ attains its unique global maximum at $t_* = β_M ξ_{(M, y)} \neq 0$, whereas every homogeneous LCT peaks at $t = 0$, proving $\text{LCT} \subsetneq \text{PRT}$.

---

## Operational Properties and Closed-Form Integrals ##

Because $\mathcal{P}_{(M, y)}[f](t) = \mathcal{L}_{\widehat{L}(M)}\!\left[e^{i ξ_{(M, y)} (\cdot)} f\right](t)$ shares the exact Extended Metaplectic operator structure of [MatrixProductTransform.md](MatrixProductTransform.md) with $ξ_M$ replaced by $ξ_{(M, y)} = \frac{y^T M y}{y^T y} - 1$:

- **Unitarity & Inversion:** $\langle \mathcal{P}_{(M, y)}[f], \mathcal{P}_{(M, y)}[g] \rangle_{L^2} = \langle f, g \rangle_{L^2}$ and $\mathcal{P}_{(M, y)}^{-1} = \mathcal{P}_{(M, y)}^*$.
- **Spatial Differentiation & Coordinate Multiplication:**

  $$\mathcal{P}_{(M, y)}[f'(x)](t) = \left(α_M \frac{∂}{∂t} - i γ_M t - i ξ_{(M, y)}\right) \mathcal{P}_{(M, y)}[f](t), \qquad \mathcal{P}_{(M, y)}[x f(x)](t) = \left(i β_M \frac{∂}{∂t} + δ_M t\right) \mathcal{P}_{(M, y)}[f](t)$$

- **Convolution Theorem:** $\mathcal{P}_{(M, y)}[f *_M g](t) = e^{-\frac{i δ_M t^2}{2 β_M}}\,\mathcal{P}_{(M, y)}[f](t)\,\mathcal{P}_{(M, y)}[g](t)$.
- **Gaussian & Hyperbolic NIG Densities:** Evaluates $\mathcal{N}(μ, σ^2)$ in exact $O(1)$ closed form at $t_{\text{eff}} = t - β_M ξ_{(M, y)}$, and evaluates NIG ($λ = -\frac{1}{2}$) via the $O(1)$ closed form when $α_M = 0$ or 16-pair symmetric Gauss-Hermite subordinator quadrature when $α_M \neq 0$.

---

## Prime Ratio Packet ##

Consider a sequence of $n = 9$ unimodular matrices $\{M_0, \ldots, M_{n-1}\} \subset SL(m, ℝ)$ ($m = 20$) paired with the prime-ratio vector $y = [y_1, \ldots, y_{20}]^T \in ℝ_{>0}^{20}$ generated from $ℙ_{23} = \{2, 3, \ldots, 89\}$ ($\|y\|_2 \approx 53486.27$). Exploiting subspace decoupling between the leading $2 \times 2$ coordinates $(y_1, y_2)$ and the 4-mode interior twin-prime plateau $(y_9, y_{10}, y_{11}, y_{12})$, each $M_j = K_j\,A_j\,N_j$ is constructed from an interior-coupled $SL(20, ℝ)$ Iwasawa $K A N$ dictionary subject to two compile-time guardrails:

1. **Symplectic Minor, Skew-Symmetric, and Null-Cone Non-Degeneracy Guardrail:** Each $M_j = S_j + K_j^{\text{skew}}$ must have a well-conditioned positive leading $2 \times 2$ minor $Δ_2(M_j) \ge 0.25$, symmetric dominance, and non-orthogonality to $S_j \hat{y}$ ($\hat{y} = y / \|y\|_2$):

   $$Δ_2(M_j) \ge 0.25, \qquad \|S_j\|_F^2 \ge 1.5\,\big\|K_j^{\text{skew}}\big\|_F^2, \qquad \frac{|y^T M_j y|}{\|y\|_2\,\|S_j y\|_2} \ge 0.35$$

2. **Multi-Scale Canonical Passband and Twin-Prime Weyl Guardrail:** Leading coordinates $(0, 1)$ place canonical frequencies $ν_j = -\frac{1}{β_{M_j}}$ inside $[0.25, 3.00]$ with alternating chiral signs and pairwise gaps $\ge 0.30$, while interior coordinates $(8, \ldots, 11)$ couple to the 4-mode twin-prime plateau $(y_9, \ldots, y_{12})$ across all four $(\pm ν_j, \pm ξ_j)$ phase-space quadrants to produce non-degenerate Rayleigh-normalized Weyl shifts $ξ_{(M_j, y)} = \frac{y^T M_j y}{y^T y} - 1$:

   $$0.25 \le |ν_0| < |ν_1| < \cdots < |ν_{n-1}| \le 3.00, \qquad |ν_{j+1}| - |ν_j| \ge 0.30, \qquad \operatorname{sgn}(ν_j) = (-1)^j, \qquad \big|ξ_{(M_j, y)}\big| \ge 0.10$$

All transforms are evaluated in units of the shared slow-window standard deviation $s > 0$ ($N_s = 360$), replacing $f_k$ by $f_k^{(s)}(u) = s\,f_k(s u)$ and $x_k$ by $x_k / s$. For $m_{\text{rows}} = n + 2 = 11$ rows and $n = 9$ columns ($\text{df}_{\text{res}} = m_{\text{rows}} - n = 2$, $99$-bar window), the **Prime Ratio Packet** (`gaussian-prime-ratio` and `hyperbolic-prime-ratio`) solves the overdetermined $m_{\text{rows}} \times n$ stride-$n$ block system in $\boldsymbol{α} = (α_0, \ldots, α_{n-1})^T \in ℂ^n$:

$$
\begin{cases}
\begin{aligned}
    α_0 \mathcal{P}_{(M_0, y)}[f_0](x_0) + α_1 \mathcal{P}_{(M_1, y)}[f_1](x_1) + \cdots + α_{n-1} \mathcal{P}_{(M_{n-1}, y)}[f_{n-1}](x_{n-1}) &= \mathcal{F}[f_{n-1}](x_n) \\
    α_0 \mathcal{P}_{(M_0, y)}[f_n](x_n) + α_1 \mathcal{P}_{(M_1, y)}[f_{n + 1}](x_{n + 1}) + \cdots + α_{n-1} \mathcal{P}_{(M_{n-1}, y)}[f_{2n - 1}](x_{2n - 1}) &= \mathcal{F}[f_{2n - 1}](x_{2n}) \\
    \cdots \\
    α_0 \mathcal{P}_{(M_0, y)}[f_{(m_{\text{rows}}-1)n}](x_{(m_{\text{rows}}-1)n}) + \cdots + α_{n-1} \mathcal{P}_{(M_{n-1}, y)}[f_{m_{\text{rows}} n - 1}](x_{m_{\text{rows}} n - 1}) &= \mathcal{F}[f_{m_{\text{rows}} n - 1}](x_{m_{\text{rows}} n}) \\
\end{aligned}
\end{cases}
$$

Solving $X \boldsymbol{α} \approx \mathbf{y}$ via column-pivoted Householder QR decomposition yields $R^2 = 1 - \frac{\Vert X\boldsymbol{α} - \mathbf{y} \Vert_2^2}{\Vert \mathbf{y} - \bar{y}\mathbf{1} \Vert_2^2}$.

- **Strict Binary Coherence Mask:** When $R^2 > 0.95$, directional output at bar $m_{\text{rows}} n + 1$ is gated by the tail probability $p = \int_{-\infty}^{x_{m_{\text{rows}} n}} f_{m_{\text{rows}} n - 1}(ξ)\,dξ$ ($p > 0.95 \implies \text{LONG}$, $p < 0.05 \implies \text{SHORT}$, otherwise $\text{IDLE}$; evaluated via closed-form $\Phi$ for Gaussian and Bessel-free 16-pair Gauss-Hermite subordinator quadrature for NIG). Bars in warmup or with $R^2 \le 0.95$ are strictly masked to `IDLE`.
- **Continuous Transform State (Emitted on Every Solved Bar):** Every solved bar also exports $(p,\; R^2,\; \hat{r}_{t+1},\; \bar{\xi},\; \bar{\nu},\; d_{\boldsymbol{\alpha}})$:
  1. **Forward Fourier Return Forecast ($\hat{r}_{t+1}$, `predicted_return`):** Synthesizes $\hat{y}_{\text{fwd}} = \sum_{j=0}^{n-1} \alpha_j \mathcal{P}_{(M_j, y)}[f_{m_{\text{rows}}n - n + 1 + j}](x_{m_{\text{rows}}n - n + 1 + j})$ and analytically inverts $\mathcal{F}[f_{m_{\text{rows}}n}](\hat{x}_{t+1}) \approx \hat{y}_{\text{fwd}}$.
  2. **Energy-Weighted Twin-Prime Weyl Bias ($\bar{\xi}$, `weyl_bias`):** $\bar{\xi} = \frac{\sum_{j=0}^{n-1} |\alpha_j|^2 \xi_{(M_j, y)}}{\sum_{j=0}^{n-1} |\alpha_j|^2}$ (causally centered per symbol in downstream trading engines to remove the dictionary's static baseline offset).
  3. **Canonical Spectral Centroid ($\bar{\nu}$, `spectral_centroid`):** $\bar{\nu} = \frac{\sum_{j=0}^{n-1} |\alpha_j|^2 |\nu_j|}{\sum_{j=0}^{n-1} |\alpha_j|^2}$ measuring active passband frequency scale.
  4. **Structural-Break Drift ($d_{\boldsymbol{\alpha}}$, `coeff_drift`):** Per-symbol relative norm change $\frac{\|\boldsymbol{\alpha}_t - \boldsymbol{\alpha}_{t-1}\|_2}{\|\boldsymbol{\alpha}_{t-1}\|_2}$.
