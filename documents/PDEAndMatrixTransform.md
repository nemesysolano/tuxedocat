# Coupled Wave-Packet PDE and Matrix Product Transform (Formulation C) #

We construct a unified integral-differential trading filter — **Formulation C** — that couples a pruned **4-term linear Telegrapher / Fokker–Planck PDE core** in the Extended Metaplectic transform domain with a multi-scale **$SL(m, ℝ)$ wave-packet basis** against a **chirp-free forward target transform** on the right-hand side.

Formulation C is a strict mathematical superset of the standalone PDE formulations (**Formulations A and B** in [scratchpad.md](scratchpad.md)) as well as every existing integral-transform packet filter in the system:

- the **Linear Canonical Transform (LCT) Packet** (`*-general`, [LinearCanonicalTransform.md](LinearCanonicalTransform.md)),
- the **Matrix Product Transform (MPT) Packet** (`*-matrix-product`, [MatrixProductTransform.md](MatrixProductTransform.md)), and
- the **Prime Ratio Transform (PRT) Packet** (`*-prime-ratio`, [PrimeRatioTransform.md](PrimeRatioTransform.md)).

Because a single Formulation C solver jointly captures both **local probability-density propagation** (inertia, damping, diffusion, and skew-drift) and **multi-scale phase-space coherence** (symplectic chirps and Rayleigh-normalized Heisenberg–Weyl displacements), it can replace multiple separate transform filters to reduce total computation and I/O overhead while preserving drop-in compatibility with the continuous 6-field transform-state interface (`p`, `r_squared`, `predicted_return`, `weyl_bias`, `spectral_centroid`, `coeff_drift`).

We first establish the shared operator framework over a generic non-zero contraction vector $v \in ℝ^m \setminus \{\mathbf{0}\}$, then present the complete specification and explicit equation systems for:

1. **The General Case** based on [MatrixProductTransform.md](MatrixProductTransform.md) ($v = z \in ℝ^{16}$, $M_j \in SL(16, ℝ)$, $n = 7$), and
2. **The Specialization Case** based on [PrimeRatioTransform.md](PrimeRatioTransform.md) ($v = y \in ℝ_{>0}^{20}$, $M_j \in SL(20, ℝ)$, $n = 9$ and compact $n = 7$).

---

## 1. Slow-Scale Standardization and the Pruned Linear PDE Core ##

Let $r_k = \log(P_k / P_{k-1})$ be the daily log return at bar $k$ and let $f_k(r)$ denote the trailing return probability density function (Gaussian $\mathcal{N}$ or Hyperbolic Normal Inverse Gaussian $\text{NIG}$ with $\lambda = -\frac{1}{2}$) estimated from information available through bar $k$.

### Slow-Scale Coordinate Normalization ###

Evaluating spatial derivatives $δ_r f_k$ and $δ_{rr} f_k$ directly in raw daily return units ($\sigma \sim 0.015$) creates scale spreads exceeding $\sigma^{-4} \sim 10^7$ across PDE terms. Following [MatrixProductTransform.md](MatrixProductTransform.md) and [PrimeRatioTransform.md](PrimeRatioTransform.md), we standardize returns and densities by the shared trailing slow-window standard deviation $s > 0$ ($N_s = 360$):

$$x_k = \frac{r_k}{s}, \qquad u_k(x) \equiv f_k^{(s)}(x) = s\,f_k(s x), \qquad δ_x u_k(x) = s^2\,δ_r f_k(s x), \qquad δ_{xx} u_k(x) = s^3\,δ_{rr} f_k(s x)$$

In standardized units, $x_k = \mathcal{O}(1)$ and every density and spatial derivative term remains $\mathcal{O}(1)$ across low-volatility and high-volatility regimes.

### Eulerian Backward Time Differences ###

For any fixed evaluation coordinate $x \in ℝ$, define the causal Eulerian first and second backward time differences of the density sequence $\{u_k\}$:

$$Δ_t u_k(x) = u_k(x) - u_{k-1}(x), \qquad Δ_t^2 u_k(x) = u_k(x) - 2 u_{k-1}(x) + u_{k-2}(x)$$

Holding the evaluation coordinate $x$ fixed across $u_k, u_{k-1}, u_{k-2}$ represents the true partial time derivative $δ_t u(x, t)$ rather than a convective jump across shifting coordinates. Crucially, because any fixed integral operator $ℳ_{(M_0, v)}$ is linear and time-independent, **Eulerian time differences commute identically with $ℳ_{(M_0, v)}$**:

$$ℳ_{(M_0, v)}\!\big[Δ_t u_k\big](x) = ℳ_{(M_0, v)}[u_k](x) - ℳ_{(M_0, v)}[u_{k-1}](x)$$

$$ℳ_{(M_0, v)}\!\big[Δ_t^2 u_k\big](x) = ℳ_{(M_0, v)}[u_k](x) - 2\,ℳ_{(M_0, v)}[u_{k-1}](x) + ℳ_{(M_0, v)}[u_{k-2}](x)$$

### Pruned 4-Term Linear PDE Operator ###

Starting from the 12-term augmented wave equation in [Augmented-Non-Linear-Wave-Packet.md](Augmented-Non-Linear-Wave-Packet.md), we prune terms that introduce algebraic tautologies ($\frac{δ_x u}{u} = -\frac{x - \mu}{\sigma^2}$ for Gaussian $u$), tail-singular explosions ($\frac{δ_{xx} u}{u}$, $\log(u^2)\cos(u)$ as $u \to 0^+$), or non-linearities that break exact operator linearization under $ℳ$ ($(u_x)^2$, $u\,u_x$, $u^2$, $u^3$, $\|u\|\sin^2(u)$). This yields the well-conditioned **4-term linear Telegrapher / Fokker–Planck operator**:

$$\mathcal{D}_{\boldsymbol{\theta}}[u_k](x) = A\,Δ_t^2 u_k(x) + B\,Δ_t u_k(x) + C\,δ_{xx} u_k(x) + D\,δ_x u_k(x), \qquad \boldsymbol{\theta} = \begin{pmatrix} A \\ B \\ C \\ D \end{pmatrix}$$

Each coefficient carries direct physical and market-regime meaning:

| Coefficient | Term | Physical / Market Role | Stability Regime |
| :---: | :---: | :--- | :--- |
| $A$ | $Δ_t^2 u$ | Second-order density inertia / oscillatory momentum | $A > 0$ (hyperbolic wave) or $A = 0$ (parabolic diffusion) |
| $B$ | $Δ_t u$ | Damping / mean-reversion rate of density shocks | $\operatorname{Re}(B) \le 0$ (damped, non-explosive) |
| $C$ | $δ_{xx} u$ | Volatility diffusion / dispersion | $\operatorname{Re}(C) > 0$ (forward well-posed diffusion) |
| $D$ | $δ_x u$ | Convective drift / skew-advection | Signed directional drift velocity |

---

## 2. Exact $ℳ$-Domain Differential Operators ##

