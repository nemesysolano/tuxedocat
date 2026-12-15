# Quaternion Transform #

## The Quaternion Ring $ℍ$ ##
Let $a,\ b,\ c$ and $d$ real numbers while $i,\ j$ and $k$ are entities obeying these rules

- $i^2=j^2=k^2=i j k=-1$,
- $i j=k$, $j k=i$ and $k i = j$,
- $j i = -k$, $ k j=-i$ and $i k = -j$.

The division ring $ℍ$ (namely Quaternion Ring[<sup>1</sup>](https://en.wikipedia.org/wiki/Quaternion)) comprises all elements with the $(a,\ b i,\ c j,\ d k)$ form.

A quaternion is usually written as

$$
q=a+b i+c j+d k=(a,\mathbf{v}),
$$

where $a$ is the **scalar part** and $\mathbf{v}=b i+c j+d k$ is the
**vector part**. A quaternion with $a=0$ is a **pure quaternion**.

The **conjugate** and **norm** of $q$ are

$$
\bar q=a-b i-c j-d k,\qquad
\lVert q\rVert=\sqrt{q\bar q}=\sqrt{a^2+b^2+c^2+d^2}.
$$

Every nonzero quaternion has an inverse

$$
q^{-1}=\frac{\bar q}{\lVert q\rVert^2}.
$$

For a unit quaternion, $\lVert q\rVert=1$ and $q^{-1}=\bar q$.

### Spatial rotations ###

Unit quaternions provide a compact representation of rotations in three
dimensions. A rotation by an angle $θ$ around a unit axis
$\mathbf{u}=(u_x,u_y,u_z)$ is represented by

$$
q=\cos\left(\frac{θ}{2}\right)+
\mathbf{u}\sin\left(\frac{θ}{2}\right)
=\cos\left(\frac{θ}{2}\right)+
(u_x i+u_y j+u_z k)\sin\left(\frac{θ}{2}\right).
$$

To rotate a vector $\mathbf{p}$, represent it as the pure quaternion
$p=0+p_x i+p_y j+p_z k$ and evaluate

$$
p'=q p q^{-1}.
$$

The vector part of $p'$ is the rotated vector. The quaternions $q$ and
$-q$ represent the same rotation, so unit quaternions provide a two-to-one
mapping from quaternions to three-dimensional rotations.

Quaternion multiplication is not commutative. Consequently, when several
rotations are composed, their order matters. The product $q_2q_1$ applies
$q_1$ first and then $q_2$.

Compared with rotation matrices, quaternions are compact and efficient,
and they are simpler to compose than Euler angles.
They are particularly useful in computer graphics, robotics, navigation,
and other applications involving three-dimensional orientation.

For further details, see
[Quaternions and spatial rotation](https://en.wikipedia.org/wiki/Quaternions_and_spatial_rotation).

### Exponential and Trigonometric Representation ###

Let $q=a+\mathbf{v}$ be a nonzero quaternion, where
$\mathbf{v}=b i+c j+d k$. Its norm is

$$
r=\lVert q\rVert=\sqrt{a^2+b^2+c^2+d^2}.
$$

When $\mathbf{v}\ne0$, define the unit vector

$$
\mathbf{u}=\frac{\mathbf{v}}{\lVert\mathbf{v}\rVert}
$$

and the angle

$$
Φ=\operatorname{atan2}\left(\lVert\mathbf{v}\rVert,a\right).
$$

The quaternion then has the polar form

$$
q=r\left(\cos Φ+\mathbf{u}\sin Φ\right)
=r\,e^{Φ\mathbf{u}}.
$$

The equality with the exponential follows from the quaternion analogue of
Euler's formula:

$$
e^{Φ\mathbf{u}}
=\cos Φ+\mathbf{u}\sin Φ.
$$

This holds because $\mathbf{u}$ is a pure unit quaternion and therefore
$\mathbf{u}^2=-1$. The exponential representation is especially useful
for a unit quaternion, for which $r=1$.

For a rotation by an angle $Θ$ around the unit axis
$\mathbf{u}$, the corresponding unit quaternion is

$$
q=e^{(Θ/2)\mathbf{u}}
=\cos\left(\frac{Θ}{2}\right)
+\mathbf{u}\sin\left(\frac{Θ}{2}\right).
$$

The factor of $1/2$ arises because rotation is performed by conjugation,
$p'=q p q^{-1}$.

For integer $n$, the polar form gives the quaternion analogue of De Moivre's
formula:

$$
q^n=r^n\left(\cos(n Φ)+\mathbf{u}\sin(n Φ)\right).
$$

## OHLC Bars in $ℍ$ ##

Assume positive, valid OHLC bars satisfying $0 < l_k ≤ \min(o_k, c_k) ≤ \max(o_k, c_k) ≤ h_k$ for every bar index $k$. At bar $t$, define the causal nearest prior higher-high and lower-low indices

$$
k_{\max}(t) = \max\{k < t : h_k > h_t\}, \qquad
k_{\min}(t) = \max\{k < t : l_k < l_t\},
$$

with $h_{\max}(t) = h_{k_{\max}(t)} > h_t ≥ c_t$ and $0 < l_{\min}(t) = l_{k_{\min}(t)} < l_t ≤ c_t$ (assuming both prior extremes exist). Let the lookback window length be

$$
N = t - \min\!\big(k_{\max}(t),\, k_{\min}(t)\big) ≥ 1.
$$

Consider the ordered sequence of $N + 2$ raw OHLC bars

$$
X = \big((o_{t-N-1}, h_{t-N-1}, l_{t-N-1}, c_{t-N-1}),\ \dots,\ (o_t, h_t, l_t, c_t)\big).
$$

The normalized sequence of $N + 1$ relative bars

$$
\hat{X} = \big((\hat{o}_{t-N}, \hat{h}_{t-N}, \hat{l}_{t-N}, \hat{c}_{t-N}),\ \dots,\ (\hat{o}_t, \hat{h}_t, \hat{l}_t, \hat{c}_t)\big)
$$

is built from $X$ by

$$
(\hat{o}_k,\ \hat{h}_k,\ \hat{l}_k,\ \hat{c}_k) = \left(\log (\frac{o_k}{o_{k-1}}),\ \log(\frac{h_k}{h_{k-1}}),\ \log(\frac{l_k}{l_{k-1}}),\ \log(\frac{c_k}{c_{k-1}})\right),
\qquad t - N ≤ k ≤ t.
$$

Each normalized bar is then embedded in $ℍ$ as the quaternion

$$
q_k = \hat{o}_k + \hat{h}_k i + \hat{l}_k j + \hat{c}_k k \in ℍ,
\qquad t - N ≤ k ≤ t.
$$

---

## Quaternion Transform ##

We generalize the classical integral-transform hierarchy — the Fourier Transform, [Linear Canonical Transform (LCT)](LinearCanonicalTransform.md), [Matrix Product Transform (MPT)](MatrixProductTransform.md), and [Prime Ratio Transform (PRT)](PrimeRatioTransform.md) — to quaternion-valued signals and densities over $ℍ$. All four transforms share the same Hilbert-module setting, unit-axis exponential kernel structure, unitarity mechanism, and right-$ℍ$-linear packet solver:

1. **Quaternion Function Spaces $L^1(ℝ; ℍ)$ and $L^2(ℝ; ℍ)$:**
   Let $f : ℝ \to ℍ$ be Lebesgue-measurable. Define the absolutely integrable space and the right-$ℍ$-Hilbert module of finite-energy quaternion signals:

   $$
   \|f\|_{L^1} = \int_{ℝ} \|f(x)\|\,dx < \infty, \qquad
   \|f\|_{L^2} = \left(\int_{ℝ} \|f(x)\|^2\,dx\right)^{1/2} < \infty,
   $$

   equipped with the **right-$ℍ$-linear inner product**:

   $$
   \langle f, g \rangle_{L^2} = \int_{ℝ} \bar{f}(x)\,g(x)\,dx \in ℍ,
   \qquad \langle f, g u \rangle_{L^2} = \langle f, g \rangle_{L^2}\,u \quad (\forall\, u \in ℍ).
   $$

   Requiring $f \in L^1(ℝ; ℍ) \cap L^2(ℝ; ℍ)$ guarantees both absolute pointwise convergence of the integral formulas ($L^1$) and unitary invertibility ($L^2$).

2. **Unit Pure-Quaternion Axis and Cayley–Dickson Splitting:**
   Let $\mathbb{S}^2 = \{\mathbf{u} \in \operatorname{Im}(ℍ) : \|\mathbf{u}\| = 1\}$ be the unit 2-sphere of pure imaginary quaternions. Every $\mathbf{u} \in \mathbb{S}^2$ satisfies $\mathbf{u}^2 = -1$ and generates an isomorphic complex subfield $\mathbb{C}_{\mathbf{u}} = \operatorname{span}_{ℝ}\{1, \mathbf{u}\} \subset ℍ$ on which Euler's formula $e^{Φ \mathbf{u}} = \cos Φ + \mathbf{u}\sin Φ$ holds. Choosing any unit pure quaternion $\mathbf{v} \in \mathbb{S}^2$ orthogonal to $\mathbf{u}$ ($\mathbf{u}\mathbf{v} = -\mathbf{v}\mathbf{u}$), every $f : ℝ \to ℍ$ splits uniquely as

   $$
   f(x) = f_1(x) + f_2(x)\,\mathbf{v}, \qquad f_1, f_2 : ℝ \to \mathbb{C}_{\mathbf{u}}.
   $$

3. **Left-Sided Kernel Convention, Right-$ℍ$-Linearity, and Unitarity:**
   Because multiplication in $ℍ$ is non-commutative, we place every scalar-parameterized kernel $K^{\mathbf{u}}(t, x) \in \mathbb{C}_{\mathbf{u}}$ on the **left** of $f(x)$:

   $$
   \mathcal{T}^{\mathbf{u}}[f](t) = \int_{ℝ} K^{\mathbf{u}}(t, x)\,f(x)\,dx.
   $$

   Left-sided action distributes directly across the Cayley–Dickson splitting ($\mathcal{T}^{\mathbf{u}}[f] = \mathcal{T}^{\mathbf{u}}[f_1] + \mathcal{T}^{\mathbf{u}}[f_2]\,\mathbf{v}$), yielding:
   - **Right-$ℍ$-Linearity:** $\mathcal{T}^{\mathbf{u}}[f u + g w](t) = \mathcal{T}^{\mathbf{u}}[f](t)\,u + \mathcal{T}^{\mathbf{u}}[g](t)\,w$ for all $u, w \in ℍ$.
   - **Parseval / Plancherel Unitarity & Exact Inversion:** Since $\overline{K^{\mathbf{u}}(t, x)\,f(x)} = \bar{f}(x)\,\overline{K^{\mathbf{u}}(t, x)}$, the kernel conjugate meets $K^{\mathbf{u}}(t, y)$ in the middle of $\langle \mathcal{T}^{\mathbf{u}}[f], \mathcal{T}^{\mathbf{u}}[g] \rangle_{L^2}$ and cancels via $\int_{ℝ} \overline{K^{\mathbf{u}}(t, x)}\,K^{\mathbf{u}}(t, y)\,dt = δ(x - y) \in ℝ$ without requiring commutativity. Hence:

     $$
     \big\langle \mathcal{T}^{\mathbf{u}}[f],\, \mathcal{T}^{\mathbf{u}}[g] \big\rangle_{L^2} = \langle f, g \rangle_{L^2}, \qquad
     \big\|\mathcal{T}^{\mathbf{u}}[f]\big\|_{L^2} = \|f\|_{L^2}, \qquad
     (\mathcal{T}^{\mathbf{u}})^{-1}[F](x) = \int_{ℝ} \overline{K^{\mathbf{u}}(t, x)}\,F(t)\,dt.
     $$

4. **Bridging to OHLC Data and Quaternion Packet Estimation:**
   All four transforms apply to OHLC bars in two direct ways:
   - **Discrete OHLC Sequence Evaluation:** Evaluating the kernel sum over the normalized quaternion bar window $\{q_k\}_{k=t-N}^{t} \subset ℍ$ defined in `OHLC Bars in ℍ`.
   - **4-Channel Parametric Quaternion Density:** Packing the four OHLC return densities (Gaussian or NIG) into $f_k(x) = f_{k,o}(x) + f_{k,h}(x)i + f_{k,l}(x)j + f_{k,c}(x)k \in L^1(ℝ; ℍ) \cap L^2(ℝ; ℍ)$, allowing every $O(1)$ Gaussian and 16-pair Gauss–Hermite NIG closed-form integral from the complex theory to carry over componentwise.

   For any dictionary of $n$ left-sided operators $\{\mathcal{T}_0^{\mathbf{u}_0}, \dots, \mathcal{T}_{n-1}^{\mathbf{u}_{n-1}}\}$ (allowing distinct unit axes $\mathbf{u}_s \in \mathbb{S}^2$ to couple all four OHLC channels unitarily), the overdetermined $m_{\text{rows}} \times n$ **quaternion packet system** places weights $\boldsymbol{α} = (α_0, \dots, α_{n-1})^T \in ℍ^n$ on the **right**:

   $$
   \sum_{s=0}^{n-1} \mathcal{T}_s^{\mathbf{u}_s}[f_{rn+s}](x_{rn+s})\,α_s \approx \mathcal{F}^{\mathbf{u}}[f_{(r+1)n-1}](x_{(r+1)n}),
   \qquad r \in \{0, \dots, m_{\text{rows}} - 1\}.
   $$

   Writing $X = A + B j \in ℍ^{m_{\text{rows}} \times n}$ ($A, B \in \mathbb{C}^{m_{\text{rows}} \times n}$), the **complex adjoint embedding**

   $$
   χ(X) = \begin{pmatrix} A & B \\ -\bar{B} & \bar{A} \end{pmatrix} \in \mathbb{C}^{2 m_{\text{rows}} \times 2n}
   $$

   is an exact $\ell^2$-isometry ($\|χ(X)χ(\boldsymbol{α}) - χ(\mathbf{y})\|_2 = \|X\boldsymbol{α} - \mathbf{y}\|_2$), so standard column-pivoted Householder QR solves the quaternion least-squares problem to machine precision and yields the coefficient of determination:

   $$
   R^2 = 1 - \frac{\|X\boldsymbol{α} - \mathbf{y}\|_2^2}{\|\mathbf{y} - \bar{y}\mathbf{1}\|_2^2}.
   $$

5. **Strict Inclusion Hierarchy:**
   Across any fixed unit axis $\mathbf{u} \in \mathbb{S}^2$, the four transforms satisfy the exact hierarchy:

   $$
   \text{QFT}_{\mathbf{u}} \subsetneq \text{QLCT}_{\mathbf{u}} \subsetneq \text{QMPT}_{\mathbf{u}}, \qquad
   \text{QFT}_{\mathbf{u}} \subsetneq \text{QLCT}_{\mathbf{u}} \subsetneq \text{QPRT}_{\mathbf{u}}.
   $$

---

### Quaternion Fourier Transform (QFT) ###

For a fixed pure unit quaternion $\mathbf{u} \in \mathbb{S}^2$ and any $f \in L^1(ℝ; ℍ) \cap L^2(ℝ; ℍ)$, the **left-sided Quaternion Fourier Transform (QFT)** $\mathcal{F}^{\mathbf{u}}[f](t)$ is defined by the kernel $K_{\mathcal{F}}^{\mathbf{u}}(t, x) = \frac{1}{\sqrt{2π}} e^{-\mathbf{u} x t}$:

$$
\mathcal{F}^{\mathbf{u}}[f](t) = \frac{1}{\sqrt{2π}} \int_{ℝ} e^{-\mathbf{u} x t}\,f(x)\,dx, \qquad t \in ℝ.
$$

#### Inversion and Operational Properties ####

- **Unitarity and Exact Inversion:** $\mathcal{F}^{\mathbf{u}}$ is unitary on $L^2(ℝ; ℍ)$ ($\|\mathcal{F}^{\mathbf{u}}[f]\|_{L^2} = \|f\|_{L^2}$) with exact inverse:

  $$
  f(x) = (\mathcal{F}^{\mathbf{u}})^{-1}[F](x) = \frac{1}{\sqrt{2π}} \int_{ℝ} e^{\mathbf{u} x t}\,F(t)\,dt.
  $$

- **Spatial Differentiation and Coordinate Multiplication:** Integrating by parts against $e^{-\mathbf{u} x t}$ and using $\mathbf{u}^2 = -1$ gives:

  $$
  \mathcal{F}^{\mathbf{u}}\big[f'(x)\big](t) = \mathbf{u} t\,\mathcal{F}^{\mathbf{u}}[f](t), \qquad
  \mathcal{F}^{\mathbf{u}}\big[x f(x)\big](t) = \mathbf{u}\,\frac{∂}{∂ t}\mathcal{F}^{\mathbf{u}}[f](t).
  $$

- **Convolution:** For classical Lebesgue convolution $(f \star g)(x) = \int_{ℝ} f(τ)\,g(x - τ)\,dτ$, whenever $f$ takes values in $\mathbb{C}_{\mathbf{u}}$ (or $ℝ$), $\mathcal{F}^{\mathbf{u}}[f \star g](t) = \sqrt{2π}\,\mathcal{F}^{\mathbf{u}}[f](t)\,\mathcal{F}^{\mathbf{u}}[g](t)$. For general $ℍ$-valued $f = f_1 + f_2\mathbf{v}$, the $\mathbf{v}$-term flips the frequency sign via $e^{-\mathbf{u} x t}\mathbf{v} = \mathbf{v} e^{+\mathbf{u} x t}$:

  $$
  \mathcal{F}^{\mathbf{u}}[f \star g](t) = \sqrt{2π}\Big(\mathcal{F}^{\mathbf{u}}[f_1](t)\,\mathcal{F}^{\mathbf{u}}[g](t) + \mathcal{F}^{\mathbf{u}}[f_2](t)\,\mathbf{v}\,\mathcal{F}^{\mathbf{u}}[g](-t)\Big).
  $$

- **Discrete OHLC Form and Packet Target Role:** On the normalized OHLC quaternion window $\{q_k\}_{k=t-N}^{t}$, the discrete QFT evaluates as $\mathcal{F}_{\text{disc}}^{\mathbf{u}}[q](ω) = \frac{1}{\sqrt{N+1}}\sum_{k=t-N}^{t} e^{-\mathbf{u} ω k} q_k$. Across all packet systems below, $\mathcal{F}^{\mathbf{u}}$ serves as the chirp-free right-hand side target operator.

---

### Quaternion Linear Canonical Transform (QLCT) ###

Let $L = \begin{pmatrix} a & b \\ c & d \end{pmatrix} \in SL(2, ℝ)$ be a real unimodular matrix ($\det(L) = a d - b c = 1$) and fix a pure unit quaternion $\mathbf{u} \in \mathbb{S}^2$. For $f \in L^1(ℝ; ℍ) \cap L^2(ℝ; ℍ)$ and $t \in ℝ$, the **left-sided Quaternion Linear Canonical Transform (QLCT)** $\mathcal{L}_L^{\mathbf{u}}[f](t)$ is defined as:

$$
\mathcal{L}_L^{\mathbf{u}}[f](t) = \begin{cases}
\dfrac{e^{-\mathbf{u}\frac{π}{4}\operatorname{sgn}(b)}}{\sqrt{2π |b|}} \displaystyle\int_{ℝ} \exp\!\left(\frac{\mathbf{u}}{2 b}\left[a x^2 - 2 x t + d t^2\right]\right) f(x)\,dx & \text{if } b \neq 0, \\[12pt]
\dfrac{1}{\sqrt{a}}\,\exp\!\left(\dfrac{\mathbf{u} c t^2}{2 a}\right) f\!\left(\dfrac{t}{a}\right) & \text{if } b = 0,
\end{cases}
$$

where the prefactor satisfies $\frac{e^{-\mathbf{u}\frac{π}{4}\operatorname{sgn}(b)}}{\sqrt{2π |b|}} = \frac{1 - \mathbf{u}\operatorname{sgn}(b)}{2\sqrt{π |b|}} = \frac{1}{\sqrt{2π \mathbf{u} b}}$ in $\mathbb{C}_{\mathbf{u}}$.

#### Special Cases and Operational Properties ####

- **Reduction to QFT and QFrFT:** Setting $L = \begin{pmatrix} 0 & 1 \\ -1 & 0 \end{pmatrix}$ yields $\mathcal{L}_L^{\mathbf{u}}[f](t) = e^{-\mathbf{u}\frac{π}{4}}\mathcal{F}^{\mathbf{u}}[f](t)$ ($\text{QFT}_{\mathbf{u}} \subsetneq \text{QLCT}_{\mathbf{u}}$). Setting $L = \begin{pmatrix} \cos θ & \sin θ \\ -\sin θ & \cos θ \end{pmatrix} \in SO(2)$ recovers the Quaternion Fractional Fourier Transform of angle $θ$.
- **Composition, Unitarity, and Exact Inversion:** On a shared axis $\mathbf{u}$, QLCT composition follows $SL(2, ℝ)$ multiplication (up to the metaplectic Maslov phase):

  $$
  \mathcal{L}_{L_2}^{\mathbf{u}}\!\left[\mathcal{L}_{L_1}^{\mathbf{u}}[f]\right](t) = \mathcal{L}_{L_2 L_1}^{\mathbf{u}}[f](t), \qquad
  (\mathcal{L}_L^{\mathbf{u}})^{-1} = \mathcal{L}_{L^{-1}}^{\mathbf{u}}, \qquad
  L^{-1} = \begin{pmatrix} d & -b \\ -c & a \end{pmatrix}.
  $$

- **Spatial Differentiation and Coordinate Multiplication:** Integrating by parts against $K_L^{\mathbf{u}}(t, x)$ and using $a d - b c = 1$ with $\mathbf{u}^2 = -1$ gives:

  $$
  \mathcal{L}_L^{\mathbf{u}}\big[f^{(r)}(x)\big](t) = \left(a\frac{∂}{∂ t} - \mathbf{u} c t\right)^r \mathcal{L}_L^{\mathbf{u}}[f](t), \qquad
  \mathcal{L}_L^{\mathbf{u}}\big[x f(x)\big](t) = \left(\mathbf{u} b\frac{∂}{∂ t} + d t\right)\mathcal{L}_L^{\mathbf{u}}[f](t).
  $$

- **Chirp-Modulated Convolution ($b \neq 0$):** Defining $(f *_L^{\mathbf{u}} g)(x) = \frac{e^{-\mathbf{u}\frac{π}{4}\operatorname{sgn}(b)}}{\sqrt{2π |b|}} \int_{ℝ} e^{-\frac{\mathbf{u} a}{b}τ(x - τ)}\,f(τ)\,g(x - τ)\,dτ$, for $\mathbb{C}_{\mathbf{u}}$-valued $f$ we have $\mathcal{L}_L^{\mathbf{u}}[f *_L^{\mathbf{u}} g](t) = e^{-\frac{\mathbf{u} d t^2}{2 b}}\,\mathcal{L}_L^{\mathbf{u}}[f](t)\,\mathcal{L}_L^{\mathbf{u}}[g](t)$ (and for general $f = f_1 + f_2\mathbf{v}$, the $\mathbf{v}$-component couples with the conjugate-axis transform $\mathcal{L}_L^{-\mathbf{u}}[g](t)$).
- **Quaternion General Fractional Packet:** Pairing an $SL(2, ℝ)$ Iwasawa dictionary $\{L_0, \dots, L_{n-1}\}$ with unit axes $\{\mathbf{u}_0, \dots, \mathbf{u}_{n-1}\} \subset \mathbb{S}^2$ yields the right-$ℍ$-linear packet system $\sum_{s=0}^{n-1} \mathcal{L}_{L_s}^{\mathbf{u}_s}[f_{rn+s}](x_{rn+s})\,α_s \approx \mathcal{F}^{\mathbf{u}}[f_{(r+1)n-1}](x_{(r+1)n})$, solved via $χ(X)$ Householder QR.

---

### Quaternion Matrix Product Transform (QMPT) ###

Let $M \in SL(m, ℝ)$ ($m \ge 4$) and let $z = [z_1, \dots, z_m]^T \in ℝ^m$ be the binomial coordinate vector $z_r = \binom{m}{r} a^{m-r} b^r$ ($a, b \neq 0$, $|a| \neq |b|$, $\|z\|_2^2 = z^T z > 0$) from [MatrixProductTransform.md](MatrixProductTransform.md), subject to:

1. $\det(M) = 1$ ($M \in SL(m, ℝ)$, $m \ge 4$),
2. positive leading $2 \times 2$ symplectic minor $Δ_2(M) = M_{00} M_{11} - M_{01} M_{10} > 0$, inducing

   $$
   \widehat{L}(M) = \frac{1}{\sqrt{Δ_2(M)}} \begin{pmatrix} M_{00} & M_{01} \\ M_{10} & M_{11} \end{pmatrix} = \begin{pmatrix} α_M & β_M \\ γ_M & δ_M \end{pmatrix} \in SL(2, ℝ),
   $$

3. non-zero Rayleigh quotient $ρ_M = \frac{z^T M z}{z^T z} \neq 0$, defining the scale-invariant Heisenberg–Weyl phase-space displacement:

   $$
   ξ_M = ρ_M - 1 = \frac{z^T (M - I_m) z}{\|z\|_2^2} \in ℝ, \qquad
   λ_{\min}(S_M) - 1 \le ξ_M \le λ_{\max}(S_M) - 1,
   $$

   where $S_M = \frac{1}{2}(M + M^T)$.

#### Transform Definition and 3D Weyl Extension ####

For a pure unit quaternion $\mathbf{u} \in \mathbb{S}^2$ and $f \in L^1(ℝ; ℍ) \cap L^2(ℝ; ℍ)$, the **left-sided Quaternion Matrix Product Transform (QMPT)** $\mathcal{M}_{(M, z)}^{\mathbf{u}}[f](t)$ is defined across both branches by:

$$
\mathcal{M}_{(M, z)}^{\mathbf{u}}[f](t) = \begin{cases}
\dfrac{e^{-\mathbf{u}\frac{π}{4}\operatorname{sgn}(β_M)}}{\sqrt{2π |β_M|}} \displaystyle\int_{ℝ} \exp\!\left(\frac{\mathbf{u}}{2β_M}\left[α_M x^2 - 2 x t + δ_M t^2\right] + \mathbf{u}ξ_M x\right) f(x)\,dx & \text{if } β_M \neq 0, \\[12pt]
\dfrac{1}{\sqrt{α_M}}\,\exp\!\left(\dfrac{\mathbf{u}γ_M t^2}{2α_M} + \dfrac{\mathbf{u}ξ_M t}{α_M}\right) f\!\left(\dfrac{t}{α_M}\right) & \text{if } β_M = 0.
\end{cases}
$$

Equivalently, in the quaternionic Extended Metaplectic representation:

$$
\mathcal{M}_{(M, z)}^{\mathbf{u}}[f](t) = \mathcal{L}_{\widehat{L}(M)}^{\mathbf{u}}\!\left[e^{\mathbf{u}ξ_M (\cdot)}\,f\right](t) = \exp\!\left(\mathbf{u}δ_M ξ_M t - \frac{\mathbf{u}}{2}β_M δ_M ξ_M^2\right) \mathcal{L}_{\widehat{L}(M)}^{\mathbf{u}}[f](t - β_M ξ_M).
$$

- **Non-Commutative 3D Weyl Extension (Unique to $ℍ$):** Partitioning the $m$-dimensional contraction into three real Rayleigh displacements $(ξ_1, ξ_2, ξ_3) \in ℝ^3$ forms a pure-quaternion Weyl vector $\boldsymbol{ξ}_M = ξ_1 i + ξ_2 j + ξ_3 k \in \operatorname{Im}(ℍ)$. Defining $\mathcal{M}_{(M, z)}^{\mathbf{u}, \boldsymbol{ξ}_M}[f](t) = \mathcal{L}_{\widehat{L}(M)}^{\mathbf{u}}\!\left[e^{\boldsymbol{ξ}_M (\cdot)}\,f\right](t)$ remains strictly unitary on $L^2(ℝ; ℍ)$ (since $\|e^{\boldsymbol{ξ}_M x}\| = 1$) with exact inverse $e^{-\boldsymbol{ξ}_M x}\,\mathcal{L}_{\widehat{L}(M)^{-1}}^{\mathbf{u}}[F](x)$. Expanding $e^{\boldsymbol{ξ}_M x} = \cos(ω x) + \hat{\boldsymbol{ξ}}_M \sin(ω x)$ ($ω = \|\boldsymbol{ξ}_M\|$) expresses the transform analytically as a linear combination of two shifted QLCTs at $t \pm β_M ω$ while introducing genuine 3D rotational coupling across the four OHLC channels whenever $\boldsymbol{ξ}_M \nparallel \mathbf{u}$.

#### Proper Inclusion ($\text{QLCT}_{\mathbf{u}} \subsetneq \text{QMPT}_{\mathbf{u}}$) and Operational Properties ####

- **Exact Embedding:** For any $L = \begin{pmatrix} a_L & b_L \\ c_L & d_L \end{pmatrix} \in SL(2, ℝ)$, the purely real block-unimodular embedding $ι(L) = \operatorname{diag}\!\left(L,\, \begin{pmatrix} 1 & τ_L \\ 0 & 1 \end{pmatrix},\, I_{m-4}\right) \in SL(m, ℝ)$ with $τ_L = -\frac{(a_L - 1) z_1^2 + (b_L + c_L) z_1 z_2 + (d_L - 1) z_2^2}{z_3 z_4}$ satisfies $\widehat{L}(ι(L)) = L$ and $ξ_{ι(L)} = 0$, giving $\mathcal{M}_{(ι(L), z)}^{\mathbf{u}}[f](t) \equiv \mathcal{L}_L^{\mathbf{u}}[f](t)$ identically. Conversely, whenever $ξ_M \neq 0$ and $β_M \neq 0$, $\|\mathcal{M}_{(M, z)}^{\mathbf{u}}[\mathcal{N}(0, σ^2)](t)\|$ peaks uniquely at $t_* = β_M ξ_M \neq 0$, whereas every homogeneous QLCT peaks at $t = 0$. Thus $\text{QLCT}_{\mathbf{u}} \subsetneq \text{QMPT}_{\mathbf{u}}$.
- **Unitarity, Differentiation, and Coordinate Multiplication:** $\mathcal{M}_{(M, z)}^{\mathbf{u}}$ is unitary on $L^2(ℝ; ℍ)$ with $(\mathcal{M}_{(M, z)}^{\mathbf{u}})^{-1} = (\mathcal{M}_{(M, z)}^{\mathbf{u}})^*$ and satisfies:

  $$
  \mathcal{M}_{(M, z)}^{\mathbf{u}}\big[f^{(r)}(x)\big](t) = \left(α_M \frac{∂}{∂ t} - \mathbf{u}γ_M t - \mathbf{u}ξ_M\right)^r \mathcal{M}_{(M, z)}^{\mathbf{u}}[f](t), \qquad
  \mathcal{M}_{(M, z)}^{\mathbf{u}}\big[x f(x)\big](t) = \left(\mathbf{u}β_M \frac{∂}{∂ t} + δ_M t\right)\mathcal{M}_{(M, z)}^{\mathbf{u}}[f](t).
  $$

- **Quaternion Matrix Product Packet:** Pairing an $SL(16, ℝ)$ Iwasawa dictionary $\{M_0, \dots, M_{n-1}\}$ ($n = 7$) subject to the minor/skew/passband guardrails of [MatrixProductTransform.md](MatrixProductTransform.md) with unit axes $\{\mathbf{u}_0, \dots, \mathbf{u}_{n-1}\} \subset \mathbb{S}^2$ produces the right-$ℍ$-linear packet $\sum_{s=0}^{n-1} \mathcal{M}_{(M_s, z)}^{\mathbf{u}_s}[f_{rn+s}](x_{rn+s})\,α_s \approx \mathcal{F}^{\mathbf{u}}[f_{(r+1)n-1}](x_{(r+1)n})$, solved via $χ(X)$ Householder QR.

---

### Quaternion Prime Ratio Transform (QPRT) ###

Let $\mathbb{P}_{m+3} = \{p_0, p_1, \dots, p_{m+3}\}$ be the first $m + 4$ prime numbers ($m \ge 4$) and form the strictly positive prime-ratio coordinate vector $y = [y_1, \dots, y_m]^T \in ℝ_{>0}^m$ from [PrimeRatioTransform.md](PrimeRatioTransform.md):

$$
y_r = \binom{m}{r}\left(\frac{p_r}{p_{r+1}}\right)^r \left(\frac{p_{r+2}}{p_{r+3}}\right)^{m - r} > 0, \qquad r = 1, \dots, m.
$$

Because every consecutive prime ratio satisfies $\frac{2}{3} \le \frac{p_r}{p_{r+1}} < 1$, $y$ breaks Veronese geometric symmetry via unique prime factorization and, at $m = 20$, concentrates $91.1\%$ of $\|y\|_2^2$ on the twin-prime interior plateau $(y_9, y_{10}, y_{11}, y_{12})$ — nearly orthogonal to the leading $2 \times 2$ symplectic coordinates $(y_1, y_2)$.

Given $M \in SL(m, ℝ)$ with $Δ_2(M) > 0$ (inducing $\widehat{L}(M) = \begin{pmatrix} α_M & β_M \\ γ_M & δ_M \end{pmatrix} \in SL(2, ℝ)$) and $y^T M y \neq 0$, define the Rayleigh-normalized twin-prime Weyl displacement:

$$
ρ_{(M, y)} = \frac{y^T M y}{y^T y} \in ℝ \setminus \{0\}, \qquad
ξ_{(M, y)} = ρ_{(M, y)} - 1 = \frac{y^T (M - I_m) y}{\|y\|_2^2} \in ℝ.
$$

#### Transform Definition and Twin-Prime 3D Weyl Coupling ####

For a pure unit quaternion $\mathbf{u} \in \mathbb{S}^2$ and $f \in L^1(ℝ; ℍ) \cap L^2(ℝ; ℍ)$, the **left-sided Quaternion Prime Ratio Transform (QPRT)** $\wp_{(M, y)}^{\mathbf{u}}[f](t)$ is defined across both branches as:

$$
\wp_{(M, y)}^{\mathbf{u}}[f](t) = \begin{cases}
\dfrac{e^{-\mathbf{u}\frac{π}{4}\operatorname{sgn}(β_M)}}{\sqrt{2π |β_M|}} \displaystyle\int_{ℝ} \exp\!\left(\frac{\mathbf{u}}{2β_M}\left[α_M x^2 - 2 x t + δ_M t^2\right] + \mathbf{u}ξ_{(M, y)} x\right) f(x)\,dx & \text{if } β_M \neq 0, \\[12pt]
\dfrac{1}{\sqrt{α_M}}\,\exp\!\left(\dfrac{\mathbf{u}γ_M t^2}{2α_M} + \dfrac{\mathbf{u}ξ_{(M, y)} t}{α_M}\right) f\!\left(\dfrac{t}{α_M}\right) & \text{if } β_M = 0,
\end{cases}
$$

which factors identically as $\wp_{(M, y)}^{\mathbf{u}}[f](t) = \mathcal{L}_{\widehat{L}(M)}^{\mathbf{u}}\!\left[e^{\mathbf{u}ξ_{(M, y)} (\cdot)}\,f\right](t)$. Splitting the interior prime-ratio support at $m = 20$ into three disjoint mode bands — e.g., $y^{(1)}$ (lower interior $y_6, \dots, y_8$), $y^{(2)}$ (twin-prime core $y_9, \dots, y_{12}$), and $y^{(3)}$ (upper interior $y_{13}, \dots, y_{15}$) — naturally induces a unitary 3D pure-quaternion Weyl vector $\boldsymbol{ξ}_{(M, y)} = ξ_{(M, y^{(1)})} i + ξ_{(M, y^{(2)})} j + ξ_{(M, y^{(3)})} k \in \operatorname{Im}(ℍ)$ that couples all four OHLC channels while staying decoupled from the leading $2 \times 2$ symplectic block $\widehat{L}(M)$.

#### Proper Inclusion ($\text{QLCT}_{\mathbf{u}} \subsetneq \text{QPRT}_{\mathbf{u}}$) and Operational Properties ####

- **Exact Embedding:** For any $L = \begin{pmatrix} a_L & b_L \\ c_L & d_L \end{pmatrix} \in SL(2, ℝ)$, the purely real block-unimodular embedding $ι_y(L) = \operatorname{diag}\!\left(L,\, \begin{pmatrix} 1 & τ_L \\ 0 & 1 \end{pmatrix},\, I_{m-4}\right) \in SL(m, ℝ)$ with $τ_L = -\frac{(a_L - 1) y_1^2 + (b_L + c_L) y_1 y_2 + (d_L - 1) y_2^2}{y_3 y_4} = \mathcal{O}(10^{-2})$ (at $m = 20$) yields $\widehat{L}(ι_y(L)) = L$ and $ξ_{(ι_y(L), y)} = 0$, proving $\wp_{(ι_y(L), y)}^{\mathbf{u}}[f](t) \equiv \mathcal{L}_L^{\mathbf{u}}[f](t)$, while any $M$ with $ξ_{(M, y)} \neq 0, β_M \neq 0$ shifts the Gaussian modulus peak to $t_* = β_M ξ_{(M, y)} \neq 0$, establishing $\text{QLCT}_{\mathbf{u}} \subsetneq \text{QPRT}_{\mathbf{u}}$.
- **Unitarity, Differentiation, and Coordinate Multiplication:** $\wp_{(M, y)}^{\mathbf{u}}$ is unitary on $L^2(ℝ; ℍ)$ with $(\wp_{(M, y)}^{\mathbf{u}})^{-1} = (\wp_{(M, y)}^{\mathbf{u}})^*$ and satisfies:

  $$
  \wp_{(M, y)}^{\mathbf{u}}\big[f^{(r)}(x)\big](t) = \left(α_M \frac{∂}{∂ t} - \mathbf{u}γ_M t - \mathbf{u}ξ_{(M, y)}\right)^r \wp_{(M, y)}^{\mathbf{u}}[f](t), \qquad
  \wp_{(M, y)}^{\mathbf{u}}\big[x f(x)\big](t) = \left(\mathbf{u}β_M \frac{∂}{∂ t} + δ_M t\right)\wp_{(M, y)}^{\mathbf{u}}[f](t).
  $$

- **Quaternion Prime Ratio Packet:** Pairing the interior-coupled $SL(20, ℝ)$ dictionary $\{M_0, \dots, M_{n-1}\}$ ($n = 9$) of [PrimeRatioTransform.md](PrimeRatioTransform.md) with unit axes $\{\mathbf{u}_0, \dots, \mathbf{u}_{n-1}\} \subset \mathbb{S}^2$ yields the right-$ℍ$-linear packet $\sum_{s=0}^{n-1} \wp_{(M_s, y)}^{\mathbf{u}_s}[f_{rn+s}](x_{rn+s})\,α_s \approx \mathcal{F}^{\mathbf{u}}[f_{(r+1)n-1}](x_{(r+1)n})$, solved to full precision via $χ(X)$ Householder QR.

---

## Quaternion Matrix Product PDE Packet ##

We extend Formulation C of [PDEAndMatrixTransform.md](PDEAndMatrixTransform.md) to $ℍ$, coupling a pruned **4-term linear Telegrapher / Fokker–Planck PDE core** in the left-sided quaternionic Extended Metaplectic domain with a multi-scale **$SL(m, ℝ)$ quaternion wave-packet basis** against a **chirp-free forward target transform** on the right-hand side.

Because every quaternion equation supplies **four real constraints** instead of two, the quaternionic PDE packet jointly captures intra-bar OHLC microstructure (close returns, overnight gaps, upper/lower wicks) while achieving **shorter lookback windows** than its complex counterpart at equal residual degrees of freedom, and remaining drop-in compatible with the continuous 6-field transform-state interface (`p`, `r_squared`, `predicted_return`, `weyl_bias`, `spectral_centroid`, `coeff_drift`).

### Standardized 4-Channel OHLC Density and $\mathcal{M}^{\mathbf{u}}$-Domain PDE Core ###

To keep spatial derivatives $∂_x u_k$ and $∂_{xx} u_k$ well-conditioned and avoid collinearity across raw OHLC ratios, map each bar $k$ into four **decorrelated log-OHLC return channels**:

$$
r_{k,0} = \ln\!\left(\frac{c_k}{c_{k-1}}\right), \qquad
r_{k,1} = \ln\!\left(\frac{o_k}{c_{k-1}}\right), \qquad
r_{k,2} = \ln\!\left(\frac{h_k}{\max(o_k, c_k)}\right), \qquad
r_{k,3} = \ln\!\left(\frac{\min(o_k, c_k)}{l_k}\right),
$$

representing close-to-close return, overnight gap, upper-wick extension, and lower-wick excursion, respectively. Standardizing each channel by its trailing slow-window standard deviation $s_d > 0$ ($N_s = 360$, $d \in \{0, 1, 2, 3\}$) gives standardized coordinates $x_{k,d} = r_{k,d} / s_d$ and standardized PDFs $u_{k,d}(x) = s_d\,f_{k,d}(s_d x)$ (Gaussian $\mathcal{N}$ or Hyperbolic $\text{NIG}$ with $λ = -\frac{1}{2}$), packed into the **4-channel quaternion density**:

$$
u_k(x) = u_{k,0}(x) + u_{k,1}(x)\,i + u_{k,2}(x)\,j + u_{k,3}(x)\,k \in L^1(ℝ; ℍ) \cap L^2(ℝ; ℍ).
$$

*(Note: Standard componentwise log-returns $\ln(\hat{o}_k), \ln(\hat{h}_k), \ln(\hat{l}_k), \ln(\hat{c}_k)$ from `OHLC Bars in ℍ` satisfy the exact same formalism; the decorrelated basis above is preferred numerically to lower matrix condition numbers.)*

#### Eulerian Backward Time Differences and Spatial Intertwining ####

Holding the standardized evaluation coordinate $x \in ℝ$ fixed across bars $k, k-1, k-2$, define the causal Eulerian time differences:

$$
Δ_t u_k(x) = u_k(x) - u_{k-1}(x), \qquad
Δ_t^2 u_k(x) = u_k(x) - 2 u_{k-1}(x) + u_{k-2}(x).
$$

Because any fixed left-sided operator $\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}$ ($M_{\text{pde}} \in SL(m, ℝ)$, $Δ_2(M_{\text{pde}}) > 0$, $β_0 \neq 0$, $\mathbf{u} \in \mathbb{S}^2$) is linear and time-independent, Eulerian differences commute identically with $\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}$, while spatial derivatives obey the intertwining identity $\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[∂_x^r u](t) = (Λ_0^{\mathbf{u}})^r\,\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[u](t)$ with $Λ_0^{\mathbf{u}} = α_0 \frac{∂}{∂ t} - \mathbf{u}γ_0 t - \mathbf{u}ξ_0$.

Applying $\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}$ to the right-$ℍ$-linear 4-term Telegrapher / Fokker–Planck PDE core $\mathcal{D}_{\boldsymbol{θ}}[u_k]$ ($\boldsymbol{θ} = (A, B, C, D)^T$) evaluated at standardized close coordinate $t = x_{k,0}$ yields:

$$
\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}\!\big[\mathcal{D}_{\boldsymbol{θ}}[u_k]\big](x_{k,0})
= \mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[Δ_t^2 u_k](x_{k,0})\,A
+ \mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[Δ_t u_k](x_{k,0})\,B
+ \mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[∂_{xx} u_k](x_{k,0})\,C
+ \mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[∂_x u_k](x_{k,0})\,D.
$$

