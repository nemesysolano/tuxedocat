# The Linear Canonical Transform (LCT) #
Let $f \in L^1(ℝ) ⋂ L^2(ℝ)$ and $a$, $b$, $c$ and $d$ be four real numbers belonging to $M$ matrix defined as as 

$ M =
\begin{pmatrix}
a & b \\
c & d
\end{pmatrix}
$, 
where $\det(M) = 1 $

The liner cananonical transform of $f$ associated to $M$ matrix is defined as

$ℒ_M[f](t)  = \begin{cases}
  \frac{1}{\sqrt {2 π i b}} \int_ℝ f(x) e^{\frac{i}{2 b}[a x^2 -2 x t + d t^2]} dx & \text{if } b ≠ 0 \\
  \frac{e^{\frac{i c t^2}{2 a}}}{\sqrt{a}} f(t/a) & \text{if } b = 0
\end{cases}
$

## Function Spaces $L^1(ℝ)$ and $L^2(ℝ)$ ##

- **$L^1(ℝ)$ (Space of Absolutely Integrable Functions):** Consists of all Lebesgue-measurable functions $f : ℝ → ℂ$ whose total absolute area is finite:

  $$\|f\|_{L^1} = \int_{ℝ} |f(x)| \, dx < \infty$$

  Because the LCT kernel has unit modulus $\left|e^{\frac{i}{2b}[ax^2 - 2xt + dt^2]}\right| = 1$, assuming $f \in L^1(ℝ)$ guarantees that the improper integral $ℒ_M[f](t)$ converges absolutely for every $t \in ℝ$ and defines a continuous, bounded function vanishing at infinity ($ℒ_M[f] \in C_0(ℝ)$). Every probability density function $f \ge 0$ automatically belongs to $L^1(ℝ)$ with $\|f\|_{L^1} = 1$.

- **$L^2(ℝ)$ (Space of Square-Integrable / Finite-Energy Functions):** The Hilbert space of Lebesgue-measurable functions $f : ℝ → ℂ$ with finite total energy:

  $$\|f\|_{L^2} = \left(\int_{ℝ} |f(x)|^2 \, dx\right)^{1/2} < \infty, \qquad \langle f, g \rangle_{L^2} = \int_{ℝ} f(x)\,\overline{g(x)} \, dx$$

  On $L^2(ℝ)$, the Linear Canonical Transform extends uniquely to a **unitary operator**, preserving inner products ($\langle ℒ_M[f], ℒ_M[g] \rangle = \langle f, g \rangle$), preserving energy (**Parseval/Plancherel theorem**: $\|ℒ_M[f]\|_{L^2} = \|f\|_{L^2}$), and admitting an exact inverse $ℒ_{M^{-1}}$ via $M^{-1} = \begin{pmatrix} d & -b \\ -c & a \end{pmatrix}$.

- **Why $f \in L^1(ℝ) \cap L^2(ℝ)$:** Requiring $f$ to lie in the intersection guarantees both **pointwise convergence** of the direct Lebesgue integral formula ($L^1$) and **unitary invertibility / energy conservation** ($L^2$). Notably, neither space contains the other on $ℝ$ (e.g., $(1 + |x|)^{-1} \in L^2(ℝ) \setminus L^1(ℝ)$, while $|x|^{-1/2}\mathbf{1}_{|x| \le 1} \in L^1(ℝ) \setminus L^2(ℝ)$), whereas smooth, bounded, rapidly decaying densities such as the Gaussian and Generalized Hyperbolic PDFs lie in $L^1(ℝ) \cap L^2(ℝ)$.

## General Fractional Packet ##

Consider a sequence of $n$ distinct unimodular matrices $\{M_0, \ldots, M_{n-1}\} \subset SL(2, ℝ)$ ($\det(M_j) = a_j d_j - b_j c_j = 1$) sampled from a well-conditioned Iwasawa $KAN$ dictionary ($M_j = K(θ_j) A(s_j) N(τ_j)$ with $b_j > 0$), where $ℒ_{M_j}[f_k](x_k)$ denotes the Linear Canonical Transform associated with $M_j$ and $\mathcal{F}[f_{k-1}](x_k)$ denotes the classical Fourier transform.

As in the [Augmented Fractional Packet](FractionalIntegralTransforms.md), all transforms are evaluated in units of a shared slow-window scale $s > 0$ (the standard deviation of the trailing $N_s = 360$ log returns), replacing $f_k$ by the rescaled density $f_k^{(s)}(u) = s\,f_k(s u)$ and $x_k$ by $x_k / s$. For $m > n$ (specifically $n = 7$ columns and $m = n + 1 = 8$ rows), the **General Fractional Packet** assembles the overdetermined $m \times n$ stride-$n$ block system in the complex coefficients $α_0, \ldots, α_{n-1} \in ℂ$:

$$
\begin{cases}
\begin{aligned}
    α_0 ℒ_{M_0}[f_0](x_0) + α_1 ℒ_{M_1}[f_1](x_1) + \cdots + α_{n-1} ℒ_{M_{n-1}}[f_{n-1}](x_{n-1}) &= \mathcal{F}[f_{n-1}](x_n) \\
    α_0 ℒ_{M_0}[f_n](x_n) + α_1 ℒ_{M_1}[f_{n + 1}](x_{n + 1}) + \cdots + α_{n-1} ℒ_{M_{n-1}}[f_{2n - 1}](x_{2n - 1}) &= \mathcal{F}[f_{2n - 1}](x_{2n}) \\
    α_0 ℒ_{M_0}[f_{2n}](x_{2n}) + α_1 ℒ_{M_1}[f_{2n + 1}](x_{2n + 1}) + \cdots + α_{n-1} ℒ_{M_{n-1}}[f_{3n - 1}](x_{3n - 1}) &= \mathcal{F}[f_{3n - 1}](x_{3n}) \\
    \cdots \\
    α_0 ℒ_{M_0}[f_{(m-1)n}](x_{(m-1)n}) + α_1 ℒ_{M_1}[f_{(m-1)n + 1}](x_{(m-1)n + 1}) + \cdots + α_{n-1} ℒ_{M_{n-1}}[f_{mn - 1}](x_{mn - 1}) &= \mathcal{F}[f_{mn - 1}](x_{mn}) \\
\end{aligned}
\end{cases}
$$

## Operational Properties ##

### Linearity ###

$ℒ_M\{u f + v g\}=u ℒ_M[f] + v ℒ_M[g]$ where $a,b \in ℂ$

### Differentiation ###

$ℒ_M[x f(x)](t) = a \frac{∂}{∂t}$

When this system admits a least-squares solution achieving $R^2 > τ$ (with $τ = 0.95$), we define the **general fractional packet** as the tuple $\{f, M_0, \ldots, M_{n-1}, α_0, \ldots, α_{n-1}\}$.

#### Inference at $mn + 1$ ####

Let $X \in ℂ^{m \times n}$ denote the system matrix with entries $X_{r, j} = ℒ_{M_j}[f_{rn + j}](x_{rn + j})$ and $\mathbf{y} \in ℂ^m$ denote the right-hand side vector with entries $y_r = \mathcal{F}[f_{(r+1)n - 1}](x_{(r+1)n})$ for $r \in \{0, \ldots, m - 1\}$. Solving $X \boldsymbol{α} \approx \mathbf{y}$ via column-pivoted Householder QR decomposition yields $\boldsymbol{α} = (α_0, \ldots, α_{n-1})^T \in ℂ^n$ and the coefficient of determination:

$$R^2 = 1 - \frac{\Vert X\boldsymbol{α} - \mathbf{y} \Vert_2^2}{\Vert \mathbf{y} - \bar{y}\mathbf{1} \Vert_2^2} > τ$$

When $R^2 > 0.95$, the sequence of densities up to $f_{mn - 1}$ is validated as phase-coherent across the $SL(2, ℝ)$ rotation, dilation, and chirp-shear operators $\{M_0, \ldots, M_{n-1}\}$, and inference on the next return $x_{mn + 1}$ is governed by the tail probability $p = \int_{-\infty}^{x_{mn}} f_{mn - 1}(ξ)\,dξ$ ($p > 0.95 \implies \text{LONG}$, $p < 0.05 \implies \text{SHORT}$, otherwise $\text{IDLE}$).

### Gaussian General Fractional Packet ###

When each $f_k$ is a Gaussian density $\mathcal{N}(μ_k, σ_k^2)$ with variance $v_k = σ_k^2$ (in units of the slow scale $s$), the Linear Canonical Transform $ℒ_{M_j}[f_k](x_k)$ for $M_j = \begin{pmatrix} a_j & b_j \\ c_j & d_j \end{pmatrix} \in SL(2, ℝ)$ ($b_j \neq 0$) admits the exact cancellation-free closed form:

$$ℒ_{M_j}[f_k](x_k) = \frac{c_{M_j}}{\sqrt{1 - i \frac{a_j}{b_j} v_k}} \exp\!\left( -\frac{v_k (a_j μ_k - x_k)^2}{2\left(b_j^2 + a_j^2 v_k^2\right)} + i \left[ \frac{a_j μ_k^2 - 2 μ_k x_k + d_j x_k^2}{2 b_j} - \frac{a_j v_k^2 (a_j μ_k - x_k)^2}{2 b_j \left(b_j^2 + a_j^2 v_k^2\right)} \right] \right)$$

