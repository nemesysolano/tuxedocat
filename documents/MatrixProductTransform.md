# Matrix Product Transform #

We develop an integral transform driven by the matrix-vector product $M z$, where $M \in ℝ^{m \times m}$ is a real-valued unimodular matrix and $z \in ℝ^m$ is a real-valued binomial vector, contracted via the scalar quadratic form $κ = z^T M z$ and coupled to the phase-space product $x t$.

In order to ensure that the transform is well-defined, unitary, and invertible on $L^1(ℝ) \cap L^2(ℝ)$, we require:

1. $\det(M) = 1$ ($M \in SL(m, ℝ)$)
2. $a \neq 0$ (so that $z_0 = a^m \neq 0$) and $|a| \neq |b|$
3. $κ = z^T M z \neq 0$

## The Transform Kernel $K_{(M, z)}(t, x)$ ##

Let $Z = [z_0, z_1, \dots, z_m] = \left[{m \choose 0} a^m b^0,\; {m \choose 1} a^{m-1} b^1,\; \dots,\; {m \choose m} a^0 b^m\right]$ with $a \neq 0$ and $|a| \neq |b|$, and let $z = [z_1, \dots, z_m]^T \in ℝ^m$. Contracting the vector $M z \in ℝ^m$ into the non-zero scalar

$$κ = z^T M z \in ℝ \setminus \{0\}, \qquad ω = \frac{κ}{z_0} = \frac{z^T M z}{z_0} \neq 0$$

and coupling the spatial variable $x \in ℝ$ to the transform variable $t \in ℝ$, the kernel $K_{(M, z)}(t, x)$ of the **Matrix Product Transform** is defined as:

$$K_{(M, z)}(t, x) = \sqrt{\frac{|κ|}{2 π |z_0|}}\,\exp\!\left(\frac{i\,κ}{z_0}\, x t\right) = \sqrt{\frac{|ω|}{2 π}}\,e^{i ω x t}$$

## Finite Aggregatable Function and Transform Definition ##

A finite aggregatable function $f : ℝ \to ℂ$ is **absolutely integrable** and has **finite energy** ($f \in L^1(ℝ) \cap L^2(ℝ)$):

- **$L^1(ℝ)$ guarantees pointwise convergence:** Since $\left|\exp\!\left(\frac{i κ}{z_0} x t\right)\right| = 1$, the integral converges absolutely for every $t \in ℝ$, producing a continuous, bounded function vanishing at infinity ($\mathcal{M}_{(M, z)}[f] \in C_0(ℝ)$) by the Riemann–Lebesgue lemma.
- **$L^2(ℝ)$ guarantees unitary invertibility:** By Plancherel's theorem and the Jacobian factor $\sqrt{|ω|}$, the operator extends uniquely to a **unitary isomorphism** on $L^2(ℝ)$ preserving inner products and total energy ($\|\mathcal{M}_{(M, z)}[f]\|_{L^2} = \|f\|_{L^2}$).

For $f \in L^1(ℝ) \cap L^2(ℝ)$ and $t \in ℝ$, the **Matrix Product Transform** $\mathcal{M}_{(M, z)}[f](t)$ is defined as:

$$\mathcal{M}_{(M, z)}[f](t) = \int_ℝ K_{(M, z)}(t, x)\,f(x)\,dx = \sqrt{\frac{|κ|}{2 π |z_0|}} \int_ℝ \exp\!\left(\frac{i\,κ}{z_0}\, x t\right) f(x)\,dx$$

## Operational Properties ##

### Linearity ###

For any complex scalars $u, v \in ℂ$ and functions $f, g \in L^1(ℝ) \cap L^2(ℝ)$:

$$\mathcal{M}_{(M, z)}[u f + v g](t) = u\,\mathcal{M}_{(M, z)}[f](t) + v\,\mathcal{M}_{(M, z)}[g](t)$$

### Unitarity and Exact Inversion ###

For any $f, g \in L^1(ℝ) \cap L^2(ℝ)$, the transform preserves the $L^2(ℝ)$ inner product (**Parseval / Plancherel identity**):

$$\big\langle \mathcal{M}_{(M, z)}[f],\, \mathcal{M}_{(M, z)}[g] \big\rangle_{L^2} = \langle f, g \rangle_{L^2}, \qquad \big\|\mathcal{M}_{(M, z)}[f]\big\|_{L^2} = \|f\|_{L^2}$$

Consequently, the adjoint equals the inverse ($\mathcal{M}_{(M, z)}^{-1} = \mathcal{M}_{(M, z)}^*$), giving the exact closed-form reconstruction formula:

$$f(x) = \mathcal{M}_{(M, z)}^{-1}\big[F\big](x) = \int_ℝ \overline{K_{(M, z)}(t, x)}\,F(t)\,dt = \sqrt{\frac{|κ|}{2 π |z_0|}} \int_ℝ \exp\!\left(-\frac{i\,κ}{z_0}\, x t\right) \mathcal{M}_{(M, z)}[f](t)\,dt$$

### Differentiation and Coordinate Multiplication ###

Letting $ω = \frac{κ}{z_0} = \frac{z^T M z}{z_0} \neq 0$, integration by parts and differentiation under the integral sign yield:

- **Spatial Differentiation ($f'(x)$ and $f^{(n)}(x)$):**

  $$\mathcal{M}_{(M, z)}\big[f'(x)\big](t) = -\frac{i\,κ\,t}{z_0}\,\mathcal{M}_{(M, z)}[f](t), \qquad \mathcal{M}_{(M, z)}\big[f^{(n)}(x)\big](t) = \left(-\frac{i\,κ\,t}{z_0}\right)^n \mathcal{M}_{(M, z)}[f](t), \quad n \in ℕ$$

- **Coordinate Multiplication ($x f(x)$):**

  $$\mathcal{M}_{(M, z)}\big[x f(x)\big](t) = -\frac{i\,z_0}{κ}\,\frac{∂}{∂t}\mathcal{M}_{(M, z)}[f](t)$$

### Convolution Theorem ###

Because the phase $\frac{i κ}{z_0} x t$ is purely bilinear in $(x, t)$ without quadratic $x^2$ chirps, classical shift-invariant Lebesgue convolution $(f \star g)(x) = \int_ℝ f(τ)\,g(x - τ)\,dτ$ factors directly into a pointwise product in the transform domain:

$$\mathcal{M}_{(M, z)}[f \star g](t) = \sqrt{\frac{2 π |z_0|}{|κ|}}\,\mathcal{M}_{(M, z)}[f](t)\,\mathcal{M}_{(M, z)}[g](t)$$

## Closed-Form Analytical Integrals ##

A primary computational advantage of the scalar quadratic contraction $ω = \frac{κ}{z_0} = \frac{z^T M z}{z_0}$ is that both Gaussian and Generalized Hyperbolic Normal Inverse Gaussian (NIG) probability densities evaluate in **exact $O(1)$ analytical closed form** without numerical quadrature.

### Gaussian Density $\mathcal{N}(μ, σ^2)$ ###

For $f(x) = \frac{1}{\sqrt{2 π}\,σ} \exp\!\left(-\frac{(x - μ)^2}{2 σ^2}\right)$ with $σ > 0$:

$$\mathcal{M}_{(M, z)}\!\left[\mathcal{N}(μ, σ^2)\right](t) = \sqrt{\frac{|κ|}{2 π |z_0|}}\,\exp\!\left(i μ \left(\frac{κ}{z_0}\right) t - \frac{1}{2} σ^2 \left(\frac{κ}{z_0}\right)^2 t^2\right)$$

### Normal Inverse Gaussian (NIG) Density ###

For the Generalized Hyperbolic NIG density $f_h(x)$ ($λ = -\frac{1}{2}$) with location $μ \in ℝ$, scale $σ > 0$, tail heaviness $α > 0$, and skewness $β \in (-α, α)$:

$$\mathcal{M}_{(M, z)}[f_h](t) = \sqrt{\frac{|κ|}{2 π |z_0|}}\,\exp\!\left(i μ \left(\frac{κ}{z_0}\right) t + σ \left(\sqrt{α^2 - β^2} - \sqrt{α^2 - \left(β + i \frac{κ}{z_0} t\right)^2}\right)\right)$$

Because $\operatorname{Re}\!\left(α^2 - (β + i ω t)^2\right) = (α^2 - β^2) + ω^2 t^2 > 0$ for all $t \in ℝ$ whenever $|β| < α$, the argument of the complex square root remains strictly in the right half-plane and avoids the negative real branch cut everywhere on $ℝ$.

## Matrix Product Packet ##

Consider a sequence of $n$ unimodular matrices $\{M_0, \ldots, M_{n-1}\} \subset SL(m, ℝ)$ ($\det(M_j) = 1$, specifically $m = 12$ and $n = 7$) paired with the fixed binomial vector $z = [z_1, \ldots, z_m]^T \in ℝ^m$ ($a = 1.0, b = 0.0625 \implies z_0 = 1.0$, $z_k = \binom{12}{k} a^{12-k} b^k$ for $k = 1, \ldots, 12$), generated from an $SL(12, ℝ)$ Iwasawa $K A N$ dictionary $M_j = K_j\,A_j\,N_j$ subject to two compile-time conditioning guardrails:

1. **Skew-Symmetric and Null-Cone Non-Degeneracy Guardrail:** Decomposing $M_j = S_j + K_j^{\text{skew}}$ into its symmetric part $S_j = \frac{1}{2}(M_j + M_j^T)$ and skew-symmetric part $K_j^{\text{skew}} = \frac{1}{2}(M_j - M_j^T)$, since $z^T K_j^{\text{skew}} z \equiv 0$, each $M_j$ must satisfy both symmetric dominance and non-orthogonality to $S_j z$:

   $$\|S_j\|_F^2 \ge 1.5\,\big\|K_j^{\text{skew}}\big\|_F^2, \qquad \frac{|z^T M_j z|}{\|z\|_2\,\|S_j z\|_2} \ge 0.35$$

2. **Spectral Band and Multi-Scale Separation Guardrail ($\mathcal{O}(0.25)\text{–}\mathcal{O}(3.0)$ Regime):** Each contracted frequency scale $ω_j = \frac{z^T M_j z}{z_0}$ must lie strictly inside the informative slow-scale passband with pairwise separated magnitudes and alternating chiral signs:

   $$0.25 \le |ω_0| < |ω_1| < \cdots < |ω_{n-1}| \le 3.00, \qquad |ω_{j+1}| - |ω_j| \ge 0.30, \qquad \operatorname{sgn}(ω_j) = (-1)^j$$

As in the [Augmented Fractional Packet](FractionalIntegralTransforms.md) and [General Fractional Packet](LinearCanonicalTransform.md), all transforms are evaluated in units of the shared slow-window standard deviation $s > 0$ ($N_s = 360$), replacing $f_k$ by $f_k^{(s)}(u) = s\,f_k(s u)$ and $x_k$ by $x_k / s$. For $m_{\text{rows}} = n + 1 = 8$ rows and $n = 7$ columns, the **Matrix Product Packet** assembles the overdetermined $m_{\text{rows}} \times n$ stride-$n$ block system in $\boldsymbol{α} = (α_0, \ldots, α_{n-1})^T \in ℂ^n$:

$$
\begin{cases}
\begin{aligned}
    α_0 \mathcal{M}_{(M_0, z)}[f_0](x_0) + α_1 \mathcal{M}_{(M_1, z)}[f_1](x_1) + \cdots + α_{n-1} \mathcal{M}_{(M_{n-1}, z)}[f_{n-1}](x_{n-1}) &= \mathcal{F}[f_{n-1}](x_n) \\
    α_0 \mathcal{M}_{(M_0, z)}[f_n](x_n) + α_1 \mathcal{M}_{(M_1, z)}[f_{n + 1}](x_{n + 1}) + \cdots + α_{n-1} \mathcal{M}_{(M_{n-1}, z)}[f_{2n - 1}](x_{2n - 1}) &= \mathcal{F}[f_{2n - 1}](x_{2n}) \\
    \cdots \\
    α_0 \mathcal{M}_{(M_0, z)}[f_{(m_{\text{rows}}-1)n}](x_{(m_{\text{rows}}-1)n}) + \cdots + α_{n-1} \mathcal{M}_{(M_{n-1}, z)}[f_{m_{\text{rows}} n - 1}](x_{m_{\text{rows}} n - 1}) &= \mathcal{F}[f_{m_{\text{rows}} n - 1}](x_{m_{\text{rows}} n}) \\
\end{aligned}
\end{cases}
$$

#### Inference at $m_{\text{rows}} n + 1$ ####

Solving $X \boldsymbol{α} \approx \mathbf{y}$ ($X_{r, j} = \mathcal{M}_{(M_j, z)}[f_{rn + j}](x_{rn + j})$, $y_r = \mathcal{F}[f_{(r+1)n - 1}](x_{(r+1)n})$) via column-pivoted Householder QR decomposition yields the coefficient of determination:

$$R^2 = 1 - \frac{\Vert X\boldsymbol{α} - \mathbf{y} \Vert_2^2}{\Vert \mathbf{y} - \bar{y}\mathbf{1} \Vert_2^2} > τ \qquad (τ = 0.975)$$

When $R^2 > 0.975$, the trailing return distributions are validated as multi-scale phase-coherent across $\{ω_0, \ldots, ω_{n-1}\}$, and directional inference at bar $m_{\text{rows}} n + 1$ is gated by the tail probability $p = \int_{-\infty}^{x_{m_{\text{rows}} n}} f_{m_{\text{rows}} n - 1}(ξ)\,dξ$ ($p > 0.95 \implies \text{LONG}$, $p < 0.05 \implies \text{SHORT}$, otherwise $\text{IDLE}$). Both **Gaussian Matrix Product Packet** (`gaussian-matrix-product`) and **Hyperbolic Matrix Product Packet** (`hyperbolic-matrix-product`) evaluate every entry of $X$ and $\mathbf{y}$ in exact $O(1)$ analytical closed form.