#### Closed-Form Evaluation for Gaussian and Hyperbolic NIG Channels ####

Let $t_{\text{eff}} = t - β_0 ξ_0$ and $e_0 = 1, e_1 = i, e_2 = j, e_3 = k$. Since left-sided $\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}$ acts independently on each real component density $u_{k,d}(x)$ and commutes with the basis units $e_d$ on the right:

- **Gaussian Channels ($u_{k,d} = \mathcal{N}(μ_{k,d}, σ_{k,d}^2)$):** Each channel admits exact $O(1)$ cancellation-free algebraic multipliers in $\mathbb{C}_{\mathbf{u}}$:

  $$
  q_1^{\mathbf{u}}(t;\,μ, σ^2) = \frac{\mathbf{u}\,(t_{\text{eff}} - α_0 μ)}{β_0 - \mathbf{u}α_0 σ^2}, \qquad
  q_2^{\mathbf{u}}(t;\,μ, σ^2) = \big(q_1^{\mathbf{u}}(t;\,μ, σ^2)\big)^2 + \frac{\mathbf{u}α_0}{β_0 - \mathbf{u}α_0 σ^2},
  $$

  $$
  \mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[∂_x^r u_k](t) = \sum_{d=0}^{3} q_r^{\mathbf{u}}(t;\,μ_{k,d}, σ_{k,d}^2)\,\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[u_{k,d}](t)\,e_d \qquad (r \in \{1, 2\}).
  $$