Given any unimodular matrix $M \in SL(m, ℝ)$ ($m \ge 4$) with positive leading $2 \times 2$ minor $Δ_2(M) = M_{00} M_{11} - M_{01} M_{10} > 0$ and any non-zero contraction vector $v \in ℝ^m \setminus \{\mathbf{0}\}$ with $v^T M v \neq 0$, recall from [MatrixProductTransform.md](MatrixProductTransform.md) and [PrimeRatioTransform.md](PrimeRatioTransform.md) the induced symplectic block and Rayleigh-normalized Heisenberg–Weyl shift:

$$\widehat{L}(M) = \frac{1}{\sqrt{Δ_2(M)}} \begin{pmatrix} M_{00} & M_{01} \\ M_{10} & M_{11} \end{pmatrix} = \begin{pmatrix} \alpha_M & \beta_M \\ \gamma_M & \delta_M \end{pmatrix} \in SL(2, ℝ), \qquad \xi_{(M, v)} = \frac{v^T M v}{v^T v} - 1 \in ℝ$$

For $\beta_M \neq 0$ and $c_{\beta_M} = \frac{1}{\sqrt{2\pi i \beta_M}} = \frac{1 - i\operatorname{sgn}(\beta_M)}{2\sqrt{\pi |\beta_M|}}$, the unitary Extended Metaplectic transform is:

$$ℳ_{(M, v)}[f](t) = c_{\beta_M} \int_{ℝ} f(x)\,\exp\!\left(\frac{i}{2\beta_M}\left[\alpha_M x^2 - 2 x t + \delta_M t^2\right] + i \xi_{(M, v)} x\right) dx$$

### Exact Spatial Differentiation Identity ###

Fix a PDE anchor matrix $M_{\text{pde}} \in SL(m, ℝ)$ with symplectic block $(\alpha_0, \beta_0, \gamma_0, \delta_0)$ ($\beta_0 \neq 0$) and Weyl shift $\xi_0 = \xi_{(M_{\text{pde}}, v)}$. Integrating by parts against the kernel $K_{(M_{\text{pde}}, v)}(t, x)$ yields the exact differential intertwining identity:

$$ℳ_{(M_{\text{pde}}, v)}\!\big[δ_x f\big](t) = \Lambda_0\,ℳ_{(M_{\text{pde}}, v)}[f](t), \qquad ℳ_{(M_{\text{pde}}, v)}\!\big[δ_{xx} f\big](t) = \Lambda_0^2\,ℳ_{(M_{\text{pde}}, v)}[f](t)$$

where $\Lambda_0 = \alpha_0 \frac{δ}{δ t} - i\gamma_0 t - i\xi_0$. Applying $ℳ_{(M_{\text{pde}}, v)}$ to the 4-term linear PDE operator $\mathcal{D}_{\boldsymbol{\theta}}[u_k]$ therefore produces a purely complex-valued linear combination of four transform-domain observables at bar $k$ and standardized coordinate $t = x_k$:

$$ℳ_{(M_{\text{pde}}, v)}\!\big[\mathcal{D}_{\boldsymbol{\theta}}[u_k]\big](x_k) = A\,ℳ_{(M_{\text{pde}}, v)}[Δ_t^2 u_k](x_k) + B\,ℳ_{(M_{\text{pde}}, v)}[Δ_t u_k](x_k) + C\,ℳ_{(M_{\text{pde}}, v)}[δ_{xx} u_k](x_k) + D\,ℳ_{(M_{\text{pde}}, v)}[δ_x u_k](x_k)$$

### Closed-Form Evaluation for Gaussian Densities ###

For a standardized Gaussian density $u(x) = \mathcal{N}(\mu, \sigma^2)(x)$ with variance $\sigma^2 > 0$, let $t_{\text{eff}} = t - \beta_0 \xi_0$ and let $G(t) = ℳ_{(M_{\text{pde}}, v)}[\mathcal{N}(\mu, \sigma^2)](t)$ be its exact $O(1)$ cancellation-free transform from [MatrixProductTransform.md](MatrixProductTransform.md). Applying $\Lambda_0$ and $\Lambda_0^2$ analytically (and simplifying via $\alpha_0 \delta_0 - \beta_0 \gamma_0 = 1$) yields **exact $O(1)$ algebraic multipliers**:

$$q_1(t;\, \mu, \sigma^2) = \frac{i\,(t_{\text{eff}} - \alpha_0 \mu)}{\beta_0 - i \alpha_0 \sigma^2}, \qquad q_2(t;\, \mu, \sigma^2) = q_1(t;\, \mu, \sigma^2)^2 + \frac{i\,\alpha_0}{\beta_0 - i \alpha_0 \sigma^2}$$

$$ℳ_{(M_{\text{pde}}, v)}\!\big[δ_x \mathcal{N}(\mu, \sigma^2)\big](t) = q_1(t;\, \mu, \sigma^2)\,G(t), \qquad ℳ_{(M_{\text{pde}}, v)}\!\big[δ_{xx} \mathcal{N}(\mu, \sigma^2)\big](t) = q_2(t;\, \mu, \sigma^2)\,G(t)$$

Notice that $\beta_0 \neq 0$ and $\sigma^2 > 0$ guarantee $|\beta_0 - i\alpha_0 \sigma^2| = \sqrt{\beta_0^2 + \alpha_0^2 \sigma^4} \ge |\beta_0| > 0$, so both multipliers are unconditionally finite and cancellation-free.

### Closed-Form and Quadrature Evaluation for Hyperbolic NIG Densities ###

For a standardized Normal Inverse Gaussian density $u(x) = \text{NIG}(\mu, \sigma, \alpha, \beta)(x)$ ($\lambda = -\frac{1}{2}$, $\gamma = \sqrt{\alpha^2 - \beta^2}$):

1. **Chirp-Free PDE Anchor Fast Path ($\alpha_0 = 0, \beta_0 \neq 0$ — Recommended for Production Speed):**
   When $\alpha_0 = 0$, the Gaussian multipliers become completely independent of $(\mu, \sigma^2)$:

   $$q_1(t) = \frac{i\,t_{\text{eff}}}{\beta_0}, \qquad q_2(t) = -\frac{t_{\text{eff}}^2}{\beta_0^2}$$

   Pulling $q_1(t)$ and $q_2(t)$ outside the Inverse Gaussian subordinator integral yields **exact $O(1)$ elementary closed forms for NIG with zero numerical quadrature**:

   $$ℳ_{(M_{\text{pde}}, v)}[δ_x u](t) = \frac{i\,t_{\text{eff}}}{\beta_0}\,ℳ_{(M_{\text{pde}}, v)}[u](t), \qquad ℳ_{(M_{\text{pde}}, v)}[δ_{xx} u](t) = -\frac{t_{\text{eff}}^2}{\beta_0^2}\,ℳ_{(M_{\text{pde}}, v)}[u](t)$$

   where $ℳ_{(M_{\text{pde}}, v)}[u](t) = c_{\beta_0} \exp\!\left(\frac{i \delta_0 t^2}{2\beta_0} + i\mu\omega + \sigma\!\left(\gamma - \sqrt{\gamma^2 + \omega^2 - 2i\beta\omega}\right)\right)$ at $\omega = \xi_0 - \frac{t}{\beta_0}$.

