# Matrix Product Transform #

We develop a unitary integral transform driven by an $m \times m$ real unimodular matrix $M \in SL(m, ℝ)$ ($m \ge 4$) and a real binomial vector $z \in ℝ^m$ that **strictly encompasses the [Linear Canonical Transform (LCT)](LinearCanonicalTransform.md)** as an exact proper subclass ($\text{LCT} \subsetneq \text{MPT}$). Rather than using the quadratic contraction $κ = z^T M z$ as the entire bilinear kernel, $M$ induces **both**:

1. a normalized symplectic $SL(2, ℝ)$ phase-space block $\widehat{L}(M) = \begin{pmatrix} α_M & β_M \\ γ_M & δ_M \end{pmatrix} \in SL(2, ℝ)$ governing quadratic input/output chirps and canonical scale-rotation, and
2. a degree-$0$ Rayleigh-normalized Heisenberg–Weyl phase-space displacement $ξ_M = \frac{z^T M z}{z^T z} - 1 = \frac{z^T (M - I_m) z}{\|z\|_2^2}$ contracted from the full $m$-dimensional matrix product $M z \in ℝ^m$.

To ensure that the transform is well-defined, unitary, and invertible on $L^1(ℝ) \cap L^2(ℝ)$, we require:

1. $\det(M) = 1$ ($M \in SL(m, ℝ)$, $m \ge 4$)
2. Positive leading $2 \times 2$ symplectic minor $Δ_2(M) = M_{00} M_{11} - M_{01} M_{10} > 0$
3. $a \neq 0$, $b \neq 0$ (so $z_k \neq 0$ for all $k$ and $z^T z = \|z\|_2^2 > 0$), with $|a| \neq |b|$
4. $κ = z^T M z \neq 0$ (equivalently, non-zero Rayleigh quotient $ρ_M = \frac{z^T M z}{z^T z} \neq 0$)

---

## The Transform Kernel $K_{(M, z)}(t, x)$ and Transform Definition ##

Let $Z = [z_0, z_1, \dots, z_m] = \left[{m \choose 0} a^m b^0,\; {m \choose 1} a^{m-1} b^1,\; \dots,\; {m \choose m} a^0 b^m\right]$ with $a \neq 0$, $b \neq 0$, $|a| \neq |b|$, and let $z = [z_1, \dots, z_m]^T \in ℝ^m$ with squared Euclidean norm $\|z\|_2^2 = z^T z = \sum_{k=1}^{m} z_k^2 > 0$. From $M \in SL(m, ℝ)$ with $Δ_2(M) = M_{00} M_{11} - M_{01} M_{10} > 0$, define the induced unimodular $SL(2, ℝ)$ block:

$$\widehat{L}(M) = \frac{1}{\sqrt{Δ_2(M)}} \begin{pmatrix} M_{00} & M_{01} \\ M_{10} & M_{11} \end{pmatrix} = \begin{pmatrix} α_M & β_M \\ γ_M & δ_M \end{pmatrix} \in SL(2, ℝ), \qquad α_M δ_M - β_M γ_M = 1$$

and contract the full matrix-vector product $M z \in ℝ^m$ via the **Rayleigh quotient** $ρ_M$ to form the Weyl phase-space coupling scalar $ξ_M$:

$$ρ_M = \frac{z^T M z}{z^T z} \in ℝ \setminus \{0\}, \qquad ξ_M = ρ_M - 1 = \frac{z^T M z}{z^T z} - 1 = \frac{z^T (M - I_m) z}{\|z\|_2^2} \in ℝ$$

Decomposing $M = S_M + K_M^{\text{skew}}$ with $S_M = \frac{1}{2}(M + M^T)$, Rayleigh normalization guarantees **scale invariance** under $z \mapsto λ z$ ($λ \neq 0$), **exact identity basepoint** ($M = I_m \implies ρ_{I_m} = 1, ξ_{I_m} = 0$), and the **Courant–Fischer spectral bound**:

$$λ_{\min}(S_M) - 1 \le ξ_M \le λ_{\max}(S_M) - 1, \qquad |ξ_M| \le \|S_M - I_m\|_2$$

For $β_M \neq 0$, the kernel $K_{(M, z)}(t, x)$ of the **Matrix Product Transform** couples the canonical quadratic chirp phase of $\widehat{L}(M)$ with the Rayleigh-normalized Weyl phase factor $\exp(i ξ_M x)$:

$$K_{(M, z)}(t, x) = \frac{1}{\sqrt{2 π i β_M}}\,\exp\!\left(\frac{i}{2 β_M}\left[α_M x^2 - 2 x t + δ_M t^2\right] + i\left(\frac{z^T M z}{z^T z} - 1\right) x\right)$$

Including the singular limit $β_M \to 0$, for any finite aggregatable function $f \in L^1(ℝ) \cap L^2(ℝ)$ and $t \in ℝ$, the **Matrix Product Transform** $\mathcal{M}_{(M, z)}[f](t)$ is defined as:

$$\mathcal{M}_{(M, z)}[f](t) = \begin{cases}
\dfrac{1}{\sqrt{2 π i β_M}} \displaystyle\int_ℝ f(x)\,\exp\!\left(\frac{i}{2 β_M}\left[α_M x^2 - 2 x t + δ_M t^2\right] + i ξ_M x\right) dx & \text{if } β_M \neq 0, \\[12pt]
\dfrac{1}{\sqrt{α_M}}\,\exp\!\left(\dfrac{i γ_M t^2}{2 α_M} + \dfrac{i ξ_M t}{α_M}\right) f\!\left(\dfrac{t}{α_M}\right) & \text{if } β_M = 0.
\end{cases}$$

Equivalently, $\mathcal{M}_{(M, z)}$ acts in the **Extended Metaplectic (Special Affine Fourier / Jacobi) representation** $SL(2, ℝ) \ltimes \mathcal{H}_1(ℝ)$ as frequency modulation by $ξ_M = \frac{z^T M z}{z^T z} - 1$ followed by the Linear Canonical Transform $\mathcal{L}_{\widehat{L}(M)}$:

$$\mathcal{M}_{(M, z)}[f](t) = \mathcal{L}_{\widehat{L}(M)}\!\left[e^{i ξ_M (\cdot)} f\right](t) = \exp\!\left(i δ_M ξ_M t - \frac{i}{2} β_M δ_M ξ_M^2\right) \mathcal{L}_{\widehat{L}(M)}[f]\big(t - β_M ξ_M\big)$$

---

## Proof That LCT Is a Proper Subclass of MPT ($\text{LCT} \subsetneq \text{MPT}$) ##

### 1. Basepoint-Preserving Embedding $\iota : SL(2, ℝ) \hookrightarrow SL(m, ℝ)$ ($\text{LCT} \subset \text{MPT}$) ###

Fix any dimension $m \ge 4$ and any admissible vector $z = [z_1, \dots, z_m]^T \in ℝ^m$ ($z_3 z_4 \neq 0$). Given **any** Linear Canonical Transform matrix $L = \begin{pmatrix} a_L & b_L \\ c_L & d_L \end{pmatrix} \in SL(2, ℝ)$ ($a_L d_L - b_L c_L = 1$), all tail squares $\sum_{k=3}^{m} z_k^2$ cancel analytically between $z^T \iota(L) z$ and $z^T z$, yielding the cancellation-free shear scalar

$$τ_L = -\frac{(a_L - 1) z_1^2 + (b_L + c_L) z_1 z_2 + (d_L - 1) z_2^2}{z_3 z_4} \in ℝ$$

and the block-unimodular $m \times m$ embedding

$$\iota(L) = \operatorname{diag}\!\left(\begin{pmatrix} a_L & b_L \\ c_L & d_L \end{pmatrix},\; \begin{pmatrix} 1 & τ_L \\ 0 & 1 \end{pmatrix},\; I_{m - 4}\right) \in SL(m, ℝ)$$