- **Chirp-Free PDE Anchor Fast Path ($α_0 = 0, β_0 \neq 0$ — Recommended for Production):** When $α_0 = 0$, the multipliers become independent of channel parameters:

  $$
  q_1^{\mathbf{u}}(t) = \frac{\mathbf{u}\,t_{\text{eff}}}{β_0}, \qquad
  q_2^{\mathbf{u}}(t) = -\frac{t_{\text{eff}}^2}{β_0^2},
  $$

  so **both 4-channel Gaussian and 4-channel Hyperbolic NIG PDE entries execute in $O(1)$ elementary closed form with zero quadrature**:

  $$
  \mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[∂_x u_k](t) = \frac{\mathbf{u}\,t_{\text{eff}}}{β_0}\,\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[u_k](t), \qquad
  \mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[∂_{xx} u_k](t) = -\frac{t_{\text{eff}}^2}{β_0^2}\,\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[u_k](t).
  $$

- **General Symplectic NIG Anchor ($α_0 \neq 0, β_0 \neq 0$):** Each channel $d \in \{0, 1, 2, 3\}$ reuses the 16-pair symmetric Gauss–Hermite Inverse Gaussian subordinator quadrature of [PDEAndMatrixTransform.md](PDEAndMatrixTransform.md) with $i \mapsto \mathbf{u}$.