2. **General Symplectic PDE Anchor ($\alpha_0 \neq 0, \beta_0 \neq 0$, e.g., $M_{\text{pde}} = M_0$):**
   By linearity of $ℳ_{(M_{\text{pde}}, v)}$ over the Inverse Gaussian subordinator $v_q = v(q) > 0$, the exact spatial derivatives reuse the same 16 symmetric Gauss-Hermite node pairs $v(\pm z_q)$ already evaluated for $M_0$:

   $$ℳ_{(M_{\text{pde}}, v)}[δ_x^d u](t) = \int_{-\infty}^{\infty} q_d\!\big(t;\, \mu + \beta v(q),\, v(q)\big)\,ℳ_{(M_{\text{pde}}, v)}\!\big[\mathcal{N}(\mu + \beta v(q),\, v(q))\big](t)\!\left(1 + \frac{q}{\sqrt{q^2 + 4\sigma\gamma}}\right)\frac{e^{-q^2/2}}{\sqrt{2\pi}}\,dq \quad (d \in \{1, 2\})$$

---

## 3. Chirp-Free Forward Target Right-Hand Side ($ℳ_{(M_{\text{rhs}}, v)}$) ##

Setting a coupled PDE + wave-packet equation equal to $0$ admits the trivial null solution $(\boldsymbol{\theta}, \boldsymbol{\alpha}) = \mathbf{0}$. Placing a **forward-evaluated, chirp-free** transform $ℳ_{(M_{\text{rhs}}, v)}[u_{k}](x_{k+1})$ on the right-hand side makes the system strictly inhomogeneous, strictly causal (predicting $x_{k+1}$ from densities known at bar $k$), unconditionally bounded, and analytically invertible back to an expected next-bar return $\hat{r}_{t+1}$.

Choose a unimodular target matrix $M_{\text{rhs}} \in SL(m, ℝ)$ whose leading $2 \times 2$ block is **chirp-free**:

$$\widehat{L}(M_{\text{rhs}}) = \begin{pmatrix} 0 & \beta_{\text{rhs}} \\ -\beta_{\text{rhs}}^{-1} & 0 \end{pmatrix} \in SL(2, ℝ), \qquad \alpha_{\text{rhs}} = \delta_{\text{rhs}} = 0, \quad \beta_{\text{rhs}} \neq 0$$

with Rayleigh-normalized Weyl shift $\xi_{\text{rhs}} = \frac{v^T M_{\text{rhs}} v}{v^T v} - 1 \in ℝ$. Setting the shifted frequency $\omega = \xi_{\text{rhs}} - \frac{x_{k+1}}{\beta_{\text{rhs}}}$ and $c_{\beta_{\text{rhs}}} = \frac{1}{\sqrt{2\pi i \beta_{\text{rhs}}}}$, the target entry $b_k = ℳ_{(M_{\text{rhs}}, v)}[u_k](x_{k+1})$ evaluates in **$O(1)$ closed form for both density families**:

- **Gaussian $u_k = \mathcal{N}(\mu_k, \sigma_k^2)$:**

  $$b_k = ℳ_{(M_{\text{rhs}}, v)}[u_k](x_{k+1}) = c_{\beta_{\text{rhs}}}\,\exp\!\left(i \mu_k \omega - \frac{1}{2}\sigma_k^2 \omega^2\right)$$

- **Hyperbolic NIG $u_k = \text{NIG}(\mu_k, \sigma_k, \alpha_k, \beta_k)$ ($\gamma_k = \sqrt{\alpha_k^2 - \beta_k^2}$):**

  $$b_k = ℳ_{(M_{\text{rhs}}, v)}[u_k](x_{k+1}) = c_{\beta_{\text{rhs}}}\,\exp\!\left(i \mu_k \omega + \sigma_k\!\left(\gamma_k - \sqrt{\gamma_k^2 + \omega^2 - 2 i \beta_k \omega}\right)\right)$$

Key analytical properties of $b_k$:

1. **Unconditional Boundedness:** For every $x_{k+1} \in ℝ$, $|b_k| \le \frac{1}{\sqrt{2\pi |\beta_{\text{rhs}}|}}$ — eliminating extreme-return blowups.
2. **Asymmetric Return Focus:** $|b_k|$ peaks at $x_* = \beta_{\text{rhs}} \xi_{\text{rhs}}$ rather than symmetrically at $0$, allowing $M_{\text{rhs}}$ to tilt sensitivity toward either tail.
3. **Exact Classical Fourier Limit:** Choosing $M_{\text{rhs}} = \iota_v(J_2)$ where $J_2 = \begin{pmatrix} 0 & 1 \\ -1 & 0 \end{pmatrix}$ sets $\beta_{\text{rhs}} = 1$ and $\xi_{\text{rhs}} = 0$, recovering $ℳ_{(\iota_v(J_2), v)}[u_k](x_{k+1}) \equiv \mathcal{F}[u_k](x_{k+1})$ identically.
4. **Zero-Quadrature PDE Reuse:** Setting $M_{\text{pde}} = M_{\text{rhs}}$ makes the PDE anchor chirp-free as well ($\alpha_0 = \delta_0 = 0$), so both the PDE block $W$ and the RHS target $\mathbf{b}$ execute in $O(1)$ closed form for both Gaussian and NIG densities.

---

## 4. General Case: Matrix Product PDE Packet ##

The **General Case** specializes the contraction vector to the degree-$m$ binomial vector $v = z \in ℝ^m$ from [MatrixProductTransform.md](MatrixProductTransform.md).

### 4.1 Dictionary, Contraction Vector, and Guardrails ###

Fix dimension $m = 16$ and packet width $n = 7$:

- **Binomial Contraction Vector $z \in ℝ^{16}$:** Generated from $Z = \left[\binom{16}{k} a^{16-k} b^k\right]_{k=0}^{16}$ with $a = 1.0$, $b = 0.0625 = \frac{1}{16}$, dropping $z_0$:

  $$z = [z_1, \dots, z_{16}]^T \in ℝ^{16}, \qquad z_k = \binom{16}{k} a^{16-k} b^k, \qquad \|z\|_2^2 = z^T z \approx 1.2392$$

- **Multi-Scale Packet Dictionary $\{M_0, \dots, M_{n-1}\} \subset SL(16, ℝ)$ ($n = 7$):** Constructed via an $SL(16, ℝ)$ Iwasawa $K A N$ factorization $M_j = K_j A_j N_j$ with Rayleigh-normalized Weyl shifts $\xi_{M_j} = \frac{z^T M_j z}{z^T z} - 1$ and canonical frequency scales $\nu_j = -\frac{1}{\beta_{M_j}}$, subject to the compile-time conditioning guardrails of [MatrixProductTransform.md](MatrixProductTransform.md):

  1. *Symplectic Minor, Symmetric Dominance, and Null-Cone Non-Degeneracy:*

     $$Δ_2(M_j) \ge 0.25, \qquad \|S_j\|_F^2 \ge 1.5\,\big\|K_j^{\text{skew}}\big\|_F^2, \qquad \frac{|z^T M_j z|}{\|z\|_2\,\|S_j z\|_2} \ge 0.35$$

     where $S_j = \frac{1}{2}(M_j + M_j^T)$ and $K_j^{\text{skew}} = \frac{1}{2}(M_j - M_j^T)$.
  2. *Multi-Scale Canonical Passband and Non-Degenerate Weyl Displacement:*

     $$0.25 \le |\nu_0| < |\nu_1| < \cdots < |\nu_{n-1}| \le 3.00, \qquad |\nu_{j+1}| - |\nu_j| \ge 0.30, \qquad \operatorname{sgn}(\nu_j) = (-1)^j, \qquad |\xi_{M_j}| \ge 0.10$$