where $c_{M_j} = \frac{1}{\sqrt{2π i b_j}} = \frac{1 - i \operatorname{sgn}(b_j)}{2\sqrt{π |b_j|}}$, and the right-hand side target is $\mathcal{F}[f_{t-1}](x_t) = \frac{1}{\sqrt{2π}} \exp\!\left(i μ_{t-1} x_t - \frac{1}{2} σ_{t-1}^2 x_t^2\right)$.

### Hyperbolic General Fractional Packet ###

When each $f_{h,k}$ is the Generalized Hyperbolic Normal Inverse Gaussian ($λ = -\frac{1}{2}$) density with fast-window $(μ_k, σ_k)$ and slow-window shape parameters $(α_k, β_k, γ_k = \sqrt{α_k^2 - β_k^2})$, linearity of $ℒ_{M_j}$ over the Inverse Gaussian subordinator $v > 0$ expresses each LHS entry $X_{r, j} = ℒ_{M_j}[f_{h,k}](x_k)$ ($k = rn + j$) as:

$$ℒ_{M_j}[f_{h,k}](x_k) = \int_{-\infty}^{\infty} ℒ_{M_j}\!\left[\mathcal{N}\!\left(μ_k + β_k v(z),\; v(z)\right)\right](x_k) \left(1 + \frac{z}{\sqrt{z^2 + 4 σ_k γ_k}}\right) \frac{e^{-z^2 / 2}}{\sqrt{2π}}\,dz$$

evaluated via 16 symmetric Gauss-Hermite node pairs $v(\pm z)$, while each RHS entry $y_r = \mathcal{F}[f_{h, (r+1)n - 1}](x_{(r+1)n})$ uses the exact closed-form NIG Fourier transform:

$$\mathcal{F}[f_{h,t-1}](x_t) = \frac{1}{\sqrt{2π}} \exp\!\left( i μ_{t-1} x_t + σ_{t-1} \left( \sqrt{α_{t-1}^2 - β_{t-1}^2} - \sqrt{α_{t-1}^2 - (β_{t-1} + i x_t)^2} \right) \right)$$

### Estimation Regimes ###

Depending on whether the parameter matrices $\{M_i\}_{i=0}^{n-1}$ are fixed or learned from data, estimation splits into two distinct regimes:

1. **Fixed Matrices $\{M_i\}$ (Linear Estimation via OLS):**
   When the matrices $M_0, \dots, M_{n-1}$ are held constant (for instance, chosen from a pre-specified dictionary or along the Fractional Fourier rotation family), each transformed term $ℒ_{M_i}[f_i](x_i)$ is a known constant for a given observation window. Across $m > n$ shifted blocks, the system is strictly linear in the complex weight vector $α = (α_0, \dots, α_{n-1})^T \in ℂ^n$, so Ordinary Least Squares (via QR or SVD) yields the exact global least-squares solution.

2. **Joint Estimation of Both $α$ and $\{M_i\}$ (Why OLS Is Not Suitable):**
   If the objective is to estimate both the coefficients $α_i$ and the $SL(2, ℝ)$ matrices $M_i$ simultaneously, standard OLS is no longer applicable or effective for three reasons:
   - **Nonlinearity in $(a_i, b_i, d_i)$:** The transform parameters enter $ℒ_{M_i}[f_i](x_i)$ nonlinearly inside both the complex scaling factor $\frac{1}{\sqrt{2π i b_i}}$ and the oscillatory quadratic chirp $\exp\!\left(\frac{i}{2b_i}[a_i u^2 - 2u x_i + d_i x_i^2]\right)$.
   - **Non-Convex Manifold Constraint:** Unconstrained OLS searches over Euclidean space, whereas each matrix must satisfy $\det(M_i) = a_i d_i - b_i c_i = 1$ on the curved manifold $SL(2, ℝ)$, while also handling the singular branch transition at $b_i = 0$.
   - **Oscillatory Local Minima and Over-Parameterization:** Fitting $n$ complex weights alongside $3n$ continuous $SL(2, ℝ)$ parameters makes the objective non-convex and substantially increases sample complexity ($m \gg 4n$) to avoid overfitting.

   Instead, joint estimation is better addressed via **Variable Projection** (using OLS/QR for the conditionally linear inner solve $α(M)$ wrapped inside an outer nonlinear or manifold optimizer such as Levenberg–Marquardt over $\{M_i\}$), or by expanding over a fixed $SL(2, ℝ)$ basis dictionary solved with regularized linear regression (such as Ridge or Lasso).