#### Chirp-Free Forward Target Right-Hand Side ####

Choose a unimodular chirp-free target matrix $M_{\text{rhs}} \in SL(m, ℝ)$ with $\widehat{L}(M_{\text{rhs}}) = \begin{pmatrix} 0 & β_{\text{rhs}} \\ -β_{\text{rhs}}^{-1} & 0 \end{pmatrix}$ ($α_{\text{rhs}} = δ_{\text{rhs}} = 0$, $β_{\text{rhs}} \neq 0$) and Rayleigh-normalized shift $ξ_{\text{rhs}} = \frac{v^T M_{\text{rhs}} v}{v^T v} - 1$. At shifted frequency $ω = ξ_{\text{rhs}} - \frac{x_{k+1,0}}{β_{\text{rhs}}}$ and prefactor $c_{β_{\text{rhs}}}^{\mathbf{u}} = \frac{e^{-\mathbf{u}\frac{π}{4}\operatorname{sgn}(β_{\text{rhs}})}}{\sqrt{2π |β_{\text{rhs}}|}}$, the target $b_k = \mathcal{M}_{(M_{\text{rhs}}, v)}^{\mathbf{u}}[u_k](x_{k+1,0}) \in ℍ$ evaluates in $O(1)$ closed form for both density families:

$$
b_k = c_{β_{\text{rhs}}}^{\mathbf{u}} \sum_{d=0}^{3} φ_{k,d}^{\mathbf{u}}(ω)\,e_d,
$$

where $φ_{k,d}^{\mathbf{u}}(ω) = \exp\!\left(\mathbf{u}μ_{k,d}ω - \frac{1}{2}σ_{k,d}^2 ω^2\right)$ for Gaussian and $φ_{k,d}^{\mathbf{u}}(ω) = \exp\!\left(\mathbf{u}μ_{k,d}ω + σ_{k,d}\!\left(γ_{k,d} - \sqrt{γ_{k,d}^2 + ω^2 - 2\mathbf{u}β_{k,d}ω}\right)\right)$ for NIG. Setting $M_{\text{rhs}} = ι_v(J_2)$ recovers the classical QFT target, and setting $M_{\text{pde}} = M_{\text{rhs}}$ makes both the PDE block $W$ and target $\mathbf{b}$ execute in $O(1)$ closed form.

---

### General Case: Quaternion Matrix Product PDE Packet (QMPT-PDE) ###

Specialize the contraction vector to the degree-16 binomial vector $v = z = [z_1, \dots, z_{16}]^T \in ℝ^{16}$ ($z_r = \binom{16}{r} a^{16-r} b^r$, $a = 1.0$, $b = \frac{1}{16}$, $\|z\|_2^2 \approx 1.2392$) and pair an $SL(16, ℝ)$ Iwasawa dictionary $\{M_0, \dots, M_{n-1}\}$ ($n = 7$, subject to the minor, symmetric-dominance, passband, and Weyl guardrails of [PDEAndMatrixTransform.md](PDEAndMatrixTransform.md)) with unit pure-quaternion axes $\{\mathbf{u}_0, \dots, \mathbf{u}_{n-1}\} \subset \mathbb{S}^2$.

#### Coupled Stride-$n$ System in $ℍ$ ####

For each block row $r = 0, 1, \dots, m_{\text{rows}} - 1$ with terminal bar $k_r = (r + 1) n - 1$ ($k_0 = n - 1 \ge 2$), assemble the right-$ℍ$-linear coupled system:

$$
\begin{cases}
\begin{aligned}
&\Big(\mathcal{M}_{(M_{\text{pde}}, z)}^{\mathbf{u}}[Δ_t^2 u_{n-1}](x_{n-1,0})\,A + \mathcal{M}_{(M_{\text{pde}}, z)}^{\mathbf{u}}[Δ_t u_{n-1}](x_{n-1,0})\,B + \mathcal{M}_{(M_{\text{pde}}, z)}^{\mathbf{u}}[∂_{xx} u_{n-1}](x_{n-1,0})\,C + \mathcal{M}_{(M_{\text{pde}}, z)}^{\mathbf{u}}[∂_x u_{n-1}](x_{n-1,0})\,D\Big) \\
&\qquad + \sum_{s=0}^{n-1} \mathcal{M}_{(M_s, z)}^{\mathbf{u}_s}[u_s](x_{s,0})\,α_s \;=\; \mathcal{M}_{(M_{\text{rhs}}, z)}^{\mathbf{u}}[u_{n-1}](x_{n,0}) \\[8pt]
&\hspace{4.5cm} \vdots \\[6pt]
&\Big(\mathcal{M}_{(M_{\text{pde}}, z)}^{\mathbf{u}}[Δ_t^2 u_{k_{m_{\text{rows}}-1}}](x_{k_{m_{\text{rows}}-1},0})\,A + \mathcal{M}_{(M_{\text{pde}}, z)}^{\mathbf{u}}[Δ_t u_{k_{m_{\text{rows}}-1}}](x_{k_{m_{\text{rows}}-1},0})\,B + \mathcal{M}_{(M_{\text{pde}}, z)}^{\mathbf{u}}[∂_{xx} u_{k_{m_{\text{rows}}-1}}](x_{k_{m_{\text{rows}}-1},0})\,C + \mathcal{M}_{(M_{\text{pde}}, z)}^{\mathbf{u}}[∂_x u_{k_{m_{\text{rows}}-1}}](x_{k_{m_{\text{rows}}-1},0})\,D\Big) \\
&\qquad + \sum_{s=0}^{n-1} \mathcal{M}_{(M_s, z)}^{\mathbf{u}_s}[u_{(m_{\text{rows}}-1)n + s}](x_{(m_{\text{rows}}-1)n + s,0})\,α_s \;=\; \mathcal{M}_{(M_{\text{rhs}}, z)}^{\mathbf{u}}[u_{m_{\text{rows}} n - 1}](x_{m_{\text{rows}} n, 0})
\end{aligned}
\end{cases}
$$

Compactly, $W\boldsymbol{θ} + P\boldsymbol{α} \approx \mathbf{b}$ with $W \in ℍ^{m_{\text{rows}} \times 4}$, $P \in ℍ^{m_{\text{rows}} \times n}$, and $\mathbf{b} \in ℍ^{m_{\text{rows}}}$.

#### Solve Mode 1 (Recommended): Mixed Real-PDE + Quaternion-Packet ####

Constraining $\boldsymbol{θ} = (A, B, C, D)^T \in ℝ^4$ preserves exact physical damping ($B \le 0$) and forward diffusion ($C > 0$) while letting $\boldsymbol{α} \in ℍ^n$ couple all four OHLC channels. For any quaternion entry $p = p_0 + p_1 i + p_2 j + p_3 k$, its $4 \times 4$ real left-multiplication matrix is:

$$
L(p) = \begin{pmatrix}
p_0 & -p_1 & -p_2 & -p_3 \\
p_1 & p_0 & -p_3 & p_2 \\
p_2 & p_3 & p_0 & -p_1 \\
p_3 & -p_2 & p_1 & p_0
\end{pmatrix} \in ℝ^{4 \times 4}.
$$

Decomposing $W = W^{(0)} + W^{(1)} i + W^{(2)} j + W^{(3)} k$ and $\mathbf{b} = \mathbf{b}^{(0)} + \mathbf{b}^{(1)} i + \mathbf{b}^{(2)} j + \mathbf{b}^{(3)} k$ yields the **strictly real $4 m_{\text{rows}} \times (4 n + 4)$ Ridge-QR system**:

$$
\underbrace{\begin{pmatrix}
W^{(0)} & P^{(0)} & -P^{(1)} & -P^{(2)} & -P^{(3)} \\
W^{(1)} & P^{(1)} & P^{(0)} & -P^{(3)} & P^{(2)} \\
W^{(2)} & P^{(2)} & P^{(3)} & P^{(0)} & -P^{(1)} \\
W^{(3)} & P^{(3)} & -P^{(2)} & P^{(1)} & P^{(0)}
\end{pmatrix}}_{X_{ℝ} \in ℝ^{4 m_{\text{rows}} \times (4n + 4)}}
\underbrace{\begin{pmatrix}
\boldsymbol{θ} \\
\boldsymbol{α}^{(0)} \\
\boldsymbol{α}^{(1)} \\
\boldsymbol{α}^{(2)} \\
\boldsymbol{α}^{(3)}
\end{pmatrix}}_{\mathbf{c}_{ℝ} \in ℝ^{4n + 4}}
\;\approx\;
\underbrace{\begin{pmatrix}
\mathbf{b}^{(0)} \\
\mathbf{b}^{(1)} \\
\mathbf{b}^{(2)} \\
\mathbf{b}^{(3)}
\end{pmatrix}}_{\mathbf{b}_{ℝ} \in ℝ^{4 m_{\text{rows}}}},
\qquad
\mathbf{c}_{ℝ}^* = \arg\min_{\mathbf{c}_{ℝ}} \Big(\|X_{ℝ}\mathbf{c}_{ℝ} - \mathbf{b}_{ℝ}\|_2^2 + λ\|\mathbf{c}_{ℝ}\|_2^2\Big)
$$

