
# Sketch: Wave-Packet PDE With Forward $\mathcal{M}_{(M_{\text{rhs}}, z)}$ Right-Hand Side

> **Why move $\mathcal{M}_{(M_{\text{rhs}}, z)}$ to the RHS instead of `= 0`:** Setting the full coupled expression equal to $0$ admits the trivial null solution $(A,\dots,S,\alpha_0,\dots,\alpha_{n-1}) = \mathbf{0}$. Placing a **forward-evaluated** Matrix Product Transform $\mathcal{M}_{(M_{\text{rhs}}, z)}[u_k^{(s)}](z_{k+1})$ on the RHS makes the system strictly inhomogeneous, strictly causal (predicting $z_{k+1}$ from information known at bar $k$), unconditionally bounded, and analytically invertible back to $\hat{r}_{t+1}$.

---

## 1. Slow-Scale Standardization & Pruning

Let $r_k = \log(P_k / P_{k-1})$ be the daily log return and $s > 0$ be the trailing slow-window standard deviation ($N_s = 360$). Standardize returns and densities into unitless coordinates so all spatial terms remain $\mathcal{O}(1)$:

$$z_k = \frac{r_k}{s}, \qquad u_k^{(s)}(z) = s\,u_k(s z), \qquad \partial_z u_k^{(s)} = s^2 \partial_r u_k(s z), \qquad \partial_{zz} u_k^{(s)} = s^3 \partial_{rr} u_k(s z)$$

Define causal backward time finite differences of the PDF evaluated at consecutive bars:

$$\partial_t u_k^{(s)} = u_k^{(s)}(z_k) - u_{k-1}^{(s)}(z_{k-1}), \qquad \partial_{tt} u_k^{(s)} = u_k^{(s)}(z_k) - 2 u_{k-1}^{(s)}(z_{k-1}) + u_{k-2}^{(s)}(z_{k-2})$$

Prune the tautological/unbounded spatial terms ($\frac{u_z}{u}, \frac{u_{zz}}{u}, (u_z)^2, \log(u^2)\cos(u), \|u\|\sin^2(u)$) to retain a well-conditioned, orthogonal **6-term non-linear core** (or **4-term linear Telegrapher/Fokker–Planck core** when $G = K = 0$):

$$\mathcal{D}_{\boldsymbol{\theta}}[u_k^{(s)}](z_k) \;=\; A\,\partial_{tt} u_k^{(s)} + B\,\partial_t u_k^{(s)} + C\,\partial_{zz} u_k^{(s)} + D\,\partial_z u_k^{(s)} + G\,\big(u_k^{(s)}\,\partial_z u_k^{(s)}\big) + K\,\big(u_k^{(s)}\big)^3$$

---

## 2. Chirp-Free Forward $\mathcal{M}_{(M_{\text{rhs}}, z)}$ Right-Hand Side

Choose a **chirp-free** unimodular target matrix $M_{\text{rhs}} \in SL(m, \mathbb{R})$ whose leading $2 \times 2$ symplectic block has $\alpha_M = \delta_M = 0$, $\beta_M \neq 0$ (e.g., $\beta_M = 1$), and Rayleigh-normalized Weyl shift $\xi_M = \frac{z^T M_{\text{rhs}} z}{z^T z} - 1 \in \mathbb{R}$. Setting shifted frequency $u = \xi_M - \frac{z_{k+1}}{\beta_M}$ and $c_{\beta_M} = \frac{1}{\sqrt{2\pi i \beta_M}}$, the RHS evaluates in **$O(1)$ closed form for both Gaussian and NIG ($\lambda = -\frac{1}{2}$)** densities (cf. [MatrixProductTransform.md](MatrixProductTransform.md)):

- **Gaussian $u_k^{(s)} = \mathcal{N}(\mu_k, \sigma_k^2)$:**
  $$y_k = \mathcal{M}_{(M_{\text{rhs}}, z)}\big[u_k^{(s)}\big](z_{k+1}) = c_{\beta_M}\,\exp\!\left(i \mu_k u - \frac{1}{2}\sigma_k^2 u^2\right)$$
- **Hyperbolic NIG $u_k^{(s)} = \text{NIG}(\mu_k, \sigma_k, \alpha_k, \beta_k)$, $\gamma_k = \sqrt{\alpha_k^2 - \beta_k^2}$:**
  $$y_k = \mathcal{M}_{(M_{\text{rhs}}, z)}\big[u_k^{(s)}\big](z_{k+1}) = c_{\beta_M}\,\exp\!\left(i \mu_k u + \sigma_k\left(\gamma_k - \sqrt{\gamma_k^2 + u^2 - 2 i \beta_k u}\right)\right)$$