- **PDE Anchor $M_{\text{pde}} \in SL(16, ℝ)$ and Target $M_{\text{rhs}} \in SL(16, ℝ)$:** $M_{\text{rhs}}$ is chirp-free ($\alpha_{\text{rhs}} = \delta_{\text{rhs}} = 0$, $\beta_{\text{rhs}} \neq 0$, e.g., $M_{\text{rhs}} = \iota_z(J_2)$ for the pure Fourier target or a non-zero-$\xi$ chirp-free $SL(16, ℝ)$ target). Setting $M_{\text{pde}} = M_{\text{rhs}}$ activates the $O(1)$ chirp-free PDE fast path; setting $M_{\text{pde}} = M_0$ couples the PDE operator to the lowest-frequency symplectic chirp.

### 4.2 Coupled Stride-$n$ System of Equations (General MPT Case) ###

For each block row $r = 0, 1, \dots, m_{\text{rows}} - 1$, let $k_r = (r + 1) n - 1$ denote the terminal bar of block $r$ (so block $r$ spans bars $rn, rn+1, \dots, k_r$ and forecasts target bar $k_r + 1 = (r+1)n$). Requiring $k_0 = n - 1 \ge 2$ guarantees that $Δ_t^2 u_{k_0}$ is strictly causal inside the rolling window.

At each row $r \in \{0, \dots, m_{\text{rows}} - 1\}$, Formulation C equates the sum of the local $ℳ$-domain PDE response at bar $k_r$ and the $n$-atom Matrix Product wave packet across block $r$ to the forward chirp-free target at bar $k_r + 1$:

$$
\begin{cases}
\begin{aligned}
&\Big(A\,ℳ_{(M_{\text{pde}}, z)}[Δ_t^2 u_{n-1}](x_{n-1}) + B\,ℳ_{(M_{\text{pde}}, z)}[Δ_t u_{n-1}](x_{n-1}) + C\,ℳ_{(M_{\text{pde}}, z)}[δ_{xx} u_{n-1}](x_{n-1}) + D\,ℳ_{(M_{\text{pde}}, z)}[δ_x u_{n-1}](x_{n-1})\Big) \\
&\qquad + \sum_{j=0}^{n-1} \alpha_j\,ℳ_{(M_j, z)}[u_j](x_j) \;=\; ℳ_{(M_{\text{rhs}}, z)}[u_{n-1}](x_n) \\[8pt]
&\Big(A\,ℳ_{(M_{\text{pde}}, z)}[Δ_t^2 u_{2n-1}](x_{2n-1}) + B\,ℳ_{(M_{\text{pde}}, z)}[Δ_t u_{2n-1}](x_{2n-1}) + C\,ℳ_{(M_{\text{pde}}, z)}[δ_{xx} u_{2n-1}](x_{2n-1}) + D\,ℳ_{(M_{\text{pde}}, z)}[δ_x u_{2n-1}](x_{2n-1})\Big) \\
&\qquad + \sum_{j=0}^{n-1} \alpha_j\,ℳ_{(M_j, z)}[u_{n+j}](x_{n+j}) \;=\; ℳ_{(M_{\text{rhs}}, z)}[u_{2n-1}](x_{2n}) \\[6pt]
&\hspace{4.5cm} \vdots \\[6pt]
&\Big(A\,ℳ_{(M_{\text{pde}}, z)}[Δ_t^2 u_{k_{m_{\text{rows}}-1}}](x_{k_{m_{\text{rows}}-1}}) + B\,ℳ_{(M_{\text{pde}}, z)}[Δ_t u_{k_{m_{\text{rows}}-1}}](x_{k_{m_{\text{rows}}-1}}) + C\,ℳ_{(M_{\text{pde}}, z)}[δ_{xx} u_{k_{m_{\text{rows}}-1}}](x_{k_{m_{\text{rows}}-1}}) + D\,ℳ_{(M_{\text{pde}}, z)}[δ_x u_{k_{m_{\text{rows}}-1}}](x_{k_{m_{\text{rows}}-1}})\Big) \\
&\qquad + \sum_{j=0}^{n-1} \alpha_j\,ℳ_{(M_j, z)}[u_{(m_{\text{rows}}-1)n + j}](x_{(m_{\text{rows}}-1)n + j}) \;=\; ℳ_{(M_{\text{rhs}}, z)}[u_{m_{\text{rows}} n - 1}](x_{m_{\text{rows}} n})
\end{aligned}
\end{cases}
$$

*(Note: Writing $+ \sum_{j=0}^{n-1} \alpha_j ℳ_{(M_j, z)}$ is algebraically equivalent to $- \sum_{j=0}^{n-1} \alpha_j ℳ_{(M_j, z)}$ up to $\boldsymbol{\alpha} \mapsto -\boldsymbol{\alpha}$, and ensures that setting $\boldsymbol{\theta} = \mathbf{0}$ recovers the existing Matrix Product Packet equation verbatim with identical sign.)*

Define the complex PDE block $W \in \mathbb{C}^{m_{\text{rows}} \times 4}$, the complex packet block $P \in \mathbb{C}^{m_{\text{rows}} \times n}$, and the complex target vector $\mathbf{b} \in \mathbb{C}^{m_{\text{rows}}}$:

$$W_{r, :} = \Big[\,ℳ_{(M_{\text{pde}}, z)}[Δ_t^2 u_{k_r}](x_{k_r}),\;\; ℳ_{(M_{\text{pde}}, z)}[Δ_t u_{k_r}](x_{k_r}),\;\; ℳ_{(M_{\text{pde}}, z)}[δ_{xx} u_{k_r}](x_{k_r}),\;\; ℳ_{(M_{\text{pde}}, z)}[δ_x u_{k_r}](x_{k_r})\,\Big]$$

$$P_{r, j} = ℳ_{(M_j, z)}[u_{rn + j}](x_{rn + j}), \qquad b_r = ℳ_{(M_{\text{rhs}}, z)}[u_{k_r}](x_{k_r + 1})$$

Compactly, the system reads $W\boldsymbol{\theta} + P\boldsymbol{\alpha} \approx \mathbf{b}$. It admits two well-posed solving modes depending on whether the PDE coefficients are constrained to be strictly real or permitted to be complex.

### 4.3 Solve Mode 1 (Recommended): Mixed Real-PDE + Complex-Packet ###