with $λ \approx 10^{-4}$ and exact residual identity $\|W\boldsymbol{θ} + P\boldsymbol{α} - \mathbf{b}\|_2^2 \equiv \|X_{ℝ}\mathbf{c}_{ℝ} - \mathbf{b}_{ℝ}\|_2^2$. Strict overdetermination requires $4 m_{\text{rows}} > 4n + 4 \iff m_{\text{rows}} \ge n + 2$. For **$n = 7$**, choosing **$m_{\text{rows}} = n + 2 = 9$** yields a **$36 \times 32$ real** system with **$\text{df}_{\text{res}} = 4$ real** over only **$63$ bars** (down from $77$ bars in the complex formulation).

#### Solve Mode 2 (Optional): Full-Quaternion Spin-Coupled Dispersive PDE ####

Allowing $\boldsymbol{θ} \in ℍ^4$ alongside $\boldsymbol{α} \in ℍ^7$ upgrades the PDE core to a **4-channel spin-coupled dispersive wave-packet operator** (where $\operatorname{Im}(C) \in \operatorname{Im}(ℍ)$ mixes dispersion across OHLC channels). Applying the isometric complex adjoint $χ : ℍ^{m_{\text{rows}} \times (n+4)} \hookrightarrow \mathbb{C}^{2 m_{\text{rows}} \times 2(n+4)}$ directly to $[W \mid P]$ gives the complex Ridge-QR system:

$$
χ\!\big(\begin{pmatrix} W & P \end{pmatrix}\big)\,χ\!\begin{pmatrix} \boldsymbol{θ} \\ \boldsymbol{α} \end{pmatrix} \;\approx\; χ(\mathbf{b}).
$$

Maintaining $\text{df}_{\text{res}} = 4$ real requires **$m_{\text{rows}} = n + 5 = 12$**, yielding a **$24 \times 22$ complex** system over an **$84$-bar** lookback window, with physical stability monitored on the scalar parts $\operatorname{Sc}(B) \le 0$ and $\operatorname{Sc}(C) > 0$.

---

### Specialization Case: Quaternion Prime Ratio PDE Packet (QPRT-PDE) ###

The **Specialization Case** replaces the binomial vector $z \in ℝ^{16}$ with the number-theoretic **prime-ratio vector $v = y = [y_1, \dots, y_{20}]^T \in ℝ_{>0}^{20}$** ($y_r = \binom{20}{r}\left(\frac{p_r}{p_{r+1}}\right)^r \left(\frac{p_{r+2}}{p_{r+3}}\right)^{20-r}$) and the interior-coupled $SL(20, ℝ)$ dictionary $\{M_0, \dots, M_{n-1}\}$ ($n = 9$, or compact $n = 7$) of [PDEAndMatrixTransform.md](PDEAndMatrixTransform.md), paired with unit axes $\{\mathbf{u}_0, \dots, \mathbf{u}_{n-1}\} \subset \mathbb{S}^2$.

Because $91.1\%$ of $\|y\|_2^2$ resides on the twin-prime interior plateau $(y_9, \dots, y_{12})$ while $(y_1, y_2)$ carry $8.03 \times 10^{-7}\%$, the leading symplectic block $\widehat{L}(M)$ and the Rayleigh-normalized Weyl shift $ξ_{(M, y)} = \frac{y^T (M - I_{20}) y}{\|y\|_2^2}$ (or the 3-band interior pure-quaternion Weyl vector $\boldsymbol{ξ}_{(M, y)} \in \operatorname{Im}(ℍ)$) act on nearly orthogonal subspaces of $SL(20, ℝ)$.

#### Coupled Stride-$n$ System in $ℍ$ ####

For $n = 9$ (or compact $n = 7$) and block rows $r = 0, \dots, m_{\text{rows}} - 1$ ($k_r = (r+1)n - 1$), define $W^{(y)} \in ℍ^{m_{\text{rows}} \times 4}$, $P^{(y)} \in ℍ^{m_{\text{rows}} \times n}$, and $\mathbf{b}^{(y)} \in ℍ^{m_{\text{rows}}}$:

$$
W^{(y)}_{r,:} = \Big[\,\wp_{(M_{\text{pde}}, y)}^{\mathbf{u}}[Δ_t^2 u_{k_r}](x_{k_r,0}),\;\; \wp_{(M_{\text{pde}}, y)}^{\mathbf{u}}[Δ_t u_{k_r}](x_{k_r,0}),\;\; \wp_{(M_{\text{pde}}, y)}^{\mathbf{u}}[∂_{xx} u_{k_r}](x_{k_r,0}),\;\; \wp_{(M_{\text{pde}}, y)}^{\mathbf{u}}[∂_x u_{k_r}](x_{k_r,0})\,\Big],
$$

$$
P^{(y)}_{r,s} = \wp_{(M_s, y)}^{\mathbf{u}_s}[u_{rn+s}](x_{rn+s,0}), \qquad
b^{(y)}_r = \wp_{(M_{\text{rhs}}, y)}^{\mathbf{u}}[u_{k_r}](x_{k_r+1,0}),
$$

solving $W^{(y)}\boldsymbol{θ} + P^{(y)}\boldsymbol{α} \approx \mathbf{b}^{(y)}$ under the exact same Mode 1 (real-stacked Ridge-QR) or Mode 2 (complex-adjoint $χ$ Ridge-QR) solvers:

| Configuration | Group & Vector | Atoms $n$ | Rows $m_{\text{rows}}$ | Solve Mode | System Size | $\text{df}_{\text{res}}$ (Real) | Window ($m_{\text{rows}} n$) |
| :--- | :--- | :---: | :---: | :--- | :---: | :---: | :---: |
| **General `QMPT-PDE`** | $SL(16, ℝ)$, binomial $z$ | $7$ | $9$ | Mode 1: Real PDE + $ℍ$-Packet | $36 \times 32$ (real) | $4$ | $63$ bars |
| **General `QMPT-PDE` (Full $ℍ$)** | $SL(16, ℝ)$, binomial $z$ | $7$ | $12$ | Mode 2: Full-$ℍ$ Dispersive | $24 \times 22$ ($\mathbb{C}$ via $χ$) | $4$ | $84$ bars |
| **Prime Ratio `QPRT-PDE` (Full)** | $SL(20, ℝ)$, prime $y$ | $9$ | $11$ | Mode 1: Real PDE + $ℍ$-Packet | $44 \times 40$ (real) | $4$ | $99$ bars |
| **Prime Ratio `QPRT-PDE` (Full $ℍ$)** | $SL(20, ℝ)$, prime $y$ | $9$ | $14$ | Mode 2: Full-$ℍ$ Dispersive | $28 \times 26$ ($\mathbb{C}$ via $χ$) | $4$ | $126$ bars |
| **Prime Ratio `QPRT-PDE` (Compact)** | $SL(20, ℝ)$, prime $y$ | $7$ | $9$ | Mode 1: Real PDE + $ℍ$-Packet | $36 \times 32$ (real) | $4$ | $63$ bars |

Setting $\boldsymbol{θ} = \mathbf{0}$ and $M_{\text{rhs}} = ι_v(J_2)$ recovers the pure `QPRT`, `QMPT`, and `QLCT` packets as exact special cases; restricting $u_k$ to the real close channel $u_{k,0}$ and $\mathbf{u}_s = i$ recovers complex Formulation C of [PDEAndMatrixTransform.md](PDEAndMatrixTransform.md) identically.

---

### Forward Synthesis, Return Inversion, and Continuous Diagnostics ###

At the latest closed session bar $t = m_{\text{rows}} n$, assemble the strictly causal forward rows $\mathbf{w}_{\text{fwd}}^T \in ℍ^{1 \times 4}$ and $\mathbf{p}_{\text{fwd}}^T \in ℍ^{1 \times n}$ from bars $\{t - n + 1, \dots, t\}$ and synthesize the predicted quaternion target:

$$
\hat{b}_{\text{fwd}} = \mathbf{w}_{\text{fwd}}^T \boldsymbol{θ} + \mathbf{p}_{\text{fwd}}^T \boldsymbol{α} \;\approx\; \mathcal{M}_{(M_{\text{rhs}}, v)}^{\mathbf{u}}[u_t](x_{t+1, 0}) \in ℍ.
$$

- **Goodness-of-Fit Coherence (`r_squared`):**
  $$
  R^2 = 1 - \frac{\|W\boldsymbol{θ} + P\boldsymbol{α} - \mathbf{b}\|_2^2}{\|\mathbf{b} - \bar{b}\mathbf{1}\|_2^2}, \qquad \bar{b} = \frac{1}{m_{\text{rows}}}\sum_{r=0}^{m_{\text{rows}}-1} b_r \in ℍ.
  $$

- **One-Step Expected Return Inversion (`predicted_return`, $\hat{r}_{t+1}$):**
  Because $M_{\text{rhs}}$ is chirp-free, the synthesized target depends on the unknown standardized close return $x_{t+1,0}$ solely through the scalar shifted frequency $ω = ξ_{\text{rhs}} - \frac{x_{t+1,0}}{β_{\text{rhs}}}$. Minimizing the 1D quaternion discrepancy

  $$
  \hat{ω} = \arg\min_{ω \in ℝ} \left\|\,c_{β_{\text{rhs}}}^{\mathbf{u}} \sum_{d=0}^{3} φ_{t,d}^{\mathbf{u}}(ω)\,e_d - \hat{b}_{\text{fwd}}\,\right\|^2
  $$

  (initialized from closed-form Gaussian/NIG inversion on the close channel and refined in 1–2 scalar Gauss–Newton steps; or exact closed form when the RHS target is restricted to $u_{t,0}$) maps directly back to the standardized and raw one-step close-return forecasts:

  $$
  \hat{x}_{t+1, 0} = β_{\text{rhs}}\big(ξ_{\text{rhs}} - \hat{ω}\big), \qquad
  \hat{r}_{t+1} = s_0\,\hat{x}_{t+1, 0}.
  $$

- **Drop-In 6-Field Continuous State & PDE Stability Diagnostics:**
  Every solved bar exports the full diagnostic interface compatible with `tuxedocat` and [portfolio-backtest.py](../toolchain/portfolio-backtest.py):
  - `p` — Trailing close-channel tail probability $p = \int_{-\infty}^{x_{t,0}} u_{t-1,0}(ζ)\,dζ \in [0, 1]$ (gating the binary mask when $R^2 > 0.95$).
  - `r_squared` — Joint quaternion PDE + packet coherence $R^2$.
  - `predicted_return` — Forward-inverted expected close log return $\hat{r}_{t+1}$.
  - `weyl_bias` — Quaternion energy-weighted Weyl bias $\bar{ξ} = \dfrac{\sum_{s=0}^{n-1} \|α_s\|^2 ξ_{(M_s, v)}}{\sum_{s=0}^{n-1} \|α_s\|^2}$.
  - `spectral_centroid` — Energy-weighted canonical frequency centroid $\bar{ν} = \dfrac{\sum_{s=0}^{n-1} \|α_s\|^2 |ν_s|}{\sum_{s=0}^{n-1} \|α_s\|^2}$.
  - `coeff_drift` — Relative state-vector drift $d_{\mathbf{c}} = \dfrac{\|\mathbf{c}_t - \mathbf{c}_{t-1}\|_2}{\|\mathbf{c}_{t-1}\|_2}$ across $\mathbf{c}_t = (\boldsymbol{θ}_t, \boldsymbol{α}_t)$.
  - **PDE Regime Indicators:** Damping stability $\operatorname{Sc}(B) \le 0$, forward diffusion $\operatorname{Sc}(C) > 0$, and PDE-to-packet energy share $η_{\text{pde}} = \dfrac{\|W\boldsymbol{θ}\|_2^2}{\|W\boldsymbol{θ}\|_2^2 + \|P\boldsymbol{α}\|_2^2} \in [0, 1]$.

## Quaternion-Based Distributions ##

Consider the normalized sequence of $N + 1$ relative OHLC bars $\{q_k\}_{k=t-N}^{t} \subset ℍ$ introduced in **OHLC Bars in $ℍ$**. Radially projecting each non-zero bar onto the unit 3-sphere $\mathbb{S}^3 \subset ℝ^4$ via $\mathbf{q}_k = q_k / \lVert q_k \rVert_2$ isolates the bar's directional OHLC geometry from its overall volatility magnitude $r_k = \lVert q_k \rVert_2$. A quaternion-based directional distribution then models the probability $P(\mathbf{q} \in A) = \int_A f(\mathbf{q})\,dσ(\mathbf{q})$ that a unit quaternion $\mathbf{q}$ lies in a given measurable region $A \subset \mathbb{S}^3$ on the unit hypersphere (the $p = 4$ instance of $\mathbb{S}^{p-1} \subset ℝ^p$).

### OHLC Modeling Prerequisites on $\mathbb{S}^3$ ###

To apply spherical distributions rigorously to financial OHLC quaternions rather than undirected 3D rotations, three structural adaptations are required across both the Gaussian and Hyperbolic families below:

1. **Radial–Directional Factorization (Preserving Volatility Amplitude):** Projecting $q_k \mapsto \mathbf{q}_k = q_k / r_k$ collapses scale: a quiet $+0.05\%$ session and a $+8.0\%$ breakout with identical OHLC proportions map to the exact same point on $\mathbb{S}^3$. Writing $q_k = r_k \mathbf{q}_k$ ($r_k = \lVert q_k \rVert_2 > 0$, $\mathbf{q}_k \in \mathbb{S}^3$), the full bar distribution is therefore factored into a positive-support volatility magnitude law and a unit-sphere directional law:

   $$
   p(q_k) = f_{\text{rad}}(r_k \mid \mathbf{q}_k)\,f_{\text{dir}}(\mathbf{q}_k)
   \qquad \text{(or } p(q_k) = f_{\text{rad}}(r_k)\,f_{\text{dir}}(\mathbf{q}_k) \text{ under radial–directional separation)},
   $$

   where $f_{\text{rad}}$ models bar amplitude (e.g., Log-Normal or $\operatorname{GIG}$ calibrated to trailing bar volatility) and $f_{\text{dir}}$ is one of the directional densities on $\mathbb{S}^3$ below.