For every $z_{k+1} \in \mathbb{R}$, $|y_k| \le \frac{1}{\sqrt{2\pi|\beta_M|}}$ is unconditionally bounded and peaks asymmetrically at $z_* = \beta_M \xi_M$.

---

## 3. Overdetermined Systems of Equations

### Formulation A — Pruned Non-Linear Spatial PDE = Forward $\mathcal{M}$ RHS

Over $m$ consecutive bars $k \in \{t - m, \dots, t - 1\}$ ($m \ge 24$, giving $\text{df}_{\text{res}} = m - 6 \ge 18$), assemble the $m \times 6$ system $X \boldsymbol{\theta} \approx \mathbf{y}$ in $\boldsymbol{\theta} = (A, B, C, D, G, K)^T \in \mathbb{C}^6$:

$$
\begin{cases}
\begin{aligned}
A\,\partial_{tt} u_{t-m}^{(s)} + B\,\partial_t u_{t-m}^{(s)} + C\,\partial_{zz} u_{t-m}^{(s)} + D\,\partial_z u_{t-m}^{(s)} + G\,(u_{t-m}^{(s)}\partial_z u_{t-m}^{(s)}) + K\,(u_{t-m}^{(s)})^3 &= \mathcal{M}_{(M_{\text{rhs}}, z)}[u_{t-m}^{(s)}](z_{t-m+1}) \\
A\,\partial_{tt} u_{t-m+1}^{(s)} + B\,\partial_t u_{t-m+1}^{(s)} + C\,\partial_{zz} u_{t-m+1}^{(s)} + D\,\partial_z u_{t-m+1}^{(s)} + G\,(u_{t-m+1}^{(s)}\partial_z u_{t-m+1}^{(s)}) + K\,(u_{t-m+1}^{(s)})^3 &= \mathcal{M}_{(M_{\text{rhs}}, z)}[u_{t-m+1}^{(s)}](z_{t-m+2}) \\
&\;\;\vdots \\
A\,\partial_{tt} u_{t-1}^{(s)} + B\,\partial_t u_{t-1}^{(s)} + C\,\partial_{zz} u_{t-1}^{(s)} + D\,\partial_z u_{t-1}^{(s)} + G\,(u_{t-1}^{(s)}\partial_z u_{t-1}^{(s)}) + K\,(u_{t-1}^{(s)})^3 &= \mathcal{M}_{(M_{\text{rhs}}, z)}[u_{t-1}^{(s)}](z_{t})
\end{aligned}
\end{cases}
$$

Solve via Ridge-stabilized QR: $\boldsymbol{\theta} = \arg\min_{\boldsymbol{\theta} \in \mathbb{C}^6} \big(\|X\boldsymbol{\theta} - \mathbf{y}\|_2^2 + \lambda \|\boldsymbol{\theta}\|_2^2\big)$ with small $\lambda > 0$ (e.g., $\lambda = 10^{-4}$).

---

### Formulation B — Full $\mathcal{M}$-Domain Real-Stacked Telegrapher / Fokker–Planck Core (Strictly Real $(A, B, C, D) \in \mathbb{R}^4$)

To preserve **strictly real** physical stability coefficients $(A, B, C, D) \in \mathbb{R}^4$, apply $\mathcal{M}_{(M_0, z)}$ to the 4-term linear LHS using the exact spatial differentiation identity from [MatrixProductTransform.md](MatrixProductTransform.md):

$$\mathcal{M}_{(M_0, z)}[\partial_z u](z) = \mathcal{L}_1[u](z) = \left(\alpha_0 \partial_z - i\gamma_0 z - i\xi_0\right)\mathcal{M}_{(M_0, z)}[u](z), \qquad \mathcal{M}_{(M_0, z)}[\partial_{zz} u](z) = \left(\alpha_0 \partial_z - i\gamma_0 z - i\xi_0\right)^2 \mathcal{M}_{(M_0, z)}[u](z)$$

Defining the complex basis row $\mathbf{w}_k^T = \big[\Delta_t^2 \mathcal{M}[u_k],\; \Delta_t \mathcal{M}[u_k],\; \mathcal{M}[\partial_{zz} u_k],\; \mathcal{M}[\partial_z u_k]\big] \in \mathbb{C}^{1 \times 4}$ and stacking real and imaginary equations yields a **$2m \times 4$ strictly real** overdetermined system:

$$
\begin{pmatrix}
\operatorname{Re}(W) \\
\operatorname{Im}(W)
\end{pmatrix}
\begin{pmatrix} A \\ B \\ C \\ D \end{pmatrix}
\;\approx\;
\begin{pmatrix}
\operatorname{Re}(\mathbf{y}) \\
\operatorname{Im}(\mathbf{y})
\end{pmatrix},
\qquad
y_k = \mathcal{M}_{(M_{\text{rhs}}, z)}[u_k^{(s)}](z_{k+1})
$$

Here $(A, B, C, D) \in \mathbb{R}^4$ directly satisfy (or violate) the physical stability constraints $B \le 0$ (damping) and $C > 0$ (forward diffusion).

---

### Formulation C — Coupled PDE + Multi-Scale $\mathcal{M}_{(M_j, z)}$ Hybrid Packet

Coupling the 4-term linear PDE core with an $n$-atom $\mathcal{M}$-packet ($n = 7$ stride-$n$ blocks, $m_{\text{rows}} \ge n + 6 = 13$ rows so $\text{df}_{\text{res}} = m_{\text{rows}} - (n + 4) \ge 2$) resolves the null-solution degeneracy of line 3:

$$
\underbrace{A\,\partial_{tt} u_{k_r}^{(s)} + B\,\partial_t u_{k_r}^{(s)} + C\,\partial_{zz} u_{k_r}^{(s)} + D\,\partial_z u_{k_r}^{(s)}}_{\text{local PDE dynamics at } k_r = (r+1)n - 1}
\;-\;
\underbrace{\sum_{j=0}^{n-1} \alpha_j \,\mathcal{M}_{(M_j, z)}\big[u_{rn + j}^{(s)}\big](z_{rn + j})}_{\text{multi-scale } SL(m,\mathbb{R}) \text{ phase-space packet}}
\;=\;
\mathcal{M}_{(M_{\text{rhs}}, z)}\big[u_{(r+1)n - 1}^{(s)}\big](z_{(r+1)n})
$$

for $r = 0, \dots, m_{\text{rows}} - 1$.

---

## 4. Forward Synthesis & Closed-Form Return Inversion ($\hat{r}_{t+1}$)

Once session $t$ closes (all quantities at bar $t$ known), evaluate the fitted LHS at bar $t$ to synthesize the predicted complex target $\hat{y}_{\text{fwd}} \approx \mathcal{M}_{(M_{\text{rhs}}, z)}[u_t^{(s)}](z_{t+1})$:

$$\hat{y}_{\text{fwd}} = \mathbf{x}_t^T \boldsymbol{\theta}$$

Because $M_{\text{rhs}}$ is chirp-free ($\alpha_M = \delta_M = 0$), dividing out $c_{\beta_M}$ yields $\hat{\phi} = \hat{y}_{\text{fwd}} / c_{\beta_M} \approx \mathcal{F}[u_t^{(s)}](u)$, which inverts analytically to $\hat{u}$ (via `invert_gaussian_fourier_return` / `invert_hyperbolic_fourier_return`) and maps directly back to the raw one-step expected log return:

$$\hat{z}_{t+1} = \beta_M (\xi_M - \hat{u}), \qquad \hat{r}_{t+1} = s\,\hat{z}_{t+1}$$

---

## 5. Continuous Diagnostics Emitted for Downstream Trading

Every solved bar emits the same 6-field continuous state consumed by `trading.py`, `ensemble.py`, and `portfolio-backtest.py`, augmented with physical PDE stability flags:

1. **Coherence ($R^2$):** $R^2 = 1 - \frac{\|X\boldsymbol{\theta} - \mathbf{y}\|_2^2}{\|\mathbf{y} - \bar{y}\mathbf{1}\|_2^2}$ (gating out incoherent fits).
2. **Tail Pressure ($p$):** Closed-form Gaussian $\Phi$ or Bessel-free 16-pair Gauss-Hermite NIG CDF $p = \int_{-\infty}^{z_t} u_{t-1}^{(s)}(\zeta)\,d\zeta$.
3. **Forward Expected Return ($\hat{r}_{t+1}$):** Inverted from $\hat{y}_{\text{fwd}}$ via $\hat{z}_{t+1} = \beta_M(\xi_M - \hat{u})$ (used for the counter-move veto $(d\cdot \hat{r}_{t+1})/\sigma \ge -0.50$).
4. **Physical Stability Indicators:** Damping sign $\operatorname{Re}(B) \le 0$, diffusion sign $\operatorname{Re}(C) > 0$, restorative well $\operatorname{Re}(K) > 0$, and parameter drift $d_{\boldsymbol{\theta}} = \frac{\|\boldsymbol{\theta}_t - \boldsymbol{\theta}_{t-1}\|_2}{\|\boldsymbol{\theta}_{t-1}\|_2}$.