To preserve strictly physical, interpretable PDE stability parameters $\boldsymbol{\theta} = (A, B, C, D)^T \in ℝ^4$ while retaining full complex phase/amplitude freedom in the wave-packet weights $\boldsymbol{\alpha} = \boldsymbol{\alpha}_R + i\boldsymbol{\alpha}_I \in \mathbb{C}^n$, split $W = W_R + i W_I$, $P = P_R + i P_I$, and $\mathbf{b} = \mathbf{b}_R + i\mathbf{b}_I$ into real and imaginary parts. Stacking both components gives a **strictly real $2m_{\text{rows}} \times (2n + 4)$ linear system**:

$$
\underbrace{\begin{pmatrix}
W_R & P_R & -P_I \\
W_I & P_I & P_R
\end{pmatrix}}_{X_{ℝ} \in ℝ^{2m_{\text{rows}} \times (2n + 4)}}
\underbrace{\begin{pmatrix}
\boldsymbol{\theta} \\
\boldsymbol{\alpha}_R \\
\boldsymbol{\alpha}_I
\end{pmatrix}}_{\mathbf{c}_{ℝ} \in ℝ^{2n + 4}}
\;\approx\;
\underbrace{\begin{pmatrix}
\mathbf{b}_R \\
\mathbf{b}_I
\end{pmatrix}}_{\mathbf{b}_{ℝ} \in ℝ^{2m_{\text{rows}}}}
$$

- **Dimension & Degrees of Freedom ($n = 7$):** Strict overdetermination requires $2 m_{\text{rows}} > 2n + 4 \iff m_{\text{rows}} \ge n + 3 = 10$. Choosing **$m_{\text{rows}} = n + 4 = 11$** yields:
  - System size: **$22 \times 18$** real matrix $X_{ℝ}$,
  - Residual degrees of freedom: **$\text{df}_{\text{res}} = 2 m_{\text{rows}} - (2n + 4) = 4$** real (matching the statistical strictness of $\text{df}_{\text{res}} = 2$ complex in `*-prime-ratio`),
  - Lookback window: **$m_{\text{rows}} n = 77$ bars** (plus 1 target bar, $78$ standardized bars total).
- **Ridge-Stabilized Column-Pivoted QR Solver:** Because $W$ and $P$ can become transiently collinear during calm mean-reverting regimes, solve via lightly regularized real QR ($\lambda \approx 10^{-4}$ after column scaling or direct augmented QR):

  $$\mathbf{c}_{ℝ}^* = \arg\min_{\mathbf{c}_{ℝ} \in ℝ^{2n + 4}} \left(\big\|X_{ℝ} \mathbf{c}_{ℝ} - \mathbf{b}_{ℝ}\big\|_2^2 + \lambda \big\|\mathbf{c}_{ℝ}\big\|_2^2\right)$$

  and recover $\boldsymbol{\theta} = (A, B, C, D)^T \in ℝ^4$ and $\boldsymbol{\alpha} = \boldsymbol{\alpha}_R + i\boldsymbol{\alpha}_I \in \mathbb{C}^7$. Notice that the complex residual norm satisfies $\|W\boldsymbol{\theta} + P\boldsymbol{\alpha} - \mathbf{b}\|_2^2 \equiv \|X_{ℝ} \mathbf{c}_{ℝ} - \mathbf{b}_{ℝ}\|_2^2$ identically.

### 4.4 Solve Mode 2 (Optional): Full-Complex Dispersive Formulation ###

Allowing $\boldsymbol{\theta} = (A, B, C, D)^T \in \mathbb{C}^4$ alongside $\boldsymbol{\alpha} \in \mathbb{C}^7$ upgrades the PDE core from purely dissipative Fokker–Planck dynamics to a **dispersive Schrödinger / Ginzburg–Landau wave-packet operator** (where $\operatorname{Im}(C)$ governs phase dispersion and $\operatorname{Im}(B)$ governs carrier frequency detuning):

$$
\underbrace{\begin{pmatrix} W & P \end{pmatrix}}_{X_{\mathbb{C}} \in \mathbb{C}^{m_{\text{rows}} \times (n + 4)}}
\underbrace{\begin{pmatrix} \boldsymbol{\theta} \\ \boldsymbol{\alpha} \end{pmatrix}}_{\mathbf{c}_{\mathbb{C}} \in \mathbb{C}^{n + 4}}
\;\approx\;
\mathbf{b} \in \mathbb{C}^{m_{\text{rows}}}
$$

- **Dimension & Degrees of Freedom ($n = 7$):** Maintaining $\text{df}_{\text{res}} = 2$ complex ($4$ real) requires **$m_{\text{rows}} = n + 6 = 13$**, yielding a **$13 \times 11$** complex Ridge-QR system over a **$91$-bar** lookback window.
- **Dispersive Stability Checks:** Physical damping and forward diffusion are monitored on the real parts $\operatorname{Re}(B) \le 0$ and $\operatorname{Re}(C) > 0$.

---

## 5. Specialization Case: Prime Ratio PDE Packet ##

The **Specialization Case** replaces the rank-1 geometric binomial vector $z \in ℝ^{16}$ with the number-theoretic **consecutive-prime rational vector $v = y \in ℝ_{>0}^{20}$** from [PrimeRatioTransform.md](PrimeRatioTransform.md), where the transform is denoted $𝒫{(M, y)}[f](t) \equiv ℳ_{(M, y)}[f](t)$.

### 5.1 Prime-Ratio Vector $y$, Subspace Decoupling, and $SL(20, ℝ)$ Dictionary ###

Fix dimension $m = 20$ and let $\mathbb{P}_{23} = \{p_0, p_1, \dots, p_{23}\} = \{2, 3, 5, 7, \dots, 89\}$ denote the first $24$ prime numbers:

- **Prime-Ratio Contraction Vector $y \in ℝ_{>0}^{20}$:**

  $$y = [y_1, \dots, y_{20}]^T \in ℝ_{>0}^{20}, \qquad y_i = \binom{20}{i} \left(\frac{p_i}{p_{i+1}}\right)^i \left(\frac{p_{i+2}}{p_{i+3}}\right)^{20 - i} > 0 \qquad (i = 1, \dots, 20)$$

  Every prime ratio satisfies $\frac{2}{3} \le \frac{p_k}{p_{k+1}} < 1$, giving $y_i \in [0.002237,\, 29794.02]$ and $\|y\|_2 \approx 53486.27$. By the Fundamental Theorem of Arithmetic, each entry carries unique prime support $\{p_i, p_{i+1}, p_{i+2}, p_{i+3}\}$, breaking the 1D Veronese symmetry of the binomial vector.

- **Twin-Prime Interior Localization and Subspace Decoupling:** Twin-prime pairs $(29, 31)$, $(41, 43)$, and $(59, 61)$ concentrate **$91.1\%$ of $\|y\|_2^2$** into the 4-mode interior plateau $(y_9, y_{10}, y_{11}, y_{12})$ ($N_{\text{eff}} \approx 4.40$) and **$99.81\%$** into $(y_6, \dots, y_{15})$, whereas the leading symplectic coordinates $(y_1, y_2)$ carry only $8.03 \times 10^{-7}\%$ of $\|y\|_2^2$. Consequently, the leading $2 \times 2$ canonical block $\widehat{L}(M)$ and the Rayleigh-normalized Weyl displacement

  $$\xi_{(M, y)} = \frac{y^T M y}{y^T y} - 1 = \frac{y^T (M - I_{20}) y}{\|y\|_2^2} \in ℝ$$

  operate on **nearly orthogonal subspaces** of $SL(20, ℝ)$, allowing independent control over chirp/frequency $(\alpha_M, \beta_M, \gamma_M, \delta_M)$ and Weyl asymmetry $\xi_{(M, y)}$.