2. **Minimum Trailing Estimation Window and Flat-Bar Filtering:** In **OHLC Bars in $ℍ$**, the causal extreme-lookback count $N + 1$ can be as small as $2$, whereas $4 \times 4$ scatter estimation on $\mathbb{S}^3$ strictly requires more than $p = 4$ non-zero bars in general position. Directional parameters are therefore estimated over a causal trailing window of length

   $$
   M = \max(N + 1,\, M_{\min}), \qquad M_{\min} \in [20, 60],
   $$

   discarding degenerate flat bars with $\lVert q_k \rVert_2 \le ε_0$ (e.g., $ε_0 = 10^{-8}$) prior to radial projection.

3. **Collinearity Mitigation (Decorrelated Basis, Shrinkage, or 4-Factor Cross-Sectional Embedding):** Raw OHLC log-returns $(\hat{o}_k, \hat{h}_k, \hat{l}_k, \hat{c}_k)$ exhibit strong positive cross-channel correlation ($ρ \approx 0.75\text{–}0.90$, condition number $κ \gtrsim 20$), concentrating directions near the trend diagonal $\pm\frac{1}{2}(1, 1, 1, 1)^T$ and causing the scatter matrix $Σ$ to become ill-conditioned. Three complementary remedies preserve full 4-dimensional conditioning:
   - *(i) Decorrelated intra-bar basis:* Project the standardized log-OHLC channels $(x_{k,0}, x_{k,1}, x_{k,2}, x_{k,3})^T$ from **Standardized 4-Channel OHLC Density** (close return, overnight gap, upper wick, lower wick) onto $\mathbb{S}^3$.
   - *(ii) Shrinkage regularization:* Shrink the scatter iterate toward the identity ($ε \in (0, 1)$) as defined below.
   - *(iii) 4-Factor Cross-Sectional Quaternion Embedding (preferred on daily bars):* For stock $i$ on day $t$ in an active cross-section $\mathcal{U}_t$ with sector peer set $\mathcal{S}_i$, replace collinear single-stock OHLC channels with four genuinely orthogonal market-state channels:

     $$
     q_{i,t}^{\text{4F}}
     = r_{i,t}^{\text{idio}}
     + r_{i,t}^{\text{sec}}\,i
     + r_{t}^{\text{mkt}}\,j
     + \left(Δ\ln σ_t^{\text{mkt}}\right) k \in \mathbb{H},
     $$

     where $r_t^{\text{mkt}} = \frac{1}{|\mathcal{U}_t|}\sum_{m \in \mathcal{U}_t} r_{m,t}$ is the equal-weighted market log-return, $r_{\text{sec},-i,t} = \frac{1}{|\mathcal{S}_i| - 1}\sum_{m \in \mathcal{S}_i \setminus \{i\}} r_{m,t}$ is the leave-one-out sector mean (preventing stock $i$ from leaking into its own sector channel), $r_{i,t}^{\text{sec}} = r_{\text{sec},-i,t} - r_t^{\text{mkt}}$ is the excess sector return, $r_{i,t}^{\text{idio}} = r_{i,t} - r_{\text{sec},-i,t}$ is the idiosyncratic stock return, and $Δ\ln σ_t^{\text{mkt}} = \ln(σ_t^{\text{mkt}} / σ_{t-1}^{\text{mkt}})$ is the daily market volatility-of-volatility shock (from causal 10-day realized market volatility $σ_t^{\text{mkt}}$). Empirically across 1,214 US equities, $q_{i,t}^{\text{4F}}$ lowers the correlation condition number from $κ \gtrsim 20$ to $κ \approx 2.0$ (all off-diagonal $|ρ| < 0.10$), cleanly separating idiosyncratic stock leadership from systemic sector, market, and volatility contagion.
   - *(iv) Near-Orthogonal 4-Oscillator Spherical Embedding (for Signed $f_{\text{ACH}}$ on $\mathbb{S}^3$):* When a single-stock OHLC directional geometry filter is desired alongside $q_{i,t}^{\text{4F}}$, replace collinear raw OHLC returns (or overlapping moving averages) with four distinct technical state dimensions—momentum level, trend strength, scale-invariant volatility regime ratio, and intrabar wick skew:

     $$
     \mathbf{x}_{i,t}^{\text{osc}}
     = \begin{pmatrix}
       \operatorname{RSI}_{14,i,t} \\
       \operatorname{ADX}_{14,i,t} \\
       \ln\!\left(\operatorname{ATR}_{14,i,t} / \operatorname{ATR}_{60,i,t}\right) \\
       \dfrac{(h_{i,t} - \max(o_{i,t}, c_{i,t})) - (\min(o_{i,t}, c_{i,t}) - l_{i,t})}{\max(h_{i,t} - l_{i,t},\, ε)}
     \end{pmatrix} \in \mathbb{R}^4.
     $$

     Using strictly causal trailing $M = 60$ bars $[t - M, t - 1]$ to standardize each coordinate ($\mathbf{z}_{i,t} = (\mathbf{x}_{i,t}^{\text{osc}} - \hat{\boldsymbol{μ}}_{i,t}) \oslash \hat{\boldsymbol{σ}}_{i,t}$) and projecting onto the unit hypersphere yields

     $$
     \mathbf{q}'_{i,t} = \frac{\mathbf{z}_{i,t}}{\lVert \mathbf{z}_{i,t} \rVert_2} \in \mathbb{S}^3, \qquad
     r_{i,t} = \lVert \mathbf{z}_{i,t} \rVert_2 > 0,
     $$

     with empirical condition number $κ \approx 1.6$ (five of six off-diagonal pairs satisfy $|ρ| \le 0.07$; only $\operatorname{ADX}_{14}$ vs. $\ln(\operatorname{ATR}_{14}/\operatorname{ATR}_{60})$ reaches $ρ \approx +0.24$). Fitting Signed $f_{\text{ACH}}(\mathbf{q}'; Σ, \boldsymbol{β}, 1)$ over $\{\mathbf{q}'_{i,t-M}, \dots, \mathbf{q}'_{i,t-1}\}$ and evaluating the $\mathbf{e}_2$ spherical-cap expansion probability

     $$
     p_{\text{vol,exp}}(i, t)
     = 1 - P_{f_{\text{ACH}}}\!\left(\mathbf{e}_2^T \mathbf{q}' > q'_{i,t,2}\right)
     $$

     provides a **Layer-3 volatility-blowout gate** ($p_{\text{vol,exp}} < 0.65$) that stacks cleanly with the 4-factor MNIG sizing tilt: spherical normalization by $r_{i,t} = \lVert \mathbf{z}_{i,t} \rVert_2$ shrinks $q'_{i,t,2}$ during genuine multi-oscillator breakouts (retaining high-conviction signals) while exposing isolated ATR spikes where the other three channels are quiescent (vetoing low-expectancy volatility blowouts). Because $p_{\text{vol,exp}}$ is a non-directional regime gate rather than a signed $\{-1, 0, +1\}$ directional vote, it is applied at **Layer 3** in `toolchain/portfolio-backtest.py` (`OscillatorACHEngine`) rather than as a Layer-1 C++ packet filter.

---

### The Angular Central Gaussian Distribution ###

The **Angular Central Gaussian (ACG)** distribution models antipodally symmetric directional data on the unit hypersphere $\mathbb{S}^{p-1} \subset ℝ^p$. Identifying each unit quaternion $q = a + bi + cj + dk \in ℍ$ ($\lVert q \rVert = 1$) with its real coordinate vector $\mathbf{q} = (a, b, c, d)^T \in \mathbb{S}^3 \subset ℝ^4$ ($p = 4$), if a zero-mean 4D Gaussian random vector $\mathbf{x} \sim \mathcal{N}(\mathbf{0}, Σ)$ with $\mathbf{x} \neq \mathbf{0}$ is projected onto the unit hypersphere via $\mathbf{q} = \dfrac{\mathbf{x}}{\lVert \mathbf{x} \rVert_2}$, then $\mathbf{q} \in \mathbb{S}^3$ follows the Angular Central Gaussian distribution with density (with respect to the surface measure $dσ(\mathbf{q})$ on $\mathbb{S}^3$, where $\operatorname{Area}(\mathbb{S}^3) = 2π^2$):

$$
f_{\text{ACG}}(\mathbf{q}; Σ) = \frac{1}{2π^2 \, |Σ|^{1/2}} \left(\mathbf{q}^T Σ^{-1} \mathbf{q}\right)^{-2},
$$

where $Σ \in ℝ^{4 \times 4}$ is a symmetric positive definite scatter matrix ($Σ = Σ^T \succ 0$), identifiable up to a positive scalar multiple ($Σ$ and $cΣ$ yield the exact same distribution for any $c > 0$).

#### 1. Shrinkage-Regularized Tyler Estimation ####

Given a causal sample of $M > 4$ non-zero unit OHLC bars $\{\mathbf{q}_1, \dots, \mathbf{q}_M\} \subset \mathbb{S}^3$ in general position, the unregularized Maximum Likelihood Estimator (MLE) $\hat{Σ}$ satisfies Tyler's fixed-point equation

$$
\hat{Σ} = \frac{4}{M} \sum_{i=1}^{M} \frac{\mathbf{q}_i \mathbf{q}_i^T}{\mathbf{q}_i^T \hat{Σ}^{-1} \mathbf{q}_i}.
$$

Because collinear OHLC bars can drive the unregularized iterate toward singularity on short windows, we apply **shrinkage-regularized Tyler iteration** starting from $Σ_0 = I_4$ with trace normalization $\operatorname{tr}(Σ) = 4$ at each step:

$$
\tilde{Σ}_{k+1} = (1 - ε)\,\frac{4}{M} \sum_{i=1}^{M} \frac{\mathbf{q}_i \mathbf{q}_i^T}{\mathbf{q}_i^T Σ_k^{-1} \mathbf{q}_i} + ε I_4, \qquad
Σ_{k+1} = \frac{4}{\operatorname{tr}(\tilde{Σ}_{k+1})}\,\tilde{Σ}_{k+1}, \qquad
ε \in (0, 1),
$$

which reduces to standard Tyler iteration as $ε \to 0^+$ while guaranteeing a unique, well-conditioned $\hat{Σ} \succ 0$.

#### 2. Adapting ACG for OHLC Bars (Shape Anomaly & Directional Extensions) ####

Because pure ACG satisfies $f_{\text{ACG}}(\mathbf{q}; Σ) = f_{\text{ACG}}(-\mathbf{q}; Σ)$, it assigns identical probability to a bullish bar $+\mathbf{q}$ and its bearish mirror $-\mathbf{q}$. Consequently, pure ACG is strictly an **undirected axial bar-shape model** and must be used in one of two OHLC-compatible forms:

- **Undirected Bar-Geometry Anomaly Score:** Using regularized $\hat{Σ}$, the quadratic form

  $$
  s_{\text{ACG}}(\mathbf{q}_t) = \mathbf{q}_t^T \hat{Σ}^{-1} \mathbf{q}_t
  \qquad \Longleftrightarrow \qquad
  -\ln f_{\text{ACG}}(\mathbf{q}_t; \hat{Σ})
  = 2\ln\!\left(\mathbf{q}_t^T \hat{Σ}^{-1} \mathbf{q}_t\right) + \frac{1}{2}\ln|\hat{Σ}| + \ln(2π^2)
  $$

  acts as a scale-free intraday shape-surprise metric, flagging abnormal bar structures (exhaustion wicks, pin bars, or outside reversals oriented off the dominant trend axis).

- **Hemispherically Weighted Directional ACG (Minimal Sign-Coupled Extension):** Fix a directional reference axis $\mathbf{w} \in \mathbb{S}^3$ (e.g., close-return axis $\mathbf{w} = (0, 0, 0, 1)^T$ or equal-weight OHLC axis $\mathbf{w} = \frac{1}{2}(1, 1, 1, 1)^T$) and let $π_+ = P(\mathbf{w}^T \mathbf{q} > 0) \in (0, 1)$ denote the trailing bullish hemisphere probability. By antipodal symmetry, $f_{\text{ACG}}$ integrates to $\frac{1}{2}$ on each open hemisphere and the equator $\{\mathbf{w}^T \mathbf{q} = 0\}$ has surface measure zero, so

  $$
  f_{\text{ACG}}^{\text{dir}}(\mathbf{q}; Σ, π_+, \mathbf{w})
  = 2\Big[π_+\,\mathbb{I}(\mathbf{w}^T \mathbf{q} > 0) + (1 - π_+)\,\mathbb{I}(\mathbf{w}^T \mathbf{q} < 0)\Big]\,f_{\text{ACG}}(\mathbf{q}; Σ)
  $$

  is a properly normalized directional density on $\mathbb{S}^3$ ($\int_{\mathbb{S}^3} f_{\text{ACG}}^{\text{dir}}\,dσ = 1$) that retains regularized Tyler estimation for $\hat{Σ}$ paired with the sample hemisphere frequency $\hat{π}_+ = \frac{1}{M}\sum_{i=1}^{M}\mathbb{I}(\mathbf{w}^T \mathbf{q}_i > 0)$.

- **Non-Central Projected Gaussian (Smooth Directional Extension):** To break antipodal symmetry smoothly everywhere on $\mathbb{S}^3$ without an equatorial step discontinuity, allow a non-zero Gaussian drift $\mathbf{x} \sim \mathcal{N}(\boldsymbol{μ}, Σ)$ ($\boldsymbol{μ} \in ℝ^4$). Integrating out the radius $r > 0$ along $\mathbf{x} = r\mathbf{q}$ yields the closed-form 4D **Projected Gaussian (PG)** density:

  $$
  f_{\text{PG}}(\mathbf{q}; \boldsymbol{μ}, Σ)
  = \frac{1}{(2π)^{3/2}\,|Σ|^{1/2}\,A(\mathbf{q})^2}
    \exp\!\left(-\frac{C - m(\mathbf{q})^2}{2}\right)
    \Big[\big(m(\mathbf{q})^2 + 2\big)\,φ\big(m(\mathbf{q})\big) + m(\mathbf{q})\big(m(\mathbf{q})^2 + 3\big)\,Φ\big(m(\mathbf{q})\big)\Big],
  $$

  where $A(\mathbf{q}) = \mathbf{q}^T Σ^{-1}\mathbf{q}$, $C = \boldsymbol{μ}^T Σ^{-1}\boldsymbol{μ}$, $m(\mathbf{q}) = \dfrac{\mathbf{q}^T Σ^{-1}\boldsymbol{μ}}{\sqrt{A(\mathbf{q})}}$ (satisfying $C - m(\mathbf{q})^2 \ge 0$ by Cauchy–Schwarz), and $φ, Φ$ denote the standard normal PDF and CDF. Setting $\boldsymbol{μ} = \mathbf{0}$ gives $m = C = 0$ and $2φ(0) = \sqrt{2 / π}$, recovering $f_{\text{ACG}}(\mathbf{q}; Σ)$ identically.

---

### The Angular Central Hyperbolic Distribution ###

To generalize the ACG distribution to heavy-tailed, directionally skewed OHLC bars on $\mathbb{S}^3$, consider a **central Projected Generalized Hyperbolic (PGH)** construction in $ℝ^4$. Let $\mathbf{x} \in ℝ^4$ follow a zero-location ($\boldsymbol{μ} = \mathbf{0}$) multivariate Generalized Hyperbolic normal variance–mean mixture:

$$
\mathbf{x} = W Σ \boldsymbol{β} + \sqrt{W}\,\mathbf{z}, \qquad
\mathbf{z} \sim \mathcal{N}(\mathbf{0}, Σ), \quad
W \sim \operatorname{GIG}(λ, δ^2, γ^2) \;\perp\; \mathbf{z},
$$

where $Σ \in ℝ^{4 \times 4}$ is a symmetric positive definite scatter matrix ($Σ = Σ^T \succ 0$), $\boldsymbol{β} \in ℝ^4$ is the skewness vector, $α > \sqrt{\boldsymbol{β}^T Σ \boldsymbol{β}}$, $δ > 0$, $λ \in ℝ$, and $γ = \sqrt{α^2 - \boldsymbol{β}^T Σ \boldsymbol{β}} > 0$.

#### 1. Elliptical Collapse in the Symmetric Case ($\boldsymbol{β} = \mathbf{0}$) ####

When $\boldsymbol{β} = \mathbf{0}$, the scalar GIG mixing factor $\sqrt{W}$ cancels identically under radial projection onto $\mathbb{S}^3$:

$$
\mathbf{q} = \frac{\mathbf{x}}{\lVert \mathbf{x} \rVert_2}
= \frac{\sqrt{W}\,\mathbf{z}}{\sqrt{W}\,\lVert \mathbf{z} \rVert_2}
= \frac{\mathbf{z}}{\lVert \mathbf{z} \rVert_2}.
$$

Consequently, **every** symmetric zero-location multivariate Generalized Hyperbolic distribution (including symmetric Hyperbolic, symmetric NIG, Student-$t$, and Cauchy) induces the **exact same Angular Central Gaussian (ACG)** distribution on $\mathbb{S}^3$.

#### 2. Signed Projected Generalized Hyperbolic Density on $\mathbb{S}^3$ ($\boldsymbol{β} \neq \mathbf{0}$) ####

When $\boldsymbol{β} \neq \mathbf{0}$, $\mathbf{q} = \dfrac{\sqrt{W}\,Σ\boldsymbol{β} + \mathbf{z}}{\lVert \sqrt{W}\,Σ\boldsymbol{β} + \mathbf{z} \rVert_2}$ retains genuine dependence on the mixing law $W$ and **natively breaks antipodal symmetry** ($f_{\text{PGH}}(\mathbf{q}) \neq f_{\text{PGH}}(-\mathbf{q})$), distinguishing bullish from bearish OHLC bars directly on $\mathbb{S}^3$. Writing $\mathbf{x} = r\mathbf{q}$ ($r > 0$, $d\mathbf{x} = r^3\,dr\,dσ(\mathbf{q})$) with $a(\mathbf{q}) = \sqrt{\mathbf{q}^T Σ^{-1} \mathbf{q}}$ and integrating out the radius $r$ gives the signed **Angular Central Hyperbolic (PGH)** density on $\mathbb{S}^3$ (with respect to $dσ(\mathbf{q})$):

$$
f_{\text{PGH}}(\mathbf{q}; Σ, \boldsymbol{β}, α, δ, λ)
= \frac{(γ / δ)^{λ}\,α^{2 - λ}}{(2π)^2\,|Σ|^{1/2}\,K_{λ}(δ γ)}
  \int_{0}^{\infty} r^3 \left(δ^2 + r^2 a(\mathbf{q})^2\right)^{\frac{λ - 2}{2}}
  K_{λ - 2}\!\left(α\sqrt{δ^2 + r^2 a(\mathbf{q})^2}\right) e^{r\,\boldsymbol{β}^T \mathbf{q}}\,dr,
$$

where $K_{ν}(\cdot)$ denotes the modified Bessel function of the second kind. Varying $λ$ and $δ$ unifies the major directional subclasses on $\mathbb{S}^3$:

| Subclass | Parameter Specialization | Key Property |
| :--- | :--- | :--- |
| **Angular Central Gaussian (ACG)** | $\boldsymbol{β} = \mathbf{0}$ (any $λ, δ > 0$) | Exact antipodal elliptical limit |
| **Projected NIG** | $λ = -\tfrac{1}{2}$ | Heavy-tailed, matches 1D NIG marginals in `tuxedocat` |
| **Projected Hyperbolic** | $λ = \tfrac{p + 1}{2} = \tfrac{5}{2}$ | Exponentially decaying hyperbolic cone tails |
| **Projected Variance-Gamma** | $δ \to 0^+,\; λ > 0$ | Finite-activity / gamma variance mixture |
| **Projected Skew-$t$** | $α \to \sqrt{\boldsymbol{β}^T Σ \boldsymbol{β}}^+,\; λ < 0$ | Power-law directional tails |

#### 3. Closed-Form Signed Angular Skew-Hyperbolic Limit ($λ = \tfrac{5}{2},\; δ \to 0^+$) ####

For the multivariate Hyperbolic specialization ($λ = \frac{5}{2}$, where $K_{1/2}(u) = \sqrt{\frac{π}{2u}}\,e^{-u}$), taking the scale-invariant cone limit $δ \to 0^+$ evaluates the radial integral in closed form with **no Bessel functions**:

$$
f_{\text{ACH}}(\mathbf{q}; Σ, \boldsymbol{β}, α)
= \frac{\left(α^2 - \boldsymbol{β}^T Σ \boldsymbol{β}\right)^{5/2}}{2π^2 α\,|Σ|^{1/2}}
  \left(α\sqrt{\mathbf{q}^T Σ^{-1}\mathbf{q}} - \boldsymbol{β}^T \mathbf{q}\right)^{-4},
\qquad α > \sqrt{\boldsymbol{β}^T Σ \boldsymbol{β}}.
$$

- **Exact ACG reduction:** Setting $\boldsymbol{β} = \mathbf{0}$ yields $\dfrac{α^5}{2π^2 α\,|Σ|^{1/2}}α^{-4}(\mathbf{q}^T Σ^{-1}\mathbf{q})^{-2} = \dfrac{1}{2π^2 |Σ|^{1/2}}(\mathbf{q}^T Σ^{-1}\mathbf{q})^{-2}$, recovering $f_{\text{ACG}}(\mathbf{q}; Σ)$ identically.
- **Identifiability constraints:** Scaling $(α, \boldsymbol{β}) \mapsto (kα, k\boldsymbol{β})$ for any $k > 0$ leaves $f_{\text{ACH}}$ unchanged, so we fix $α = 1$ with $\boldsymbol{β}^T Σ \boldsymbol{β} < 1$ alongside the trace constraint $\operatorname{tr}(Σ) = 4$.
- **Direct signed usage for OHLC bars:** Because directional OHLC bars are **signed** ($+\mathbf{q}$ bullish vs. $-\mathbf{q}$ bearish), financial bar modeling uses $f_{\text{ACH}}(\mathbf{q}; Σ, \boldsymbol{β}, 1)$ directly without antipodal folding. *(Remark: Only when modeling undirected 3D rotations on $\mathbb{S}^3 / \{\pm 1\}$ should one apply the antipodal mixture $f_{\text{ACH}}^{\pm}(\mathbf{q}; Σ, \boldsymbol{β}, α) = \frac{1}{2}[f_{\text{ACH}}(\mathbf{q}; Σ, \boldsymbol{β}, α) + f_{\text{ACH}}(-\mathbf{q}; Σ, \boldsymbol{β}, α)]$.)*

#### 4. Regularized MLE Estimation for Signed $f_{\text{ACH}}$ ####

With $α = 1$ and $\operatorname{tr}(Σ) = 4$ over a causal trailing window of $M > 4$ non-zero unit OHLC bars $\{\mathbf{q}_1, \dots, \mathbf{q}_M\} \subset \mathbb{S}^3$, writing $a_i = \sqrt{\mathbf{q}_i^T Σ^{-1}\mathbf{q}_i}$ and $Ω = Σ^{-1}$, the log-likelihood is

$$
\ell(Σ, \boldsymbol{β})
= \frac{5M}{2}\ln\!\left(1 - \boldsymbol{β}^T Σ \boldsymbol{β}\right)
  - \frac{M}{2}\ln|Σ|
  - 4\sum_{i=1}^{M}\ln\!\left(a_i - \boldsymbol{β}^T \mathbf{q}_i\right)
  - M\ln(2π^2),
\qquad \boldsymbol{β}^T Σ \boldsymbol{β} < 1.
$$

Its exact first-order derivatives with respect to $\boldsymbol{β}$ and $Ω = Σ^{-1}$ are

$$
\nabla_{\boldsymbol{β}}\ell(Σ, \boldsymbol{β})
= -\frac{5M}{1 - \boldsymbol{β}^T Σ \boldsymbol{β}}\,Σ\boldsymbol{β}
  + 4\sum_{i=1}^{M}\frac{\mathbf{q}_i}{a_i - \boldsymbol{β}^T \mathbf{q}_i},
$$

$$
\frac{∂ \ell}{∂ Ω}
= \frac{M}{2}\,Σ
  + \frac{5M}{2\left(1 - \boldsymbol{β}^T Σ \boldsymbol{β}\right)}\,Σ\boldsymbol{β}\boldsymbol{β}^T Σ
  - 2\sum_{i=1}^{M}\frac{\mathbf{q}_i \mathbf{q}_i^T}{a_i\,(a_i - \boldsymbol{β}^T \mathbf{q}_i)}.
$$

- **Consistency with ACG:** At $\boldsymbol{β} = \mathbf{0}$, setting $\frac{∂ \ell}{∂ Ω} = \mathbf{0}$ reduces identically to Tyler's fixed-point equation $Σ = \frac{4}{M}\sum_{i=1}^{M}\frac{\mathbf{q}_i \mathbf{q}_i^T}{\mathbf{q}_i^T Σ^{-1}\mathbf{q}_i}$, while $\nabla_{\boldsymbol{β}}\ell(Σ, \mathbf{0}) = 4\sum_{i=1}^{M}\frac{\mathbf{q}_i}{a_i}$ points directly along the inverse-Mahalanobis-weighted directional resultant of the window.
- **Regularized fitting procedure:** Initialize $Σ_0$ from the shrinkage-regularized Tyler estimate $\hat{Σ}$ and $\boldsymbol{β}_0 = c\,\bar{\mathbf{q}}$ (scaled inside the feasible ellipsoid $\boldsymbol{β}_0^T Σ_0 \boldsymbol{β}_0 \le 1 - η$, e.g. $η = 10^{-3}$). Alternate damped ascent steps on $\boldsymbol{β}$ (projected onto $\boldsymbol{β}^T Σ \boldsymbol{β} \le 1 - η$) with shrinkage-regularized $Σ$-updates ($Σ \leftarrow \frac{4}{\operatorname{tr}(\tilde{Σ})}\tilde{Σ}$, $\tilde{Σ} = (1 - ε)Σ_{\text{step}} + ε I_4$, $ε \in (0, 1)$) until convergence.

#### 5. Exact Hemisphere & Whitened Spherical-Cap Probabilities ####

For scale-free directional testing on $\mathbb{S}^3$, one frequently needs the spherical-cap probability $P_{\text{ACH}}(\mathbf{w}^T \mathbf{q} > τ)$ for a unit direction $\mathbf{w} \in \mathbb{S}^3$ and threshold $τ \in (-1, 1)$ (reducing $τ < 0$ to $τ > 0$ via $P_{\text{ACH}}(\mathbf{w}^T \mathbf{q} > τ) = 1 - P_{\text{ACH}}((-\mathbf{w})^T \mathbf{q} > |τ|)$):

- **Zero-threshold hemisphere ($τ = 0$) — exact elementary closed form:** Because $\mathbf{w}^T \mathbf{q} > 0 \iff \mathbf{w}^T \mathbf{x} > 0$ for the parent Gamma-mixed normal vector ($λ = \frac{5}{2}, δ \to 0^+$), every open hemisphere probability reduces identically to a Student-$t_5$ CDF with no spherical integration or special functions:

  $$
  P_{\text{ACH}}(\mathbf{w}^T \mathbf{q} > 0)
  = \frac{1}{2} + \frac{1}{π}\left[\arctan(u_{\mathbf{w}}) + \frac{u_{\mathbf{w}}\!\left(u_{\mathbf{w}}^2 + \frac{5}{3}\right)}{(1 + u_{\mathbf{w}}^2)^2}\right],
  \qquad
  u_{\mathbf{w}} = \frac{\mathbf{w}^T Σ \boldsymbol{β}}{\sqrt{\mathbf{w}^T Σ \mathbf{w}}\,\sqrt{1 - \boldsymbol{β}^T Σ \boldsymbol{β}}}.
  $$

- **General spherical cap ($τ \in (0, 1)$) — whitened exact-ray theorem:** Applying the projective whitening map $\mathbf{q} = \dfrac{Σ^{1/2}\mathbf{u}}{\lVert Σ^{1/2}\mathbf{u}\rVert_2}$ ($\mathbf{u} \in \mathbb{S}^3$) cancels $|Σ|^{1/2}$ and $\lVert Σ^{1/2}\mathbf{u}\rVert_2^4$ identically, transforming $f_{\text{ACH}}$ into the isotropic density around $\tilde{\boldsymbol{β}} = Σ^{1/2}\boldsymbol{β}$ ($ρ = \lVert\tilde{\boldsymbol{β}}\rVert_2 = \sqrt{\boldsymbol{β}^T Σ \boldsymbol{β}} < 1$):

  $$
  g(\mathbf{u}; \tilde{\boldsymbol{β}}) = \frac{(1 - ρ^2)^{5/2}}{2π^2}\,(1 - \tilde{\boldsymbol{β}}^T \mathbf{u})^{-4}.
  $$

  Decomposing $\mathbf{u}(φ, \mathbf{v}) = \cos φ\,\hat{\boldsymbol{β}} + \sin φ\,B_{\perp}\mathbf{v}$ ($φ \in [0, π]$, $\mathbf{v} \in \mathbb{S}^2$, $\hat{\boldsymbol{β}} = \tilde{\boldsymbol{β}} / ρ$), the Möbius substitution $\cos θ = \dfrac{\cos φ - ρ}{1 - ρ\cos φ}$ integrates the polar density analytically along every ray $\mathbf{v} \in \mathbb{S}^2$:

  $$
  F_{ρ}(φ) = \frac{1}{π}\left[θ(φ) - \sin θ(φ)\cos θ(φ) + \frac{2}{3}ρ \sin^3 θ(φ)\right],
  \qquad
  θ(φ) = \arccos\!\left(\frac{\cos φ - ρ}{1 - ρ\cos φ}\right).
  $$

  On each ray $\mathbf{v} \in \mathbb{S}^2$, the cap condition $\frac{\mathbf{w}^T Σ^{1/2}\mathbf{u}(φ,\mathbf{v})}{\lVert Σ^{1/2}\mathbf{u}(φ,\mathbf{v})\rVert_2} > τ$ is a single quadratic inequality in $x = \cot φ$ intersected with $\mathbf{w}^T Σ^{1/2}\mathbf{u} > 0$, yielding explicit endpoints $[φ_1(\mathbf{v}),\, φ_2(\mathbf{v})] \subset [0, π]$ and collapsing the 3D cap integral to a smooth average over $\mathbb{S}^2$:

  $$
  P_{\text{ACH}}(\mathbf{w}^T \mathbf{q} > τ)
  = \frac{1}{4π}\int_{\mathbb{S}^2}\Big[F_{ρ}\big(φ_2(\mathbf{v})\big) - F_{ρ}\big(φ_1(\mathbf{v})\big)\Big]\,dσ_{\mathbb{S}^2}(\mathbf{v}).
  $$

---

### The 4D Multivariate Normal Inverse Gaussian Distribution in $\mathbb{H} \cong \mathbb{R}^4$ ###

When raw-scale thresholds $P(\mathbf{w}^T \mathbf{x} > τ)$ ($τ \neq 0$), factor expected drifts, or joint heavy-tail volatility shocks are required — such as on the 4-factor cross-sectional quaternion $q_{i,t}^{\text{4F}}$ — radial projection onto $\mathbb{S}^3$ discards amplitude scale and cannot evaluate non-zero raw thresholds alone. Instead, we retain the unprojected parent **4D Multivariate Normal Inverse Gaussian (MNIG)** distribution ($λ = -\frac{1}{2}$) in $\mathbb{H} \cong \mathbb{R}^4$.

Fixing the exact scale reparameterization $δ = 1$ (absorbing $δ$ into $Σ$ and $\boldsymbol{γ}_{\text{skew}} = Σ\boldsymbol{β}$ without loss of generality), let

$$
\mathbf{x} = \boldsymbol{μ} + W\boldsymbol{γ}_{\text{skew}} + \sqrt{W}\,\mathbf{z}, \qquad
\mathbf{z} \sim \mathcal{N}(\mathbf{0}, Σ), \quad
W \sim \operatorname{GIG}\!\left(-\frac{1}{2},\, 1,\, \bar{γ}^2\right) \equiv \operatorname{IG}\!\left(\frac{1}{\bar{γ}},\, 1\right),
$$

with $\bar{γ} > 0$, $α = \sqrt{\bar{γ}^2 + \boldsymbol{γ}_{\text{skew}}^T Σ^{-1}\boldsymbol{γ}_{\text{skew}}}$, $χ(\mathbf{x}) = 1 + (\mathbf{x} - \boldsymbol{μ})^T Σ^{-1}(\mathbf{x} - \boldsymbol{μ})$, and $z(\mathbf{x}) = α\sqrt{χ(\mathbf{x})}$. Because $p = 4$ gives half-integer Bessel order $\frac{p + 1}{2} = \frac{5}{2}$ ($K_{5/2}(z) = \sqrt{\frac{π}{2z}}\,e^{-z}(1 + \frac{3}{z} + \frac{3}{z^2})$), the 4D MNIG density is **completely Bessel-free**:

$$
f_{\text{MNIG}}(\mathbf{x}; \boldsymbol{μ}, Σ, \boldsymbol{γ}_{\text{skew}}, \bar{γ})
= \frac{e^{\bar{γ}}\,α^2}{4π^2\,|Σ|^{1/2}}\,χ(\mathbf{x})^{-3/2}
  \left(1 + \frac{3}{z(\mathbf{x})} + \frac{3}{z(\mathbf{x})^2}\right)
  \exp\!\Big(-z(\mathbf{x}) + (\mathbf{x} - \boldsymbol{μ})^T Σ^{-1}\boldsymbol{γ}_{\text{skew}}\Big).
$$

#### 1. Bessel-Free Exact EM Estimation ####

Conditional on $\mathbf{x}_i \in \mathbb{R}^4$, the posterior mixing law is $W_i \mid \mathbf{x}_i \sim \operatorname{GIG}(-\frac{5}{2},\, χ_i,\, α^2)$. Because $λ_{\text{post}} = -\frac{5}{2}$ is a half-integer, both E-step posterior moments are **exact rational functions** of $z_i = α\sqrt{χ_i}$:

$$
η_i = \mathbb{E}[W_i \mid \mathbf{x}_i] = \frac{χ_i\,(z_i + 1)}{z_i^2 + 3 z_i + 3}, \qquad
δ_i = \mathbb{E}[W_i^{-1} \mid \mathbf{x}_i] = \frac{z_i^3 + 6 z_i^2 + 15 z_i + 15}{χ_i\,(z_i^2 + 3 z_i + 3)}.
$$

Writing $\bar{η} = \frac{1}{M}\sum_{i=1}^{M} η_i$, $\bar{δ} = \frac{1}{M}\sum_{i=1}^{M} δ_i$, and $\bar{\mathbf{x}} = \frac{1}{M}\sum_{i=1}^{M} \mathbf{x}_i$, the exact M-step updates are closed form (with diagonal shrinkage $ε \in (0, 1)$ on $Σ$):

$$
\bar{γ} \leftarrow \frac{1}{\bar{η}}, \qquad
\boldsymbol{γ}_{\text{skew}} \leftarrow \frac{\frac{1}{M}\sum_{i=1}^{M} δ_i\,(\bar{\mathbf{x}} - \mathbf{x}_i)}{\bar{η}\bar{δ} - 1}, \qquad
\boldsymbol{μ} \leftarrow \bar{\mathbf{x}} - \bar{η}\,\boldsymbol{γ}_{\text{skew}},
$$

$$
S_{\text{em}} = \frac{1}{M}\sum_{i=1}^{M} δ_i\,(\mathbf{x}_i - \boldsymbol{μ})(\mathbf{x}_i - \boldsymbol{μ})^T - \bar{η}\,\boldsymbol{γ}_{\text{skew}}\boldsymbol{γ}_{\text{skew}}^T,
\qquad
Σ \leftarrow (1 - ε)\,S_{\text{em}} + ε\operatorname{diag}(S_{\text{em}}).
$$

#### 2. Coupled 1D NIG Marginals, Factor Drifts, and Latent GIG Contagion Shock ####

For any coordinate axis $\mathbf{w} \in \mathbb{R}^4$ with $s_{\mathbf{w}} = \sqrt{\mathbf{w}^T Σ \mathbf{w}} > 0$, the linear projection $Y = \mathbf{w}^T \mathbf{x}$ follows an exact **1D NIG distribution** retaining full 4-channel coupling through $\boldsymbol{γ}_{\text{skew}}$ and $\bar{γ}$:

$$
\tilde{μ}_{\mathbf{w}} = \mathbf{w}^T \boldsymbol{μ}, \qquad
\tilde{β}_{\mathbf{w}} = \frac{\mathbf{w}^T \boldsymbol{γ}_{\text{skew}}}{s_{\mathbf{w}}^2}, \qquad
\tilde{δ}_{\mathbf{w}} = s_{\mathbf{w}}, \qquad
\tilde{γ}_{\mathbf{w}} = \frac{\bar{γ}}{s_{\mathbf{w}}}, \qquad
\tilde{α}_{\mathbf{w}} = \sqrt{\tilde{γ}_{\mathbf{w}}^2 + \tilde{β}_{\mathbf{w}}^2}.
$$

This yields three strictly causal regime diagnostics at bar $t$ (particularly effective on the 4-factor embedding $q_{i,t}^{\text{4F}}$):

- **Raw-scale threshold & regime probabilities:** $P(\mathbf{w}^T \mathbf{x} > τ) = 1 - F_{\text{NIG}}(τ;\, \tilde{μ}_{\mathbf{w}}, \tilde{α}_{\mathbf{w}}, \tilde{β}_{\mathbf{w}}, \tilde{δ}_{\mathbf{w}})$ (evaluated directly via 1D Gauss–Legendre integration over $\ln W$).
- **Standardized factor drift:**
  $$
  z_{\text{drift}}(\mathbf{w})
  = \frac{\mathbb{E}[\mathbf{w}^T \mathbf{x}]}{\sqrt{\operatorname{Var}(\mathbf{w}^T \mathbf{x})}}
  = \frac{\tilde{μ}_{\mathbf{w}} + \bar{γ}^{-1}\,(\mathbf{w}^T \boldsymbol{γ}_{\text{skew}})}{\sqrt{\bar{γ}^{-1} s_{\mathbf{w}}^2 + \bar{γ}^{-3}\,(\mathbf{w}^T \boldsymbol{γ}_{\text{skew}})^2}},
  $$
  separating stock-specific idiosyncratic leadership ($z_{\text{drift}}(\mathbf{e}_0) > 0$) from broad-tape pullbacks ($z_{\text{drift}}(\mathbf{e}_2) < 0$).
- **Latent GIG tail-contagion shock:**
  $$
  w_{\text{shock}}(\mathbf{x}_t)
  = \frac{\mathbb{E}[W_t \mid \mathbf{x}_t]}{\mathbb{E}[W]}
  = \bar{γ}\,η_t > 0,
  $$
  where $w_{\text{shock}} > 1$ flags joint 4-factor stress/contagion across stock, sector, market, and volatility simultaneously.

---

### Summary: Choosing a Quaternion Distribution ###

All models below are estimated causally over $M \in [40, 60]$ bars with shrinkage regularization $ε \in (0, 1)$:

| Model | Domain | Bull–Bear Sign Asymmetry | Heavy / Skewed Tails | Closed-Form Density | Primary Role |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Pure ACG** | $\mathbb{S}^3$ | No (antipodal) | No | Yes | Scale-free bar-shape / wick anomaly score $s_{\text{ACG}}(\mathbf{q}_t)$ |
| **Hemispheric ACG** | $\mathbb{S}^3$ | Yes (hemispheric step) | No | Yes | Fast sign-aware baseline with regularized Tyler $\hat{Σ}$ |
| **Non-Central PG** | $\mathbb{S}^3$ | Yes (smooth drift $\boldsymbol{μ}$) | No | Yes ($φ, Φ$) | Smooth Gaussian directional distribution on $\mathbb{S}^3$ |
| **Signed ACH** | $\mathbb{S}^3$ | Yes (smooth skew $\boldsymbol{β}$) | Yes (hyperbolic cone) | Yes | **Deployed Layer-3 vol-blowout gate** on $\mathbf{q}'_{i,t}$ (`RSI14, ADX14, ln(ATR14/ATR60), Wick_Asym`): separates isolated ATR spikes ($p_{\text{vol,exp}} \ge 0.65$) from multi-oscillator breakouts |
| **Signed PGH** | $\mathbb{S}^3$ | Yes (smooth skew $\boldsymbol{β}$) | Yes (NIG / Skew-$t$ / VG) | 1D integral | Full spherical parametric family matching 1D NIG ($λ = -\tfrac{1}{2}$) |
| **4D MNIG ($\mathbb{R}^4$)** | $\mathbb{H} \cong \mathbb{R}^4$ | Yes (drift $\boldsymbol{μ}$ & skew $\boldsymbol{γ}_{\text{skew}}$) | Yes (exact 4D NIG) | Yes (Bessel-free) | **Deployed Layer-4 regime tilt** on $q_{i,t}^{\text{4F}}$: raw-scale thresholds, factor drifts, & GIG contagion shock $w_{\text{shock}}$ |