Note that at $L = I_2$, $τ_{I_2} = 0$ and $\iota(I_2) = I_m$. For every $L \in SL(2, ℝ)$:
1. $\det(\iota(L)) = (a_L d_L - b_L c_L) \cdot (1 \cdot 1 - τ_L \cdot 0) \cdot 1 = 1$,
2. $Δ_2(\iota(L)) = a_L d_L - b_L c_L = 1 > 0 \implies \widehat{L}(\iota(L)) = L$, and
3. $z^T \iota(L) z - z^T z = \left[(a_L - 1) z_1^2 + (b_L + c_L) z_1 z_2 + (d_L - 1) z_2^2\right] + τ_L z_3 z_4 = 0 \implies ρ_{\iota(L)} = 1,\; ξ_{\iota(L)} = 0$.

Substituting $\widehat{L}(\iota(L)) = L$ and $ξ_{\iota(L)} = 0$ into $\mathcal{M}_{(\iota(L), z)}[f](t)$ gives **exact pointwise equality** across both the $b_L \neq 0$ and $b_L = 0$ branches:

$$\mathcal{M}_{(\iota(L), z)}[f](t) \equiv \mathcal{L}_L[f](t) \qquad \forall\, L \in SL(2, ℝ),\; \forall\, f \in L^1(ℝ) \cap L^2(ℝ),\; \forall\, t \in ℝ$$

### 2. Strict Proper Inclusion ($\text{LCT} \neq \text{MPT}$) ###

Whenever $z^T M z \neq z^T z$ ($ξ_M \neq 0$) and $β_M \neq 0$, evaluating $\mathcal{M}_{(M, z)}$ on a centered Gaussian $f(x) = \mathcal{N}(0, σ^2)(x)$ gives modulus

$$\big|\mathcal{M}_{(M, z)}[\mathcal{N}(0, σ^2)](t)\big| = \frac{1}{\sqrt{2 π \sqrt{β_M^2 + α_M^2 σ^4}}}\,\exp\!\left(-\frac{σ^2 (t - β_M ξ_M)^2}{2\left(β_M^2 + α_M^2 σ^4\right)}\right)$$

whose unique global maximum occurs at **$t_* = β_M ξ_M \neq 0$**, whereas $\big|γ\,\mathcal{L}_A[\mathcal{N}(0, σ^2)](t)\big|$ is strictly even in $t$ and peaks uniquely at **$t = 0$** for every $A \in SL(2, ℝ)$ and $γ \in ℂ \setminus \{0\}$. Hence $\text{LCT} \subsetneq \text{MPT}$.

---

## Operational Properties ##

### Linearity ###

For any complex scalars $u, v \in ℂ$ and functions $f, g \in L^1(ℝ) \cap L^2(ℝ)$:

$$\mathcal{M}_{(M, z)}[u f + v g](t) = u\,\mathcal{M}_{(M, z)}[f](t) + v\,\mathcal{M}_{(M, z)}[g](t)$$

### Unitarity and Exact Inversion ###

Because multiplication by $e^{i ξ_M x}$ is unitary on $L^2(ℝ)$ and $\mathcal{L}_{\widehat{L}(M)}$ is unitary on $L^2(ℝ)$, their composition $\mathcal{M}_{(M, z)}$ extends uniquely to a **unitary operator on $L^2(ℝ)$** (**Parseval / Plancherel identity**):

$$\big\langle \mathcal{M}_{(M, z)}[f],\, \mathcal{M}_{(M, z)}[g] \big\rangle_{L^2} = \langle f, g \rangle_{L^2}, \qquad \big\|\mathcal{M}_{(M, z)}[f]\big\|_{L^2} = \|f\|_{L^2}$$

Consequently $\mathcal{M}_{(M, z)}^{-1} = \mathcal{M}_{(M, z)}^*$, giving the exact closed-form inversion formula (for $β_M \neq 0$):

$$f(x) = \mathcal{M}_{(M, z)}^{-1}[F](x) = \int_ℝ \overline{K_{(M, z)}(t, x)}\,F(t)\,dt = \frac{e^{-i ξ_M x}}{\sqrt{-2 π i β_M}} \int_ℝ F(t)\,\exp\!\left(-\frac{i}{2 β_M}\left[α_M x^2 - 2 x t + δ_M t^2\right]\right) dt$$