- **Interior-Coupled $SL(20, ℝ)$ Dictionary $\{M_0, \dots, M_{n-1}\}$ ($n = 9$):** Constructed via an interior-coupled $SL(20, ℝ)$ Iwasawa $K A N$ dictionary whose leading coordinates $(0, 1)$ span the multi-scale canonical passband $\nu_j = -\frac{1}{\beta_{M_j}}$ and whose interior coordinates $(8, \dots, 11)$ couple to the twin-prime plateau $(y_9, \dots, y_{12})$ across all four $(\pm \nu_j, \pm \xi_{(M_j, y)})$ phase-space quadrants, subject to the compile-time guardrails of [PrimeRatioTransform.md](PrimeRatioTransform.md):

  1. *Symplectic Minor, Symmetric Dominance, and Null-Cone Non-Degeneracy:*

     $$Δ_2(M_j) \ge 0.25, \qquad \|S_j\|_F^2 \ge 1.5\,\big\|K_j^{\text{skew}}\big\|_F^2, \qquad \frac{|y^T M_j y|}{\|y\|_2\,\|S_j y\|_2} \ge 0.35$$

  2. *Multi-Scale Canonical Passband and Twin-Prime Weyl Separation:*

     $$0.25 \le |\nu_0| < |\nu_1| < \cdots < |\nu_{n-1}| \le 3.00, \qquad |\nu_{j+1}| - |\nu_j| \ge 0.30, \qquad \operatorname{sgn}(\nu_j) = (-1)^j, \qquad \big|\xi_{(M_j, y)}\big| \ge 0.10$$

- **PDE Anchor $M_{\text{pde}} \in SL(20, ℝ)$ and Chirp-Free Target $M_{\text{rhs}} \in SL(20, ℝ)$:** Thanks to subspace decoupling, a chirp-free target matrix $M_{\text{rhs}} \in SL(20, ℝ)$ can set its leading $2 \times 2$ block directly to $\begin{pmatrix} 0 & \beta_{\text{rhs}} \\ -\beta_{\text{rhs}}^{-1} & 0 \end{pmatrix}$ while dialing any desired Weyl shift $\xi_{\text{rhs}} = \xi_{(M_{\text{rhs}}, y)}$ cleanly via the interior twin-prime block $(8, \dots, 11)$ — or setting $M_{\text{rhs}} = \iota_y(J_2)$ with tiny shear $\tau_{J_2} = \mathcal{O}(10^{-2})$ to recover exact $\xi_{\text{rhs}} = 0$ classical Fourier targeting to 53-bit IEEE-754 precision. Setting $M_{\text{pde}} = M_{\text{rhs}}$ makes every PDE block entry $O(1)$ closed-form for both Gaussian and NIG densities.

### 5.2 Coupled Stride-$n$ System of Equations (Prime Ratio Specialization Case) ###

For $n = 9$ and block rows $r = 0, 1, \dots, m_{\text{rows}} - 1$ with block terminal bar $k_r = (r + 1) n - 1$, the **Prime Ratio PDE Packet** assembles the coupled overdetermined system in $\boldsymbol{\theta} = (A, B, C, D)^T$ and $\boldsymbol{\alpha} = (\alpha_0, \dots, \alpha_{n-1})^T \in \mathbb{C}^n$:

$$
\begin{cases}
\begin{aligned}
&\Big(A\,𝒫{(M_{\text{pde}}, y)}[Δ_t^2 u_{n-1}](x_{n-1}) + B\,𝒫{(M_{\text{pde}}, y)}[Δ_t u_{n-1}](x_{n-1}) + C\,𝒫{(M_{\text{pde}}, y)}[δ_{xx} u_{n-1}](x_{n-1}) + D\,𝒫{(M_{\text{pde}}, y)}[δ_x u_{n-1}](x_{n-1})\Big) \\
&\qquad + \sum_{j=0}^{n-1} \alpha_j\,𝒫{(M_j, y)}[u_j](x_j) \;=\; 𝒫{(M_{\text{rhs}}, y)}[u_{n-1}](x_n) \\[8pt]
&\Big(A\,𝒫{(M_{\text{pde}}, y)}[Δ_t^2 u_{2n-1}](x_{2n-1}) + B\,𝒫{(M_{\text{pde}}, y)}[Δ_t u_{2n-1}](x_{2n-1}) + C\,𝒫{(M_{\text{pde}}, y)}[δ_{xx} u_{2n-1}](x_{2n-1}) + D\,𝒫{(M_{\text{pde}}, y)}[δ_x u_{2n-1}](x_{2n-1})\Big) \\
&\qquad + \sum_{j=0}^{n-1} \alpha_j\,𝒫{(M_j, y)}[u_{n+j}](x_{n+j}) \;=\; 𝒫{(M_{\text{rhs}}, y)}[u_{2n-1}](x_{2n}) \\[6pt]
&\hspace{4.5cm} \vdots \\[6pt]
&\Big(A\,𝒫{(M_{\text{pde}}, y)}[Δ_t^2 u_{k_{m_{\text{rows}}-1}}](x_{k_{m_{\text{rows}}-1}}) + B\,𝒫{(M_{\text{pde}}, y)}[Δ_t u_{k_{m_{\text{rows}}-1}}](x_{k_{m_{\text{rows}}-1}}) + C\,𝒫{(M_{\text{pde}}, y)}[δ_{xx} u_{k_{m_{\text{rows}}-1}}](x_{k_{m_{\text{rows}}-1}}) + D\,𝒫{(M_{\text{pde}}, y)}[δ_x u_{k_{m_{\text{rows}}-1}}](x_{k_{m_{\text{rows}}-1}})\Big) \\
&\qquad + \sum_{j=0}^{n-1} \alpha_j\,𝒫{(M_j, y)}[u_{(m_{\text{rows}}-1)n + j}](x_{(m_{\text{rows}}-1)n + j}) \;=\; 𝒫{(M_{\text{rhs}}, y)}[u_{m_{\text{rows}} n - 1}](x_{m_{\text{rows}} n})
\end{aligned}
\end{cases}
$$

Defining the complex blocks $W^{(y)} \in \mathbb{C}^{m_{\text{rows}} \times 4}$, $P^{(y)} \in \mathbb{C}^{m_{\text{rows}} \times n}$, and target $\mathbf{b}^{(y)} \in \mathbb{C}^{m_{\text{rows}}}$:

$$W^{(y)}_{r, :} = \Big[\,𝒫{(M_{\text{pde}}, y)}[Δ_t^2 u_{k_r}](x_{k_r}),\;\; 𝒫{(M_{\text{pde}}, y)}[Δ_t u_{k_r}](x_{k_r}),\;\; 𝒫{(M_{\text{pde}}, y)}[δ_{xx} u_{k_r}](x_{k_r}),\;\; 𝒫{(M_{\text{pde}}, y)}[δ_x u_{k_r}](x_{k_r})\,\Big]$$

$$P^{(y)}_{r, j} = 𝒫{(M_j, y)}[u_{rn + j}](x_{rn + j}), \qquad b^{(y)}_r = 𝒫{(M_{\text{rhs}}, y)}[u_{k_r}](x_{k_r + 1})$$

### 5.3 Solve Modes & Compact Variant (Prime Ratio Specialization) ###

1. **Mixed Real-PDE + Complex-Packet (Recommended, Full $n = 9$):**
   Stacking real and imaginary parts of $W^{(y)} \boldsymbol{\theta} + P^{(y)} \boldsymbol{\alpha} \approx \mathbf{b}^{(y)}$ for $\boldsymbol{\theta} \in ℝ^4$ and $\boldsymbol{\alpha} = \boldsymbol{\alpha}_R + i\boldsymbol{\alpha}_I \in \mathbb{C}^9$ with **$m_{\text{rows}} = n + 4 = 13$** yields the **$26 \times 22$ strictly real** Ridge-QR system ($\text{df}_{\text{res}} = 4$ real, **$117$-bar** lookback window):

   $$
   \begin{pmatrix}
   W^{(y)}_R & P^{(y)}_R & -P^{(y)}_I \\
   W^{(y)}_I & P^{(y)}_I & P^{(y)}_R
   \end{pmatrix}
   \begin{pmatrix}
   \boldsymbol{\theta} \\
   \boldsymbol{\alpha}_R \\
   \boldsymbol{\alpha}_I
   \end{pmatrix}
   \;\approx\;
   \begin{pmatrix}
   \mathbf{b}^{(y)}_R \\
   \mathbf{b}^{(y)}_I
   \end{pmatrix}
   $$

2. **Full-Complex Dispersive Option (Full $n = 9$):**
   Allowing $\boldsymbol{\theta} \in \mathbb{C}^4$ and $\boldsymbol{\alpha} \in \mathbb{C}^9$ with **$m_{\text{rows}} = n + 6 = 15$** yields the **$15 \times 13$ complex** Ridge-QR system ($\text{df}_{\text{res}} = 2$ complex, **$135$-bar** lookback window):

   $$\begin{pmatrix} W^{(y)} & P^{(y)} \end{pmatrix} \begin{pmatrix} \boldsymbol{\theta} \\ \boldsymbol{\alpha} \end{pmatrix} \;\approx\; \mathbf{b}^{(y)}$$

3. **Compact Lower-Latency Prime Ratio Variant ($n = 7$):**
   When faster regime adaptation is prioritized over the full 9-atom twin-prime passband, restricting the interior-coupled $SL(20, ℝ)$ dictionary to $n = 7$ atoms with $m_{\text{rows}} = n + 4 = 11$ yields a **$22 \times 18$ real-stacked** system ($\text{df}_{\text{res}} = 4$ real) over a **$77$-bar** lookback window — matching the exact latency and matrix cost of the General MPT-PDE case while retaining the twin-prime subspace decoupling of $y \in ℝ_{>0}^{20}$.

### 5.4 Side-by-Side Architecture Comparison ###

| Configuration | Group & Vector | Atoms $n$ | Rows $m_{\text{rows}}$ | Solve Mode | System Size | $\text{df}_{\text{res}}$ (Real) | Window ($m_{\text{rows}} n$) |
| :--- | :--- | :---: | :---: | :--- | :---: | :---: | :---: |
| **General MPT-PDE** | $SL(16, ℝ)$, binomial $z$ | $7$ | $11$ | Mixed Real-PDE + Complex-Packet | $22 \times 18$ (real) | $4$ | $77$ bars |
| **General MPT-PDE (Complex)** | $SL(16, ℝ)$, binomial $z$ | $7$ | $13$ | Full-Complex Dispersive | $13 \times 11$ (complex) | $4$ | $91$ bars |
| **Prime Ratio PRT-PDE (Full)** | $SL(20, ℝ)$, prime $y$ | $9$ | $13$ | Mixed Real-PDE + Complex-Packet | $26 \times 22$ (real) | $4$ | $117$ bars |
| **Prime Ratio PRT-PDE (Complex)** | $SL(20, ℝ)$, prime $y$ | $9$ | $15$ | Full-Complex Dispersive | $15 \times 13$ (complex) | $4$ | $135$ bars |
| **Prime Ratio PRT-PDE (Compact)** | $SL(20, ℝ)$, prime $y$ | $7$ | $11$ | Mixed Real-PDE + Complex-Packet | $22 \times 18$ (real) | $4$ | $77$ bars |

---

## 6. Exact Mathematical Reduction Hierarchy ##

Every standalone PDE formulation and every existing integral-transform filter in the repository is recovered as an **exact special case** of Formulation C:

| Recovered Filter / Formulation | Parameter Restriction Inside Formulation C |
| :--- | :--- |
| **Prime Ratio Packet (`*-prime-ratio`)** | $v = y \in ℝ_{>0}^{20}$, $\boldsymbol{\theta} = \mathbf{0}$, $M_{\text{rhs}} = \iota_y(J_2)$, $n = 9$, $m_{\text{rows}} = 11$ |
| **Matrix Product Packet (`*-matrix-product`)** | $v = z \in ℝ^{16}$, $\boldsymbol{\theta} = \mathbf{0}$, $M_{\text{rhs}} = \iota_z(J_2)$, $n = 7$, $m_{\text{rows}} = 8$ |
| **General LCT Packet (`*-general`)** | $\boldsymbol{\theta} = \mathbf{0}$, $M_j = \iota_v(L_j)$ ($\xi_{(M_j, v)} \equiv 0$), $M_{\text{rhs}} = \iota_v(J_2)$ |
| **Fractional Fourier Packet (FRFT)** | $\boldsymbol{\theta} = \mathbf{0}$, $M_j = \iota_v(R(\phi_j))$ with $R(\phi_j) \in SO(2)$, $M_{\text{rhs}} = \iota_v(J_2)$ |
| **Formulation B ($ℳ$-Domain PDE Only)** | $\boldsymbol{\alpha} = \mathbf{0}$, stride-$1$ rows $k \in \{t - m, \dots, t - 1\}$, $\boldsymbol{\theta} \in ℝ^4$ |
| **Formulation A (Linear Spatial PDE Only)** | $\boldsymbol{\alpha} = \mathbf{0}$, $ℳ_{(M_{\text{pde}}, v)} \to \text{Id}$ ($M_{\text{pde}} = I_m, \beta_0 = 0, \alpha_0 = 1, \xi_0 = 0$), stride-$1$ rows |

Because all existing filters live inside the parameter manifold of Formulation C, a single **Prime Ratio PRT-PDE** filter (Gaussian and/or Hyperbolic) subsumes the entire family in one pass, avoiding duplicate rolling PDF fits and redundant transform evaluations across multiple parallel filters.

