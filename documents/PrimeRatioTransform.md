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

   Every entry $y_i$ is therefore strictly positive, finite, and bounded away from both underflow and IEEE-754 overflow across practical dimensions (e.g., for $m = 16$ using $ℙ_{19} = \{2, 3, \dots, 71\}$, $y_i \in [0.0109,\; 3059.69]$ and $\|y\|_2 \approx 3853.86$).

2. **Veronese Symmetry Breaking via Unique Prime Factorization:** In the classical binomial vector $z_i = \binom{m}{i} a^{m-i} b^i$, unbinomialized entries follow a constant geometric ratio $\frac{z_i / \binom{m}{i}}{z_{i-1} / \binom{m}{i-1}} = \frac{b}{a}$ along a 1D Veronese curve. In $y$, each entry $y_i$ carries a unique prime support $\{p_i, p_{i+1}, p_{i+2}, p_{i+3}\}$ by the Fundamental Theorem of Arithmetic, eliminating algebraic power dependencies across coordinates.

3. **Twin-Prime Interior Mode Localization & Subspace Decoupling ($m = 16$):** By the Prime Number Theorem, $\frac{p_i}{p_{i+1}} = 1 - \frac{p_{i+1} - p_i}{p_{i+1}} \to 1$, while $\binom{m}{i}$ peaks near $i \approx m/2$ and prime gaps $g_k = p_{k+1} - p_k$ modulate individual modes (twin-prime pairs $(29, 31)$ and $(41, 43)$ amplify $y_7 = 1647.91$ and $y_9 = 3059.69$, whereas gap-$6$ pairs $(23, 29)$ and $(31, 37)$ dip $y_8 = 489.21$). At $m = 16$, **$98.3\%$ of $\|y\|_2^2$ resides in interior modes $y_4, \dots, y_{12}$**, while $(y_1, y_2) = (0.0109, 5.9049)$ carry $0.00023\%$ of $\|y\|_2^2$ (still $14$ orders of magnitude above machine epsilon). Consequently, the leading $2 \times 2$ canonical block $\widehat{L}(M)$ and the interior quadratic form $y^T M y$ act on **nearly orthogonal subspaces** of $SL(m, ℝ)$.

---

## Why Rayleigh Normalization Is Essential for $Y$ ##

Because $\binom{m}{m/2} \sim \frac{2^m}{\sqrt{π m / 2}}$ grows exponentially while $y_0 = \left(\frac{p_2}{p_3}\right)^m = \left(\frac{5}{7}\right)^m$ decays exponentially, the unnormalized ratio $\frac{\|y\|_2^2}{y_0}$ reaches $3.23 \times 10^9$ at $m = 16$ — which would drive Gaussian envelopes $\exp(-\frac{1}{2} β_M^2 ξ^2)$ to floating-point zero if $y_0$ were used in the denominator.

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

Given **any** $L = \begin{pmatrix} a_L & b_L \\ c_L & d_L \end{pmatrix} \in SL(2, ℝ)$ ($a_L d_L - b_L c_L = 1$), because $y_3 y_4 > 0$ (specifically $y_3 y_4 \approx 1083.79$ at $m = 16$, whereas $y_1^2 + y_2^2 \approx 34.87$), all large interior prime-ratio squares $\sum_{k=3}^{m} y_k^2$ cancel identically in $y^T \iota_y(L) y - y^T y$, giving the tiny, well-conditioned shear parameter:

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