and $f(x) = \sqrt{α_M}\,\exp\!\left(-\frac{i}{2} α_M γ_M x^2 - i ξ_M x\right) F(α_M x)$ when $β_M = 0$.

### Differentiation and Coordinate Multiplication ###

Integrating by parts against $K_{(M, z)}(t, x)$ and using $α_M δ_M - β_M γ_M = 1$ yields:

- **Spatial Differentiation ($f'(x)$ and $f^{(n)}(x)$):**

  $$\mathcal{M}_{(M, z)}\big[f'(x)\big](t) = \left(α_M \frac{∂}{∂t} - i γ_M t - i ξ_M\right) \mathcal{M}_{(M, z)}[f](t), \qquad \mathcal{M}_{(M, z)}\big[f^{(n)}(x)\big](t) = \left(α_M \frac{∂}{∂t} - i γ_M t - i ξ_M\right)^n \mathcal{M}_{(M, z)}[f](t)$$

- **Coordinate Multiplication ($x f(x)$):**

  $$\mathcal{M}_{(M, z)}\big[x f(x)\big](t) = \left(i β_M \frac{∂}{∂t} + δ_M t\right) \mathcal{M}_{(M, z)}[f](t)$$

When $z^T M z = z^T z$ ($ξ_M = 0$), both identities reduce identically to the LCT operational rules in [LinearCanonicalTransform.md](LinearCanonicalTransform.md).

### Convolution Theorem ###

For $β_M \neq 0$, define the chirp-modulated convolution operator $*_M$:

$$(f *_M g)(x) = \frac{1}{\sqrt{2 π i β_M}}\,e^{-\frac{i α_M x^2}{2 β_M}} \int_ℝ f(τ)\,g(x - τ)\,e^{-\frac{i α_M}{β_M} τ (x - τ)}\,dτ$$

Because the Weyl factor $e^{i ξ_M x} = e^{i ξ_M τ}\,e^{i ξ_M (x - τ)}$ distributes multiplicatively across $τ$ and $x - τ$, $\mathcal{M}_{(M, z)}$ satisfies the exact **Matrix Product Convolution Theorem**:

$$\mathcal{M}_{(M, z)}[f *_M g](t) = e^{-\frac{i δ_M t^2}{2 β_M}}\,\mathcal{M}_{(M, z)}[f](t)\,\mathcal{M}_{(M, z)}[g](t)$$

---

## Closed-Form and Fast Analytical Integrals ##

### Gaussian Density $\mathcal{N}(μ, σ^2)$ ###

For $f(x) = \frac{1}{\sqrt{2 π}\,σ} \exp\!\left(-\frac{(x - μ)^2}{2 σ^2}\right)$ with variance $v = σ^2 > 0$ and $β_M \neq 0$, setting $t_{\text{eff}} = t - β_M ξ_M$ and $c_{β_M} = \frac{1}{\sqrt{2 π i β_M}} = \frac{1 - i \operatorname{sgn}(β_M)}{2\sqrt{π |β_M|}}$ yields the **exact $O(1)$ cancellation-free closed form**:

$$\mathcal{M}_{(M, z)}\!\left[\mathcal{N}(μ, σ^2)\right](t) = \frac{c_{β_M}}{\sqrt{1 - i \frac{α_M}{β_M} v}}\,\exp\!\left(-\frac{v (α_M μ - t_{\text{eff}})^2}{2\left(β_M^2 + α_M^2 v^2\right)} + i \left[\frac{α_M μ^2 - 2 μ t_{\text{eff}} + δ_M t^2}{2 β_M} - \frac{α_M v^2 (α_M μ - t_{\text{eff}})^2}{2 β_M \left(β_M^2 + α_M^2 v^2\right)}\right]\right)$$

(At $β_M = 0$, $\mathcal{M}_{(M, z)}[\mathcal{N}(μ, v)](t) = \frac{1}{\sqrt{2 π α_M v}}\,\exp\!\left(-\frac{(t/α_M - μ)^2}{2 v} + i\left[\frac{γ_M t^2}{2 α_M} + \frac{ξ_M t}{α_M}\right]\right)$.)

### Normal Inverse Gaussian (NIG) Density ###

For the Generalized Hyperbolic NIG density $f_h(x)$ ($λ = -\frac{1}{2}$) with location $μ \in ℝ$, scale $σ > 0$, tail heaviness $α > 0$, skewness $β \in (-α, α)$, and $γ = \sqrt{α^2 - β^2}$:

- **Chirp-Free Fast Path ($α_M = 0, β_M \neq 0$):** Evaluates in **$O(1)$ elementary closed form** at shifted frequency $u = ξ_M - \frac{t}{β_M}$:

  $$\mathcal{M}_{(M, z)}[f_h](t) = c_{β_M}\,\exp\!\left(\frac{i δ_M t^2}{2 β_M} + i μ u + σ \left(γ - \sqrt{γ^2 + u^2 - 2 i β u}\right)\right)$$

- **General Symplectic Case ($α_M \neq 0, β_M \neq 0$):** Exploits linearity of $\mathcal{M}_{(M, z)}$ over the Inverse Gaussian subordinator $v > 0$, evaluating the conditional Gaussian closed form across 16 symmetric Gauss-Hermite node pairs $v(\pm z_q)$:

  $$\mathcal{M}_{(M, z)}[f_h](t) = \int_{-\infty}^{\infty} \mathcal{M}_{(M, z)}\!\left[\mathcal{N}\!\left(μ + β v(q),\; v(q)\right)\right](t)\left(1 + \frac{q}{\sqrt{q^2 + 4 σ γ}}\right) \frac{e^{-q^2 / 2}}{\sqrt{2 π}}\,dq$$

---

## Matrix Product Packet ##

Consider a sequence of $n = 7$ unimodular matrices $\{M_0, \ldots, M_{n-1}\} \subset SL(m, ℝ)$ ($m = 16$) paired with the degree-16 binomial vector $z = [z_1, \ldots, z_{16}]^T \in ℝ^{16}$ ($a = 1.0, b = 0.0625 = \frac{1}{16}$, $z_k = \binom{16}{k} a^{16-k} b^k$, $\|z\|_2^2 \approx 1.2392$), generated from an $SL(16, ℝ)$ Iwasawa $K A N$ dictionary $M_j = K_j\,A_j\,N_j$ subject to two compile-time conditioning guardrails:

1. **Symplectic Minor, Skew-Symmetric, and Null-Cone Non-Degeneracy Guardrail:** Each $M_j = S_j + K_j^{\text{skew}}$ must have a well-conditioned positive leading $2 \times 2$ minor $Δ_2(M_j) \ge 0.25$, symmetric dominance, and non-orthogonality to $S_j z$:

   $$Δ_2(M_j) \ge 0.25, \qquad \|S_j\|_F^2 \ge 1.5\,\big\|K_j^{\text{skew}}\big\|_F^2, \qquad \frac{|z^T M_j z|}{\|z\|_2\,\|S_j z\|_2} \ge 0.35$$

2. **Multi-Scale Canonical Passband and Rayleigh-Normalized Weyl Guardrail:** Each canonical frequency scale $ν_j = -\frac{1}{β_{M_j}}$ must lie inside the informative slow-scale passband $[0.25, 3.00]$ with pairwise separated magnitudes, alternating chiral signs, and non-zero Rayleigh-normalized Weyl displacement $ξ_{M_j} = \frac{z^T M_j z}{z^T z} - 1$:

   $$0.25 \le |ν_0| < |ν_1| < \cdots < |ν_{n-1}| \le 3.00, \qquad |ν_{j+1}| - |ν_j| \ge 0.30, \qquad \operatorname{sgn}(ν_j) = (-1)^j, \qquad |ξ_{M_j}| \ge 0.10$$

All transforms are evaluated in units of the shared slow-window standard deviation $s > 0$ ($N_s = 360$), replacing $f_k$ by $f_k^{(s)}(u) = s\,f_k(s u)$ and $x_k$ by $x_k / s$. For $m_{\text{rows}} = n + 1 = 8$ rows and $n = 7$ columns, the **Matrix Product Packet** assembles the overdetermined $m_{\text{rows}} \times n$ stride-$n$ block system in $\boldsymbol{α} = (α_0, \ldots, α_{n-1})^T \in ℂ^n$:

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

#### Inference and Continuous Transform State at $m_{\text{rows}} n + 1$ ####

Solving $X \boldsymbol{α} \approx \mathbf{y}$ ($X_{r, j} = \mathcal{M}_{(M_j, z)}[f_{rn + j}](x_{rn + j})$, $y_r = \mathcal{F}[f_{(r+1)n - 1}](x_{(r+1)n})$) via column-pivoted Householder QR decomposition yields the coefficient of determination:

$$R^2 = 1 - \frac{\Vert X\boldsymbol{α} - \mathbf{y} \Vert_2^2}{\Vert \mathbf{y} - \bar{y}\mathbf{1} \Vert_2^2}$$

- **Strict Binary Coherence Mask:** When $R^2 > 0.95$, the trailing return distributions are validated as phase-coherent across the joint symplectic-chirp and Rayleigh-normalized Weyl-shifted basis $\{M_0, \ldots, M_{n-1}\}$, and directional output at bar $m_{\text{rows}} n + 1$ is gated by the tail probability $p = \int_{-\infty}^{x_{m_{\text{rows}} n}} f_{m_{\text{rows}} n - 1}(ξ)\,dξ$ ($p > 0.95 \implies \text{LONG}$, $p < 0.05 \implies \text{SHORT}$, otherwise $\text{IDLE}$; evaluated via closed-form $\Phi$ for Gaussian and Bessel-free 16-pair Gauss-Hermite subordinator quadrature for NIG). Bars in warmup or with $R^2 \le 0.95$ are strictly masked to `IDLE`.
- **Continuous Transform State (Emitted on Every Solved Bar):** In addition to the binary mask, every solved bar exports $(p,\; R^2,\; \hat{r}_{t+1},\; \bar{\xi},\; \bar{\nu},\; d_{\boldsymbol{\alpha}})$:
  1. **Forward Fourier Return Forecast ($\hat{r}_{t+1}$, `predicted_return`):** Synthesizes $\hat{y}_{\text{fwd}} = \sum_{j=0}^{n-1} \alpha_j \mathcal{M}_{(M_j, z)}[f_{m_{\text{rows}}n - n + 1 + j}](x_{m_{\text{rows}}n - n + 1 + j})$ and analytically inverts $\mathcal{F}[f_{m_{\text{rows}}n}](\hat{x}_{t+1}) \approx \hat{y}_{\text{fwd}}$.
  2. **Energy-Weighted Weyl Bias ($\bar{\xi}$, `weyl_bias`):** $\bar{\xi} = \frac{\sum_{j=0}^{n-1} |\alpha_j|^2 \xi_{M_j}}{\sum_{j=0}^{n-1} |\alpha_j|^2}$ capturing active phase-space drift asymmetry (downstream trading engines causally center $\bar{\xi}$ per symbol to remove the dictionary's static negative baseline).
  3. **Canonical Spectral Centroid ($\bar{\nu}$, `spectral_centroid`):** $\bar{\nu} = \frac{\sum_{j=0}^{n-1} |\alpha_j|^2 |\nu_j|}{\sum_{j=0}^{n-1} |\alpha_j|^2}$ measuring active frequency scale across the passband $[0.25, 3.00]$.
  4. **Structural-Break Drift ($d_{\boldsymbol{\alpha}}$, `coeff_drift`):** Per-symbol relative norm change $\frac{\|\boldsymbol{\alpha}_t - \boldsymbol{\alpha}_{t-1}\|_2}{\|\boldsymbol{\alpha}_{t-1}\|_2}$.