---

## 7. Forward Synthesis, Closed-Form Return Inversion, and Continuous Diagnostics ##

Let $t = m_{\text{rows}} n$ be the current closed session bar (the latest standardized return is $x_t$ and the latest standardized density is $u_t$).

### 7.1 Goodness-of-Fit Coherence ($R^2$) ###

Using the fitted parameters $(\boldsymbol{\theta}, \boldsymbol{\alpha})$ and mean target $\bar{b} = \frac{1}{m_{\text{rows}}} \sum_{r=0}^{m_{\text{rows}}-1} b_r$, compute the complex coefficient of determination:

$$R^2 = 1 - \frac{\|W\boldsymbol{\theta} + P\boldsymbol{\alpha} - \mathbf{b}\|_2^2}{\|\mathbf{b} - \bar{b}\mathbf{1}\|_2^2}$$

*(In the Mixed Real-PDE + Complex-Packet solve mode, $\|W\boldsymbol{\theta} + P\boldsymbol{\alpha} - \mathbf{b}\|_2^2 = \|X_{ℝ} \mathbf{c}_{ℝ} - \mathbf{b}_{ℝ}\|_2^2$ and $\|\mathbf{b} - \bar{b}\mathbf{1}\|_2^2 = \|\mathbf{b}_R - \bar{b}_R \mathbf{1}\|_2^2 + \|\mathbf{b}_I - \bar{b}_I \mathbf{1}\|_2^2$, so $R^2$ is computed identically without precision loss.)*

### 7.2 One-Step Forward Synthesis and Exact Return Inversion ($\hat{r}_{t+1}$) ###

At bar $t = m_{\text{rows}} n$, assemble the strictly causal forward PDE row $\mathbf{w}_{\text{fwd}}^T \in \mathbb{C}^{1 \times 4}$ and forward packet row $\mathbf{p}_{\text{fwd}}^T \in \mathbb{C}^{1 \times n}$ from the most recent $n$ bars $\{t - n + 1, \dots, t\}$:

$$\mathbf{w}_{\text{fwd}}^T = \Big[\,ℳ_{(M_{\text{pde}}, v)}[Δ_t^2 u_t](x_t),\;\; ℳ_{(M_{\text{pde}}, v)}[Δ_t u_t](x_t),\;\; ℳ_{(M_{\text{pde}}, v)}[δ_{xx} u_t](x_t),\;\; ℳ_{(M_{\text{pde}}, v)}[δ_x u_t](x_t)\,\Big]$$

$$\mathbf{p}_{\text{fwd}}^T = \Big[\,ℳ_{(M_0, v)}[u_{t - n + 1}](x_{t - n + 1}),\;\; \dots,\;\; ℳ_{(M_{n-1}, v)}[u_t](x_t)\,\Big]$$

Synthesize the predicted complex target $\hat{b}_{\text{fwd}} \approx ℳ_{(M_{\text{rhs}}, v)}[u_t](x_{t+1})$:

$$\hat{b}_{\text{fwd}} = \mathbf{w}_{\text{fwd}}^T \boldsymbol{\theta} + \mathbf{p}_{\text{fwd}}^T \boldsymbol{\alpha}$$

Because $M_{\text{rhs}}$ is chirp-free ($\alpha_{\text{rhs}} = \delta_{\text{rhs}} = 0$), dividing out $c_{\beta_{\text{rhs}}}$ yields the estimated characteristic-function value $\hat{\phi} = \hat{b}_{\text{fwd}} / c_{\beta_{\text{rhs}}} \approx \phi_{u_t}(\omega)$ at shifted frequency $\omega = \xi_{\text{rhs}} - \frac{x_{t+1}}{\beta_{\text{rhs}}}$. Analytically inverting $\hat{\phi} \mapsto \hat{\omega}$ (via closed-form Gaussian or NIG Fourier inversion) maps directly back to the standardized and raw one-step expected log returns:

$$\hat{x}_{t+1} = \beta_{\text{rhs}}\big(\xi_{\text{rhs}} - \hat{\omega}\big), \qquad \hat{r}_{t+1} = s\,\hat{x}_{t+1}$$

### 7.3 Strict Binary Coherence Mask and Continuous Transform State ###

At bar $t + 1$, every solved bar emits the exact same binary signal and 6-field continuous transform state consumed by the downstream trading toolchain, plus PDE physical-regime diagnostics:

1. **Strict Binary Coherence Mask:** When $R^2 > 0.95$, directional output is gated by the trailing tail probability $p = \int_{-\infty}^{x_t} u_{t-1}(\zeta)\,d\zeta$ ($p > 0.95 \implies \text{LONG}$, $p < 0.05 \implies \text{SHORT}$, otherwise `IDLE`; evaluated via closed-form $\Phi$ for Gaussian and Bessel-free 16-pair Gauss-Hermite subordinator quadrature for NIG). Warmup bars and bars with $R^2 \le 0.95$ are strictly masked to `IDLE`.
2. **Continuous 6-Field State (Drop-In Compatible):**
   - `p` — Trailing tail probability $p \in [0, 1]$.
   - `r_squared` — Joint PDE + packet coherence $R^2$.
   - `predicted_return` — Forward-inverted expected log return $\hat{r}_{t+1}$ (supporting the counter-move veto $(d \cdot \hat{r}_{t+1})/\sigma \ge -0.50$).
   - `weyl_bias` — Energy-weighted packet Weyl bias $\bar{\xi} = \dfrac{\sum_{j=0}^{n-1} |\alpha_j|^2 \xi_{(M_j, v)}}{\sum_{j=0}^{n-1} |\alpha_j|^2}$.
   - `spectral_centroid` — Energy-weighted canonical frequency centroid $\bar{\nu} = \dfrac{\sum_{j=0}^{n-1} |\alpha_j|^2 |\nu_j|}{\sum_{j=0}^{n-1} |\alpha_j|^2}$.
   - `coeff_drift` — Combined relative parameter drift across the full state vector $\mathbf{c}_t = (\boldsymbol{\theta}_t, \boldsymbol{\alpha}_t)$:
     $$d_{\mathbf{c}} = \frac{\|\mathbf{c}_t - \mathbf{c}_{t-1}\|_2}{\|\mathbf{c}_{t-1}\|_2}$$
3. **PDE Physical Stability & Regime Flags (Formulation C Extension):**
   - **Damping Stability:** $\operatorname{Re}(B) \le 0$ (non-explosive shock decay).
   - **Diffusive Well-Posedness:** $\operatorname{Re}(C) > 0$ (forward volatility dispersion vs. inverse-diffusion breakdown).
   - **PDE-to-Packet Energy Share:** $\eta_{\text{pde}} = \dfrac{\|W\boldsymbol{\theta}\|_2^2}{\|W\boldsymbol{\theta}\|_2^2 + \|P\boldsymbol{\alpha}\|_2^2} \in [0, 1]$, measuring whether the current market bar is governed primarily by local density-propagation dynamics ($\eta_{\text{pde}} \to 1$) or global multi-scale phase-space wave coherence ($\eta_{\text{pde}} \to 0$).
