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
dimensions. A rotation by an angle $\theta$ around a unit axis
$\mathbf{u}=(u_x,u_y,u_z)$ is represented by

$$
q=\cos\left(\frac{\theta}{2}\right)+
\mathbf{u}\sin\left(\frac{\theta}{2}\right)
=\cos\left(\frac{\theta}{2}\right)+
(u_x i+u_y j+u_z k)\sin\left(\frac{\theta}{2}\right).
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

We generalize the classical integral-transform hierarchy — the Fourier Transform, [Linear Canonical Transform (LCT)](LinearCanonicalTransform.md), [Matrix Product Transform (MPT)](MatrixProductTransform.md), and [Prime Ratio Transform (PRT)](PrimeRatioTransform.md) — to quaternion-valued signals and densities over $\mathbb{H}$. All four transforms share the same Hilbert-module setting, unit-axis exponential kernel structure, unitarity mechanism, and right-$\mathbb{H}$-linear packet solver:

1. **Quaternion Function Spaces $L^1(\mathbb{R}; \mathbb{H})$ and $L^2(\mathbb{R}; \mathbb{H})$:**
   Let $f : \mathbb{R} \to \mathbb{H}$ be Lebesgue-measurable. Define the absolutely integrable space and the right-$\mathbb{H}$-Hilbert module of finite-energy quaternion signals:

   $$
   \|f\|_{L^1} = \int_{\mathbb{R}} \|f(x)\|\,dx < \infty, \qquad
   \|f\|_{L^2} = \left(\int_{\mathbb{R}} \|f(x)\|^2\,dx\right)^{1/2} < \infty,
   $$

   equipped with the **right-$\mathbb{H}$-linear inner product**:

   $$
   \langle f, g \rangle_{L^2} = \int_{\mathbb{R}} \bar{f}(x)\,g(x)\,dx \in \mathbb{H},
   \qquad \langle f, g u \rangle_{L^2} = \langle f, g \rangle_{L^2}\,u \quad (\forall\, u \in \mathbb{H}).
   $$

   Requiring $f \in L^1(\mathbb{R}; \mathbb{H}) \cap L^2(\mathbb{R}; \mathbb{H})$ guarantees both absolute pointwise convergence of the integral formulas ($L^1$) and unitary invertibility ($L^2$).

2. **Unit Pure-Quaternion Axis and Cayley–Dickson Splitting:**
   Let $\mathbb{S}^2 = \{\mathbf{u} \in \operatorname{Im}(\mathbb{H}) : \|\mathbf{u}\| = 1\}$ be the unit 2-sphere of pure imaginary quaternions. Every $\mathbf{u} \in \mathbb{S}^2$ satisfies $\mathbf{u}^2 = -1$ and generates an isomorphic complex subfield $\mathbb{C}_{\mathbf{u}} = \operatorname{span}_{\mathbb{R}}\{1, \mathbf{u}\} \subset \mathbb{H}$ on which Euler's formula $e^{\Phi \mathbf{u}} = \cos\Phi + \mathbf{u}\sin\Phi$ holds. Choosing any unit pure quaternion $\mathbf{v} \in \mathbb{S}^2$ orthogonal to $\mathbf{u}$ ($\mathbf{u}\mathbf{v} = -\mathbf{v}\mathbf{u}$), every $f : \mathbb{R} \to \mathbb{H}$ splits uniquely as

   $$
   f(x) = f_1(x) + f_2(x)\,\mathbf{v}, \qquad f_1, f_2 : \mathbb{R} \to \mathbb{C}_{\mathbf{u}}.
   $$

3. **Left-Sided Kernel Convention, Right-$\mathbb{H}$-Linearity, and Unitarity:**
   Because multiplication in $\mathbb{H}$ is non-commutative, we place every scalar-parameterized kernel $K^{\mathbf{u}}(t, x) \in \mathbb{C}_{\mathbf{u}}$ on the **left** of $f(x)$:

   $$
   \mathcal{T}^{\mathbf{u}}[f](t) = \int_{\mathbb{R}} K^{\mathbf{u}}(t, x)\,f(x)\,dx.
   $$

   Left-sided action distributes directly across the Cayley–Dickson splitting ($\mathcal{T}^{\mathbf{u}}[f] = \mathcal{T}^{\mathbf{u}}[f_1] + \mathcal{T}^{\mathbf{u}}[f_2]\,\mathbf{v}$), yielding:
   - **Right-$\mathbb{H}$-Linearity:** $\mathcal{T}^{\mathbf{u}}[f u + g w](t) = \mathcal{T}^{\mathbf{u}}[f](t)\,u + \mathcal{T}^{\mathbf{u}}[g](t)\,w$ for all $u, w \in \mathbb{H}$.
   - **Parseval / Plancherel Unitarity & Exact Inversion:** Since $\overline{K^{\mathbf{u}}(t, x)\,f(x)} = \bar{f}(x)\,\overline{K^{\mathbf{u}}(t, x)}$, the kernel conjugate meets $K^{\mathbf{u}}(t, y)$ in the middle of $\langle \mathcal{T}^{\mathbf{u}}[f], \mathcal{T}^{\mathbf{u}}[g] \rangle_{L^2}$ and cancels via $\int_{\mathbb{R}} \overline{K^{\mathbf{u}}(t, x)}\,K^{\mathbf{u}}(t, y)\,dt = \delta(x - y) \in \mathbb{R}$ without requiring commutativity. Hence:

     $$
     \big\langle \mathcal{T}^{\mathbf{u}}[f],\, \mathcal{T}^{\mathbf{u}}[g] \big\rangle_{L^2} = \langle f, g \rangle_{L^2}, \qquad
     \big\|\mathcal{T}^{\mathbf{u}}[f]\big\|_{L^2} = \|f\|_{L^2}, \qquad
     (\mathcal{T}^{\mathbf{u}})^{-1}[F](x) = \int_{\mathbb{R}} \overline{K^{\mathbf{u}}(t, x)}\,F(t)\,dt.
     $$

4. **Bridging to OHLC Data and Quaternion Packet Estimation:**
   All four transforms apply to OHLC bars in two direct ways:
   - **Discrete OHLC Sequence Evaluation:** Evaluating the kernel sum over the normalized quaternion bar window $\{q_k\}_{k=t-N}^{t} \subset \mathbb{H}$ defined in `OHLC Bars in ℍ`.
   - **4-Channel Parametric Quaternion Density:** Packing the four OHLC return densities (Gaussian or NIG) into $f_k(x) = f_{k,o}(x) + f_{k,h}(x)i + f_{k,l}(x)j + f_{k,c}(x)k \in L^1(\mathbb{R}; \mathbb{H}) \cap L^2(\mathbb{R}; \mathbb{H})$, allowing every $O(1)$ Gaussian and 16-pair Gauss–Hermite NIG closed-form integral from the complex theory to carry over componentwise.

   For any dictionary of $n$ left-sided operators $\{\mathcal{T}_0^{\mathbf{u}_0}, \dots, \mathcal{T}_{n-1}^{\mathbf{u}_{n-1}}\}$ (allowing distinct unit axes $\mathbf{u}_s \in \mathbb{S}^2$ to couple all four OHLC channels unitarily), the overdetermined $m_{\text{rows}} \times n$ **quaternion packet system** places weights $\boldsymbol{\alpha} = (\alpha_0, \dots, \alpha_{n-1})^T \in \mathbb{H}^n$ on the **right**:

   $$
   \sum_{s=0}^{n-1} \mathcal{T}_s^{\mathbf{u}_s}[f_{rn+s}](x_{rn+s})\,\alpha_s \approx \mathcal{F}^{\mathbf{u}}[f_{(r+1)n-1}](x_{(r+1)n}),
   \qquad r \in \{0, \dots, m_{\text{rows}} - 1\}.
   $$

   Writing $X = A + B j \in \mathbb{H}^{m_{\text{rows}} \times n}$ ($A, B \in \mathbb{C}^{m_{\text{rows}} \times n}$), the **complex adjoint embedding**

   $$
   \chi(X) = \begin{pmatrix} A & B \\ -\bar{B} & \bar{A} \end{pmatrix} \in \mathbb{C}^{2 m_{\text{rows}} \times 2n}
   $$

   is an exact $\ell^2$-isometry ($\|\chi(X)\chi(\boldsymbol{\alpha}) - \chi(\mathbf{y})\|_2 = \|X\boldsymbol{\alpha} - \mathbf{y}\|_2$), so standard column-pivoted Householder QR solves the quaternion least-squares problem to machine precision and yields the coefficient of determination:

   $$
   R^2 = 1 - \frac{\|X\boldsymbol{\alpha} - \mathbf{y}\|_2^2}{\|\mathbf{y} - \bar{y}\mathbf{1}\|_2^2}.
   $$

5. **Strict Inclusion Hierarchy:**
   Across any fixed unit axis $\mathbf{u} \in \mathbb{S}^2$, the four transforms satisfy the exact hierarchy:

   $$
   \text{QFT}_{\mathbf{u}} \subsetneq \text{QLCT}_{\mathbf{u}} \subsetneq \text{QMPT}_{\mathbf{u}}, \qquad
   \text{QFT}_{\mathbf{u}} \subsetneq \text{QLCT}_{\mathbf{u}} \subsetneq \text{QPRT}_{\mathbf{u}}.
   $$

---

### Quaternion Fourier Transform (QFT) ###

For a fixed pure unit quaternion $\mathbf{u} \in \mathbb{S}^2$ and any $f \in L^1(\mathbb{R}; \mathbb{H}) \cap L^2(\mathbb{R}; \mathbb{H})$, the **left-sided Quaternion Fourier Transform (QFT)** $\mathcal{F}^{\mathbf{u}}[f](t)$ is defined by the kernel $K_{\mathcal{F}}^{\mathbf{u}}(t, x) = \frac{1}{\sqrt{2\pi}} e^{-\mathbf{u} x t}$:

$$
\mathcal{F}^{\mathbf{u}}[f](t) = \frac{1}{\sqrt{2\pi}} \int_{\mathbb{R}} e^{-\mathbf{u} x t}\,f(x)\,dx, \qquad t \in \mathbb{R}.
$$

#### Inversion and Operational Properties ####

- **Unitarity and Exact Inversion:** $\mathcal{F}^{\mathbf{u}}$ is unitary on $L^2(\mathbb{R}; \mathbb{H})$ ($\|\mathcal{F}^{\mathbf{u}}[f]\|_{L^2} = \|f\|_{L^2}$) with exact inverse:

  $$
  f(x) = (\mathcal{F}^{\mathbf{u}})^{-1}[F](x) = \frac{1}{\sqrt{2\pi}} \int_{\mathbb{R}} e^{\mathbf{u} x t}\,F(t)\,dt.
  $$

- **Spatial Differentiation and Coordinate Multiplication:** Integrating by parts against $e^{-\mathbf{u} x t}$ and using $\mathbf{u}^2 = -1$ gives:

  $$
  \mathcal{F}^{\mathbf{u}}\big[f'(x)\big](t) = \mathbf{u} t\,\mathcal{F}^{\mathbf{u}}[f](t), \qquad
  \mathcal{F}^{\mathbf{u}}\big[x f(x)\big](t) = \mathbf{u}\,\frac{\partial}{\partial t}\mathcal{F}^{\mathbf{u}}[f](t).
  $$

- **Convolution:** For classical Lebesgue convolution $(f \star g)(x) = \int_{\mathbb{R}} f(\tau)\,g(x - \tau)\,d\tau$, whenever $f$ takes values in $\mathbb{C}_{\mathbf{u}}$ (or $\mathbb{R}$), $\mathcal{F}^{\mathbf{u}}[f \star g](t) = \sqrt{2\pi}\,\mathcal{F}^{\mathbf{u}}[f](t)\,\mathcal{F}^{\mathbf{u}}[g](t)$. For general $\mathbb{H}$-valued $f = f_1 + f_2\mathbf{v}$, the $\mathbf{v}$-term flips the frequency sign via $e^{-\mathbf{u} x t}\mathbf{v} = \mathbf{v} e^{+\mathbf{u} x t}$:

  $$
  \mathcal{F}^{\mathbf{u}}[f \star g](t) = \sqrt{2\pi}\Big(\mathcal{F}^{\mathbf{u}}[f_1](t)\,\mathcal{F}^{\mathbf{u}}[g](t) + \mathcal{F}^{\mathbf{u}}[f_2](t)\,\mathbf{v}\,\mathcal{F}^{\mathbf{u}}[g](-t)\Big).
  $$

- **Discrete OHLC Form and Packet Target Role:** On the normalized OHLC quaternion window $\{q_k\}_{k=t-N}^{t}$, the discrete QFT evaluates as $\mathcal{F}_{\text{disc}}^{\mathbf{u}}[q](\omega) = \frac{1}{\sqrt{N+1}}\sum_{k=t-N}^{t} e^{-\mathbf{u} \omega k} q_k$. Across all packet systems below, $\mathcal{F}^{\mathbf{u}}$ serves as the chirp-free right-hand side target operator.

---

### Quaternion Linear Canonical Transform (QLCT) ###

Let $L = \begin{pmatrix} a & b \\ c & d \end{pmatrix} \in SL(2, \mathbb{R})$ be a real unimodular matrix ($\det(L) = a d - b c = 1$) and fix a pure unit quaternion $\mathbf{u} \in \mathbb{S}^2$. For $f \in L^1(\mathbb{R}; \mathbb{H}) \cap L^2(\mathbb{R}; \mathbb{H})$ and $t \in \mathbb{R}$, the **left-sided Quaternion Linear Canonical Transform (QLCT)** $\mathcal{L}_L^{\mathbf{u}}[f](t)$ is defined as:

$$
\mathcal{L}_L^{\mathbf{u}}[f](t) = \begin{cases}
\dfrac{e^{-\mathbf{u}\frac{\pi}{4}\operatorname{sgn}(b)}}{\sqrt{2\pi |b|}} \displaystyle\int_{\mathbb{R}} \exp\!\left(\frac{\mathbf{u}}{2 b}\left[a x^2 - 2 x t + d t^2\right]\right) f(x)\,dx & \text{if } b \neq 0, \\[12pt]
\dfrac{1}{\sqrt{a}}\,\exp\!\left(\dfrac{\mathbf{u} c t^2}{2 a}\right) f\!\left(\dfrac{t}{a}\right) & \text{if } b = 0,
\end{cases}
$$

where the prefactor satisfies $\frac{e^{-\mathbf{u}\frac{\pi}{4}\operatorname{sgn}(b)}}{\sqrt{2\pi |b|}} = \frac{1 - \mathbf{u}\operatorname{sgn}(b)}{2\sqrt{\pi |b|}} = \frac{1}{\sqrt{2\pi \mathbf{u} b}}$ in $\mathbb{C}_{\mathbf{u}}$.

#### Special Cases and Operational Properties ####

- **Reduction to QFT and QFrFT:** Setting $L = \begin{pmatrix} 0 & 1 \\ -1 & 0 \end{pmatrix}$ yields $\mathcal{L}_L^{\mathbf{u}}[f](t) = e^{-\mathbf{u}\frac{\pi}{4}}\mathcal{F}^{\mathbf{u}}[f](t)$ ($\text{QFT}_{\mathbf{u}} \subsetneq \text{QLCT}_{\mathbf{u}}$). Setting $L = \begin{pmatrix} \cos\theta & \sin\theta \\ -\sin\theta & \cos\theta \end{pmatrix} \in SO(2)$ recovers the Quaternion Fractional Fourier Transform of angle $\theta$.
- **Composition, Unitarity, and Exact Inversion:** On a shared axis $\mathbf{u}$, QLCT composition follows $SL(2, \mathbb{R})$ multiplication (up to the metaplectic Maslov phase):

  $$
  \mathcal{L}_{L_2}^{\mathbf{u}}\!\left[\mathcal{L}_{L_1}^{\mathbf{u}}[f]\right](t) = \mathcal{L}_{L_2 L_1}^{\mathbf{u}}[f](t), \qquad
  (\mathcal{L}_L^{\mathbf{u}})^{-1} = \mathcal{L}_{L^{-1}}^{\mathbf{u}}, \qquad
  L^{-1} = \begin{pmatrix} d & -b \\ -c & a \end{pmatrix}.
  $$

- **Spatial Differentiation and Coordinate Multiplication:** Integrating by parts against $K_L^{\mathbf{u}}(t, x)$ and using $a d - b c = 1$ with $\mathbf{u}^2 = -1$ gives:

  $$
  \mathcal{L}_L^{\mathbf{u}}\big[f^{(r)}(x)\big](t) = \left(a\frac{\partial}{\partial t} - \mathbf{u} c t\right)^r \mathcal{L}_L^{\mathbf{u}}[f](t), \qquad
  \mathcal{L}_L^{\mathbf{u}}\big[x f(x)\big](t) = \left(\mathbf{u} b\frac{\partial}{\partial t} + d t\right)\mathcal{L}_L^{\mathbf{u}}[f](t).
  $$

- **Chirp-Modulated Convolution ($b \neq 0$):** Defining $(f *_L^{\mathbf{u}} g)(x) = \frac{e^{-\mathbf{u}\frac{\pi}{4}\operatorname{sgn}(b)}}{\sqrt{2\pi |b|}} \int_{\mathbb{R}} e^{-\frac{\mathbf{u} a}{b}\tau(x - \tau)}\,f(\tau)\,g(x - \tau)\,d\tau$, for $\mathbb{C}_{\mathbf{u}}$-valued $f$ we have $\mathcal{L}_L^{\mathbf{u}}[f *_L^{\mathbf{u}} g](t) = e^{-\frac{\mathbf{u} d t^2}{2 b}}\,\mathcal{L}_L^{\mathbf{u}}[f](t)\,\mathcal{L}_L^{\mathbf{u}}[g](t)$ (and for general $f = f_1 + f_2\mathbf{v}$, the $\mathbf{v}$-component couples with the conjugate-axis transform $\mathcal{L}_L^{-\mathbf{u}}[g](t)$).
- **Quaternion General Fractional Packet:** Pairing an $SL(2, \mathbb{R})$ Iwasawa dictionary $\{L_0, \dots, L_{n-1}\}$ with unit axes $\{\mathbf{u}_0, \dots, \mathbf{u}_{n-1}\} \subset \mathbb{S}^2$ yields the right-$\mathbb{H}$-linear packet system $\sum_{s=0}^{n-1} \mathcal{L}_{L_s}^{\mathbf{u}_s}[f_{rn+s}](x_{rn+s})\,\alpha_s \approx \mathcal{F}^{\mathbf{u}}[f_{(r+1)n-1}](x_{(r+1)n})$, solved via $\chi(X)$ Householder QR.

---

### Quaternion Matrix Product Transform (QMPT) ###

Let $M \in SL(m, \mathbb{R})$ ($m \ge 4$) and let $z = [z_1, \dots, z_m]^T \in \mathbb{R}^m$ be the binomial coordinate vector $z_r = \binom{m}{r} a^{m-r} b^r$ ($a, b \neq 0$, $|a| \neq |b|$, $\|z\|_2^2 = z^T z > 0$) from [MatrixProductTransform.md](MatrixProductTransform.md), subject to:

1. $\det(M) = 1$ ($M \in SL(m, \mathbb{R})$, $m \ge 4$),
2. positive leading $2 \times 2$ symplectic minor $\Delta_2(M) = M_{00} M_{11} - M_{01} M_{10} > 0$, inducing

   $$
   \widehat{L}(M) = \frac{1}{\sqrt{\Delta_2(M)}} \begin{pmatrix} M_{00} & M_{01} \\ M_{10} & M_{11} \end{pmatrix} = \begin{pmatrix} \alpha_M & \beta_M \\ \gamma_M & \delta_M \end{pmatrix} \in SL(2, \mathbb{R}),
   $$

3. non-zero Rayleigh quotient $\rho_M = \frac{z^T M z}{z^T z} \neq 0$, defining the scale-invariant Heisenberg–Weyl phase-space displacement:

   $$
   \xi_M = \rho_M - 1 = \frac{z^T (M - I_m) z}{\|z\|_2^2} \in \mathbb{R}, \qquad
   \lambda_{\min}(S_M) - 1 \le \xi_M \le \lambda_{\max}(S_M) - 1,
   $$

   where $S_M = \frac{1}{2}(M + M^T)$.

#### Transform Definition and 3D Weyl Extension ####

For a pure unit quaternion $\mathbf{u} \in \mathbb{S}^2$ and $f \in L^1(\mathbb{R}; \mathbb{H}) \cap L^2(\mathbb{R}; \mathbb{H})$, the **left-sided Quaternion Matrix Product Transform (QMPT)** $\mathcal{M}_{(M, z)}^{\mathbf{u}}[f](t)$ is defined across both branches by:

$$
\mathcal{M}_{(M, z)}^{\mathbf{u}}[f](t) = \begin{cases}
\dfrac{e^{-\mathbf{u}\frac{\pi}{4}\operatorname{sgn}(\beta_M)}}{\sqrt{2\pi |\beta_M|}} \displaystyle\int_{\mathbb{R}} \exp\!\left(\frac{\mathbf{u}}{2\beta_M}\left[\alpha_M x^2 - 2 x t + \delta_M t^2\right] + \mathbf{u}\xi_M x\right) f(x)\,dx & \text{if } \beta_M \neq 0, \\[12pt]
\dfrac{1}{\sqrt{\alpha_M}}\,\exp\!\left(\dfrac{\mathbf{u}\gamma_M t^2}{2\alpha_M} + \dfrac{\mathbf{u}\xi_M t}{\alpha_M}\right) f\!\left(\dfrac{t}{\alpha_M}\right) & \text{if } \beta_M = 0.
\end{cases}
$$

Equivalently, in the quaternionic Extended Metaplectic representation:

$$
\mathcal{M}_{(M, z)}^{\mathbf{u}}[f](t) = \mathcal{L}_{\widehat{L}(M)}^{\mathbf{u}}\!\left[e^{\mathbf{u}\xi_M (\cdot)}\,f\right](t) = \exp\!\left(\mathbf{u}\delta_M \xi_M t - \frac{\mathbf{u}}{2}\beta_M \delta_M \xi_M^2\right) \mathcal{L}_{\widehat{L}(M)}^{\mathbf{u}}[f](t - \beta_M \xi_M).
$$

- **Non-Commutative 3D Weyl Extension (Unique to $\mathbb{H}$):** Partitioning the $m$-dimensional contraction into three real Rayleigh displacements $(\xi_1, \xi_2, \xi_3) \in \mathbb{R}^3$ forms a pure-quaternion Weyl vector $\boldsymbol{\xi}_M = \xi_1 i + \xi_2 j + \xi_3 k \in \operatorname{Im}(\mathbb{H})$. Defining $\mathcal{M}_{(M, z)}^{\mathbf{u}, \boldsymbol{\xi}_M}[f](t) = \mathcal{L}_{\widehat{L}(M)}^{\mathbf{u}}\!\left[e^{\boldsymbol{\xi}_M (\cdot)}\,f\right](t)$ remains strictly unitary on $L^2(\mathbb{R}; \mathbb{H})$ (since $\|e^{\boldsymbol{\xi}_M x}\| = 1$) with exact inverse $e^{-\boldsymbol{\xi}_M x}\,\mathcal{L}_{\widehat{L}(M)^{-1}}^{\mathbf{u}}[F](x)$. Expanding $e^{\boldsymbol{\xi}_M x} = \cos(\omega x) + \hat{\boldsymbol{\xi}}_M \sin(\omega x)$ ($\omega = \|\boldsymbol{\xi}_M\|$) expresses the transform analytically as a linear combination of two shifted QLCTs at $t \pm \beta_M \omega$ while introducing genuine 3D rotational coupling across the four OHLC channels whenever $\boldsymbol{\xi}_M \nparallel \mathbf{u}$.

#### Proper Inclusion ($\text{QLCT}_{\mathbf{u}} \subsetneq \text{QMPT}_{\mathbf{u}}$) and Operational Properties ####

- **Exact Embedding:** For any $L = \begin{pmatrix} a_L & b_L \\ c_L & d_L \end{pmatrix} \in SL(2, \mathbb{R})$, the purely real block-unimodular embedding $\iota(L) = \operatorname{diag}\!\left(L,\, \begin{pmatrix} 1 & \tau_L \\ 0 & 1 \end{pmatrix},\, I_{m-4}\right) \in SL(m, \mathbb{R})$ with $\tau_L = -\frac{(a_L - 1) z_1^2 + (b_L + c_L) z_1 z_2 + (d_L - 1) z_2^2}{z_3 z_4}$ satisfies $\widehat{L}(\iota(L)) = L$ and $\xi_{\iota(L)} = 0$, giving $\mathcal{M}_{(\iota(L), z)}^{\mathbf{u}}[f](t) \equiv \mathcal{L}_L^{\mathbf{u}}[f](t)$ identically. Conversely, whenever $\xi_M \neq 0$ and $\beta_M \neq 0$, $\|\mathcal{M}_{(M, z)}^{\mathbf{u}}[\mathcal{N}(0, \sigma^2)](t)\|$ peaks uniquely at $t_* = \beta_M \xi_M \neq 0$, whereas every homogeneous QLCT peaks at $t = 0$. Thus $\text{QLCT}_{\mathbf{u}} \subsetneq \text{QMPT}_{\mathbf{u}}$.
- **Unitarity, Differentiation, and Coordinate Multiplication:** $\mathcal{M}_{(M, z)}^{\mathbf{u}}$ is unitary on $L^2(\mathbb{R}; \mathbb{H})$ with $(\mathcal{M}_{(M, z)}^{\mathbf{u}})^{-1} = (\mathcal{M}_{(M, z)}^{\mathbf{u}})^*$ and satisfies:

  $$
  \mathcal{M}_{(M, z)}^{\mathbf{u}}\big[f^{(r)}(x)\big](t) = \left(\alpha_M \frac{\partial}{\partial t} - \mathbf{u}\gamma_M t - \mathbf{u}\xi_M\right)^r \mathcal{M}_{(M, z)}^{\mathbf{u}}[f](t), \qquad
  \mathcal{M}_{(M, z)}^{\mathbf{u}}\big[x f(x)\big](t) = \left(\mathbf{u}\beta_M \frac{\partial}{\partial t} + \delta_M t\right)\mathcal{M}_{(M, z)}^{\mathbf{u}}[f](t).
  $$

- **Quaternion Matrix Product Packet:** Pairing an $SL(16, \mathbb{R})$ Iwasawa dictionary $\{M_0, \dots, M_{n-1}\}$ ($n = 7$) subject to the minor/skew/passband guardrails of [MatrixProductTransform.md](MatrixProductTransform.md) with unit axes $\{\mathbf{u}_0, \dots, \mathbf{u}_{n-1}\} \subset \mathbb{S}^2$ produces the right-$\mathbb{H}$-linear packet $\sum_{s=0}^{n-1} \mathcal{M}_{(M_s, z)}^{\mathbf{u}_s}[f_{rn+s}](x_{rn+s})\,\alpha_s \approx \mathcal{F}^{\mathbf{u}}[f_{(r+1)n-1}](x_{(r+1)n})$, solved via $\chi(X)$ Householder QR.

---

### Quaternion Prime Ratio Transform (QPRT) ###

Let $\mathbb{P}_{m+3} = \{p_0, p_1, \dots, p_{m+3}\}$ be the first $m + 4$ prime numbers ($m \ge 4$) and form the strictly positive prime-ratio coordinate vector $y = [y_1, \dots, y_m]^T \in \mathbb{R}_{>0}^m$ from [PrimeRatioTransform.md](PrimeRatioTransform.md):

$$
y_r = \binom{m}{r}\left(\frac{p_r}{p_{r+1}}\right)^r \left(\frac{p_{r+2}}{p_{r+3}}\right)^{m - r} > 0, \qquad r = 1, \dots, m.
$$

Because every consecutive prime ratio satisfies $\frac{2}{3} \le \frac{p_r}{p_{r+1}} < 1$, $y$ breaks Veronese geometric symmetry via unique prime factorization and, at $m = 20$, concentrates $91.1\%$ of $\|y\|_2^2$ on the twin-prime interior plateau $(y_9, y_{10}, y_{11}, y_{12})$ — nearly orthogonal to the leading $2 \times 2$ symplectic coordinates $(y_1, y_2)$.

Given $M \in SL(m, \mathbb{R})$ with $\Delta_2(M) > 0$ (inducing $\widehat{L}(M) = \begin{pmatrix} \alpha_M & \beta_M \\ \gamma_M & \delta_M \end{pmatrix} \in SL(2, \mathbb{R})$) and $y^T M y \neq 0$, define the Rayleigh-normalized twin-prime Weyl displacement:

$$
\rho_{(M, y)} = \frac{y^T M y}{y^T y} \in \mathbb{R} \setminus \{0\}, \qquad
\xi_{(M, y)} = \rho_{(M, y)} - 1 = \frac{y^T (M - I_m) y}{\|y\|_2^2} \in \mathbb{R}.
$$

#### Transform Definition and Twin-Prime 3D Weyl Coupling ####

For a pure unit quaternion $\mathbf{u} \in \mathbb{S}^2$ and $f \in L^1(\mathbb{R}; \mathbb{H}) \cap L^2(\mathbb{R}; \mathbb{H})$, the **left-sided Quaternion Prime Ratio Transform (QPRT)** $\wp_{(M, y)}^{\mathbf{u}}[f](t)$ is defined across both branches as:

$$
\wp_{(M, y)}^{\mathbf{u}}[f](t) = \begin{cases}
\dfrac{e^{-\mathbf{u}\frac{\pi}{4}\operatorname{sgn}(\beta_M)}}{\sqrt{2\pi |\beta_M|}} \displaystyle\int_{\mathbb{R}} \exp\!\left(\frac{\mathbf{u}}{2\beta_M}\left[\alpha_M x^2 - 2 x t + \delta_M t^2\right] + \mathbf{u}\xi_{(M, y)} x\right) f(x)\,dx & \text{if } \beta_M \neq 0, \\[12pt]
\dfrac{1}{\sqrt{\alpha_M}}\,\exp\!\left(\dfrac{\mathbf{u}\gamma_M t^2}{2\alpha_M} + \dfrac{\mathbf{u}\xi_{(M, y)} t}{\alpha_M}\right) f\!\left(\dfrac{t}{\alpha_M}\right) & \text{if } \beta_M = 0,
\end{cases}
$$

which factors identically as $\wp_{(M, y)}^{\mathbf{u}}[f](t) = \mathcal{L}_{\widehat{L}(M)}^{\mathbf{u}}\!\left[e^{\mathbf{u}\xi_{(M, y)} (\cdot)}\,f\right](t)$. Splitting the interior prime-ratio support at $m = 20$ into three disjoint mode bands — e.g., $y^{(1)}$ (lower interior $y_6, \dots, y_8$), $y^{(2)}$ (twin-prime core $y_9, \dots, y_{12}$), and $y^{(3)}$ (upper interior $y_{13}, \dots, y_{15}$) — naturally induces a unitary 3D pure-quaternion Weyl vector $\boldsymbol{\xi}_{(M, y)} = \xi_{(M, y^{(1)})} i + \xi_{(M, y^{(2)})} j + \xi_{(M, y^{(3)})} k \in \operatorname{Im}(\mathbb{H})$ that couples all four OHLC channels while staying decoupled from the leading $2 \times 2$ symplectic block $\widehat{L}(M)$.

#### Proper Inclusion ($\text{QLCT}_{\mathbf{u}} \subsetneq \text{QPRT}_{\mathbf{u}}$) and Operational Properties ####

- **Exact Embedding:** For any $L = \begin{pmatrix} a_L & b_L \\ c_L & d_L \end{pmatrix} \in SL(2, \mathbb{R})$, the purely real block-unimodular embedding $\iota_y(L) = \operatorname{diag}\!\left(L,\, \begin{pmatrix} 1 & \tau_L \\ 0 & 1 \end{pmatrix},\, I_{m-4}\right) \in SL(m, \mathbb{R})$ with $\tau_L = -\frac{(a_L - 1) y_1^2 + (b_L + c_L) y_1 y_2 + (d_L - 1) y_2^2}{y_3 y_4} = \mathcal{O}(10^{-2})$ (at $m = 20$) yields $\widehat{L}(\iota_y(L)) = L$ and $\xi_{(\iota_y(L), y)} = 0$, proving $\wp_{(\iota_y(L), y)}^{\mathbf{u}}[f](t) \equiv \mathcal{L}_L^{\mathbf{u}}[f](t)$, while any $M$ with $\xi_{(M, y)} \neq 0, \beta_M \neq 0$ shifts the Gaussian modulus peak to $t_* = \beta_M \xi_{(M, y)} \neq 0$, establishing $\text{QLCT}_{\mathbf{u}} \subsetneq \text{QPRT}_{\mathbf{u}}$.
- **Unitarity, Differentiation, and Coordinate Multiplication:** $\wp_{(M, y)}^{\mathbf{u}}$ is unitary on $L^2(\mathbb{R}; \mathbb{H})$ with $(\wp_{(M, y)}^{\mathbf{u}})^{-1} = (\wp_{(M, y)}^{\mathbf{u}})^*$ and satisfies:

  $$
  \wp_{(M, y)}^{\mathbf{u}}\big[f^{(r)}(x)\big](t) = \left(\alpha_M \frac{\partial}{\partial t} - \mathbf{u}\gamma_M t - \mathbf{u}\xi_{(M, y)}\right)^r \wp_{(M, y)}^{\mathbf{u}}[f](t), \qquad
  \wp_{(M, y)}^{\mathbf{u}}\big[x f(x)\big](t) = \left(\mathbf{u}\beta_M \frac{\partial}{\partial t} + \delta_M t\right)\wp_{(M, y)}^{\mathbf{u}}[f](t).
  $$

- **Quaternion Prime Ratio Packet:** Pairing the interior-coupled $SL(20, \mathbb{R})$ dictionary $\{M_0, \dots, M_{n-1}\}$ ($n = 9$) of [PrimeRatioTransform.md](PrimeRatioTransform.md) with unit axes $\{\mathbf{u}_0, \dots, \mathbf{u}_{n-1}\} \subset \mathbb{S}^2$ yields the right-$\mathbb{H}$-linear packet $\sum_{s=0}^{n-1} \wp_{(M_s, y)}^{\mathbf{u}_s}[f_{rn+s}](x_{rn+s})\,\alpha_s \approx \mathcal{F}^{\mathbf{u}}[f_{(r+1)n-1}](x_{(r+1)n})$, solved to full precision via $\chi(X)$ Householder QR.

---

## Quaternion Matrix Product PDE Packet ##

We extend Formulation C of [PDEAndMatrixTransform.md](PDEAndMatrixTransform.md) to $\mathbb{H}$, coupling a pruned **4-term linear Telegrapher / Fokker–Planck PDE core** in the left-sided quaternionic Extended Metaplectic domain with a multi-scale **$SL(m, \mathbb{R})$ quaternion wave-packet basis** against a **chirp-free forward target transform** on the right-hand side.

Because every quaternion equation supplies **four real constraints** instead of two, the quaternionic PDE packet jointly captures intra-bar OHLC microstructure (close returns, overnight gaps, upper/lower wicks) while achieving **shorter lookback windows** than its complex counterpart at equal residual degrees of freedom, and remaining drop-in compatible with the continuous 6-field transform-state interface (`p`, `r_squared`, `predicted_return`, `weyl_bias`, `spectral_centroid`, `coeff_drift`).

### Standardized 4-Channel OHLC Density and $\mathcal{M}^{\mathbf{u}}$-Domain PDE Core ###

To keep spatial derivatives $\partial_x u_k$ and $\partial_{xx} u_k$ well-conditioned and avoid collinearity across raw OHLC ratios, map each bar $k$ into four **decorrelated log-OHLC return channels**:

$$
r_{k,0} = \ln\!\left(\frac{c_k}{c_{k-1}}\right), \qquad
r_{k,1} = \ln\!\left(\frac{o_k}{c_{k-1}}\right), \qquad
r_{k,2} = \ln\!\left(\frac{h_k}{\max(o_k, c_k)}\right), \qquad
r_{k,3} = \ln\!\left(\frac{\min(o_k, c_k)}{l_k}\right),
$$

representing close-to-close return, overnight gap, upper-wick extension, and lower-wick excursion, respectively. Standardizing each channel by its trailing slow-window standard deviation $s_d > 0$ ($N_s = 360$, $d \in \{0, 1, 2, 3\}$) gives standardized coordinates $x_{k,d} = r_{k,d} / s_d$ and standardized PDFs $u_{k,d}(x) = s_d\,f_{k,d}(s_d x)$ (Gaussian $\mathcal{N}$ or Hyperbolic $\text{NIG}$ with $\lambda = -\frac{1}{2}$), packed into the **4-channel quaternion density**:

$$
u_k(x) = u_{k,0}(x) + u_{k,1}(x)\,i + u_{k,2}(x)\,j + u_{k,3}(x)\,k \in L^1(\mathbb{R}; \mathbb{H}) \cap L^2(\mathbb{R}; \mathbb{H}).
$$

*(Note: Standard componentwise log-returns $\ln(\hat{o}_k), \ln(\hat{h}_k), \ln(\hat{l}_k), \ln(\hat{c}_k)$ from `OHLC Bars in ℍ` satisfy the exact same formalism; the decorrelated basis above is preferred numerically to lower matrix condition numbers.)*

#### Eulerian Backward Time Differences and Spatial Intertwining ####

Holding the standardized evaluation coordinate $x \in \mathbb{R}$ fixed across bars $k, k-1, k-2$, define the causal Eulerian time differences:

$$
\Delta_t u_k(x) = u_k(x) - u_{k-1}(x), \qquad
\Delta_t^2 u_k(x) = u_k(x) - 2 u_{k-1}(x) + u_{k-2}(x).
$$

Because any fixed left-sided operator $\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}$ ($M_{\text{pde}} \in SL(m, \mathbb{R})$, $\Delta_2(M_{\text{pde}}) > 0$, $\beta_0 \neq 0$, $\mathbf{u} \in \mathbb{S}^2$) is linear and time-independent, Eulerian differences commute identically with $\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}$, while spatial derivatives obey the intertwining identity $\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[\partial_x^r u](t) = (\Lambda_0^{\mathbf{u}})^r\,\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[u](t)$ with $\Lambda_0^{\mathbf{u}} = \alpha_0 \frac{\partial}{\partial t} - \mathbf{u}\gamma_0 t - \mathbf{u}\xi_0$.

Applying $\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}$ to the right-$\mathbb{H}$-linear 4-term Telegrapher / Fokker–Planck PDE core $\mathcal{D}_{\boldsymbol{\theta}}[u_k]$ ($\boldsymbol{\theta} = (A, B, C, D)^T$) evaluated at standardized close coordinate $t = x_{k,0}$ yields:

$$
\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}\!\big[\mathcal{D}_{\boldsymbol{\theta}}[u_k]\big](x_{k,0})
= \mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[\Delta_t^2 u_k](x_{k,0})\,A
+ \mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[\Delta_t u_k](x_{k,0})\,B
+ \mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[\partial_{xx} u_k](x_{k,0})\,C
+ \mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[\partial_x u_k](x_{k,0})\,D.
$$

#### Closed-Form Evaluation for Gaussian and Hyperbolic NIG Channels ####

Let $t_{\text{eff}} = t - \beta_0 \xi_0$ and $e_0 = 1, e_1 = i, e_2 = j, e_3 = k$. Since left-sided $\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}$ acts independently on each real component density $u_{k,d}(x)$ and commutes with the basis units $e_d$ on the right:

- **Gaussian Channels ($u_{k,d} = \mathcal{N}(\mu_{k,d}, \sigma_{k,d}^2)$):** Each channel admits exact $O(1)$ cancellation-free algebraic multipliers in $\mathbb{C}_{\mathbf{u}}$:

  $$
  q_1^{\mathbf{u}}(t;\,\mu, \sigma^2) = \frac{\mathbf{u}\,(t_{\text{eff}} - \alpha_0 \mu)}{\beta_0 - \mathbf{u}\alpha_0 \sigma^2}, \qquad
  q_2^{\mathbf{u}}(t;\,\mu, \sigma^2) = \big(q_1^{\mathbf{u}}(t;\,\mu, \sigma^2)\big)^2 + \frac{\mathbf{u}\alpha_0}{\beta_0 - \mathbf{u}\alpha_0 \sigma^2},
  $$

  $$
  \mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[\partial_x^r u_k](t) = \sum_{d=0}^{3} q_r^{\mathbf{u}}(t;\,\mu_{k,d}, \sigma_{k,d}^2)\,\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[u_{k,d}](t)\,e_d \qquad (r \in \{1, 2\}).
  $$

- **Chirp-Free PDE Anchor Fast Path ($\alpha_0 = 0, \beta_0 \neq 0$ — Recommended for Production):** When $\alpha_0 = 0$, the multipliers become independent of channel parameters:

  $$
  q_1^{\mathbf{u}}(t) = \frac{\mathbf{u}\,t_{\text{eff}}}{\beta_0}, \qquad
  q_2^{\mathbf{u}}(t) = -\frac{t_{\text{eff}}^2}{\beta_0^2},
  $$

  so **both 4-channel Gaussian and 4-channel Hyperbolic NIG PDE entries execute in $O(1)$ elementary closed form with zero quadrature**:

  $$
  \mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[\partial_x u_k](t) = \frac{\mathbf{u}\,t_{\text{eff}}}{\beta_0}\,\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[u_k](t), \qquad
  \mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[\partial_{xx} u_k](t) = -\frac{t_{\text{eff}}^2}{\beta_0^2}\,\mathcal{M}_{(M_{\text{pde}}, v)}^{\mathbf{u}}[u_k](t).
  $$

- **General Symplectic NIG Anchor ($\alpha_0 \neq 0, \beta_0 \neq 0$):** Each channel $d \in \{0, 1, 2, 3\}$ reuses the 16-pair symmetric Gauss–Hermite Inverse Gaussian subordinator quadrature of [PDEAndMatrixTransform.md](PDEAndMatrixTransform.md) with $i \mapsto \mathbf{u}$.

#### Chirp-Free Forward Target Right-Hand Side ####

Choose a unimodular chirp-free target matrix $M_{\text{rhs}} \in SL(m, \mathbb{R})$ with $\widehat{L}(M_{\text{rhs}}) = \begin{pmatrix} 0 & \beta_{\text{rhs}} \\ -\beta_{\text{rhs}}^{-1} & 0 \end{pmatrix}$ ($\alpha_{\text{rhs}} = \delta_{\text{rhs}} = 0$, $\beta_{\text{rhs}} \neq 0$) and Rayleigh-normalized shift $\xi_{\text{rhs}} = \frac{v^T M_{\text{rhs}} v}{v^T v} - 1$. At shifted frequency $\omega = \xi_{\text{rhs}} - \frac{x_{k+1,0}}{\beta_{\text{rhs}}}$ and prefactor $c_{\beta_{\text{rhs}}}^{\mathbf{u}} = \frac{e^{-\mathbf{u}\frac{\pi}{4}\operatorname{sgn}(\beta_{\text{rhs}})}}{\sqrt{2\pi |\beta_{\text{rhs}}|}}$, the target $b_k = \mathcal{M}_{(M_{\text{rhs}}, v)}^{\mathbf{u}}[u_k](x_{k+1,0}) \in \mathbb{H}$ evaluates in $O(1)$ closed form for both density families:

$$
b_k = c_{\beta_{\text{rhs}}}^{\mathbf{u}} \sum_{d=0}^{3} \phi_{k,d}^{\mathbf{u}}(\omega)\,e_d,
$$

where $\phi_{k,d}^{\mathbf{u}}(\omega) = \exp\!\left(\mathbf{u}\mu_{k,d}\omega - \frac{1}{2}\sigma_{k,d}^2 \omega^2\right)$ for Gaussian and $\phi_{k,d}^{\mathbf{u}}(\omega) = \exp\!\left(\mathbf{u}\mu_{k,d}\omega + \sigma_{k,d}\!\left(\gamma_{k,d} - \sqrt{\gamma_{k,d}^2 + \omega^2 - 2\mathbf{u}\beta_{k,d}\omega}\right)\right)$ for NIG. Setting $M_{\text{rhs}} = \iota_v(J_2)$ recovers the classical QFT target, and setting $M_{\text{pde}} = M_{\text{rhs}}$ makes both the PDE block $W$ and target $\mathbf{b}$ execute in $O(1)$ closed form.

---

### General Case: Quaternion Matrix Product PDE Packet (QMPT-PDE) ###

Specialize the contraction vector to the degree-16 binomial vector $v = z = [z_1, \dots, z_{16}]^T \in \mathbb{R}^{16}$ ($z_r = \binom{16}{r} a^{16-r} b^r$, $a = 1.0$, $b = \frac{1}{16}$, $\|z\|_2^2 \approx 1.2392$) and pair an $SL(16, \mathbb{R})$ Iwasawa dictionary $\{M_0, \dots, M_{n-1}\}$ ($n = 7$, subject to the minor, symmetric-dominance, passband, and Weyl guardrails of [PDEAndMatrixTransform.md](PDEAndMatrixTransform.md)) with unit pure-quaternion axes $\{\mathbf{u}_0, \dots, \mathbf{u}_{n-1}\} \subset \mathbb{S}^2$.

#### Coupled Stride-$n$ System in $\mathbb{H}$ ####

For each block row $r = 0, 1, \dots, m_{\text{rows}} - 1$ with terminal bar $k_r = (r + 1) n - 1$ ($k_0 = n - 1 \ge 2$), assemble the right-$\mathbb{H}$-linear coupled system:

$$
\begin{cases}
\begin{aligned}
&\Big(\mathcal{M}_{(M_{\text{pde}}, z)}^{\mathbf{u}}[\Delta_t^2 u_{n-1}](x_{n-1,0})\,A + \mathcal{M}_{(M_{\text{pde}}, z)}^{\mathbf{u}}[\Delta_t u_{n-1}](x_{n-1,0})\,B + \mathcal{M}_{(M_{\text{pde}}, z)}^{\mathbf{u}}[\partial_{xx} u_{n-1}](x_{n-1,0})\,C + \mathcal{M}_{(M_{\text{pde}}, z)}^{\mathbf{u}}[\partial_x u_{n-1}](x_{n-1,0})\,D\Big) \\
&\qquad + \sum_{s=0}^{n-1} \mathcal{M}_{(M_s, z)}^{\mathbf{u}_s}[u_s](x_{s,0})\,\alpha_s \;=\; \mathcal{M}_{(M_{\text{rhs}}, z)}^{\mathbf{u}}[u_{n-1}](x_{n,0}) \\[8pt]
&\hspace{4.5cm} \vdots \\[6pt]
&\Big(\mathcal{M}_{(M_{\text{pde}}, z)}^{\mathbf{u}}[\Delta_t^2 u_{k_{m_{\text{rows}}-1}}](x_{k_{m_{\text{rows}}-1},0})\,A + \mathcal{M}_{(M_{\text{pde}}, z)}^{\mathbf{u}}[\Delta_t u_{k_{m_{\text{rows}}-1}}](x_{k_{m_{\text{rows}}-1},0})\,B + \mathcal{M}_{(M_{\text{pde}}, z)}^{\mathbf{u}}[\partial_{xx} u_{k_{m_{\text{rows}}-1}}](x_{k_{m_{\text{rows}}-1},0})\,C + \mathcal{M}_{(M_{\text{pde}}, z)}^{\mathbf{u}}[\partial_x u_{k_{m_{\text{rows}}-1}}](x_{k_{m_{\text{rows}}-1},0})\,D\Big) \\
&\qquad + \sum_{s=0}^{n-1} \mathcal{M}_{(M_s, z)}^{\mathbf{u}_s}[u_{(m_{\text{rows}}-1)n + s}](x_{(m_{\text{rows}}-1)n + s,0})\,\alpha_s \;=\; \mathcal{M}_{(M_{\text{rhs}}, z)}^{\mathbf{u}}[u_{m_{\text{rows}} n - 1}](x_{m_{\text{rows}} n, 0})
\end{aligned}
\end{cases}
$$

Compactly, $W\boldsymbol{\theta} + P\boldsymbol{\alpha} \approx \mathbf{b}$ with $W \in \mathbb{H}^{m_{\text{rows}} \times 4}$, $P \in \mathbb{H}^{m_{\text{rows}} \times n}$, and $\mathbf{b} \in \mathbb{H}^{m_{\text{rows}}}$.

#### Solve Mode 1 (Recommended): Mixed Real-PDE + Quaternion-Packet ####

Constraining $\boldsymbol{\theta} = (A, B, C, D)^T \in \mathbb{R}^4$ preserves exact physical damping ($B \le 0$) and forward diffusion ($C > 0$) while letting $\boldsymbol{\alpha} \in \mathbb{H}^n$ couple all four OHLC channels. For any quaternion entry $p = p_0 + p_1 i + p_2 j + p_3 k$, its $4 \times 4$ real left-multiplication matrix is:

$$
L(p) = \begin{pmatrix}
p_0 & -p_1 & -p_2 & -p_3 \\
p_1 & p_0 & -p_3 & p_2 \\
p_2 & p_3 & p_0 & -p_1 \\
p_3 & -p_2 & p_1 & p_0
\end{pmatrix} \in \mathbb{R}^{4 \times 4}.
$$

Decomposing $W = W^{(0)} + W^{(1)} i + W^{(2)} j + W^{(3)} k$ and $\mathbf{b} = \mathbf{b}^{(0)} + \mathbf{b}^{(1)} i + \mathbf{b}^{(2)} j + \mathbf{b}^{(3)} k$ yields the **strictly real $4 m_{\text{rows}} \times (4 n + 4)$ Ridge-QR system**:

$$
\underbrace{\begin{pmatrix}
W^{(0)} & P^{(0)} & -P^{(1)} & -P^{(2)} & -P^{(3)} \\
W^{(1)} & P^{(1)} & P^{(0)} & -P^{(3)} & P^{(2)} \\
W^{(2)} & P^{(2)} & P^{(3)} & P^{(0)} & -P^{(1)} \\
W^{(3)} & P^{(3)} & -P^{(2)} & P^{(1)} & P^{(0)}
\end{pmatrix}}_{X_{\mathbb{R}} \in \mathbb{R}^{4 m_{\text{rows}} \times (4n + 4)}}
\underbrace{\begin{pmatrix}
\boldsymbol{\theta} \\
\boldsymbol{\alpha}^{(0)} \\
\boldsymbol{\alpha}^{(1)} \\
\boldsymbol{\alpha}^{(2)} \\
\boldsymbol{\alpha}^{(3)}
\end{pmatrix}}_{\mathbf{c}_{\mathbb{R}} \in \mathbb{R}^{4n + 4}}
\;\approx\;
\underbrace{\begin{pmatrix}
\mathbf{b}^{(0)} \\
\mathbf{b}^{(1)} \\
\mathbf{b}^{(2)} \\
\mathbf{b}^{(3)}
\end{pmatrix}}_{\mathbf{b}_{\mathbb{R}} \in \mathbb{R}^{4 m_{\text{rows}}}},
\qquad
\mathbf{c}_{\mathbb{R}}^* = \arg\min_{\mathbf{c}_{\mathbb{R}}} \Big(\|X_{\mathbb{R}}\mathbf{c}_{\mathbb{R}} - \mathbf{b}_{\mathbb{R}}\|_2^2 + \lambda\|\mathbf{c}_{\mathbb{R}}\|_2^2\Big)
$$

with $\lambda \approx 10^{-4}$ and exact residual identity $\|W\boldsymbol{\theta} + P\boldsymbol{\alpha} - \mathbf{b}\|_2^2 \equiv \|X_{\mathbb{R}}\mathbf{c}_{\mathbb{R}} - \mathbf{b}_{\mathbb{R}}\|_2^2$. Strict overdetermination requires $4 m_{\text{rows}} > 4n + 4 \iff m_{\text{rows}} \ge n + 2$. For **$n = 7$**, choosing **$m_{\text{rows}} = n + 2 = 9$** yields a **$36 \times 32$ real** system with **$\text{df}_{\text{res}} = 4$ real** over only **$63$ bars** (down from $77$ bars in the complex formulation).

#### Solve Mode 2 (Optional): Full-Quaternion Spin-Coupled Dispersive PDE ####

Allowing $\boldsymbol{\theta} \in \mathbb{H}^4$ alongside $\boldsymbol{\alpha} \in \mathbb{H}^7$ upgrades the PDE core to a **4-channel spin-coupled dispersive wave-packet operator** (where $\operatorname{Im}(C) \in \operatorname{Im}(\mathbb{H})$ mixes dispersion across OHLC channels). Applying the isometric complex adjoint $\chi : \mathbb{H}^{m_{\text{rows}} \times (n+4)} \hookrightarrow \mathbb{C}^{2 m_{\text{rows}} \times 2(n+4)}$ directly to $[W \mid P]$ gives the complex Ridge-QR system:

$$
\chi\!\big(\begin{pmatrix} W & P \end{pmatrix}\big)\,\chi\!\begin{pmatrix} \boldsymbol{\theta} \\ \boldsymbol{\alpha} \end{pmatrix} \;\approx\; \chi(\mathbf{b}).
$$

Maintaining $\text{df}_{\text{res}} = 4$ real requires **$m_{\text{rows}} = n + 5 = 12$**, yielding a **$24 \times 22$ complex** system over an **$84$-bar** lookback window, with physical stability monitored on the scalar parts $\operatorname{Sc}(B) \le 0$ and $\operatorname{Sc}(C) > 0$.

---

### Specialization Case: Quaternion Prime Ratio PDE Packet (QPRT-PDE) ###

The **Specialization Case** replaces the binomial vector $z \in \mathbb{R}^{16}$ with the number-theoretic **prime-ratio vector $v = y = [y_1, \dots, y_{20}]^T \in \mathbb{R}_{>0}^{20}$** ($y_r = \binom{20}{r}\left(\frac{p_r}{p_{r+1}}\right)^r \left(\frac{p_{r+2}}{p_{r+3}}\right)^{20-r}$) and the interior-coupled $SL(20, \mathbb{R})$ dictionary $\{M_0, \dots, M_{n-1}\}$ ($n = 9$, or compact $n = 7$) of [PDEAndMatrixTransform.md](PDEAndMatrixTransform.md), paired with unit axes $\{\mathbf{u}_0, \dots, \mathbf{u}_{n-1}\} \subset \mathbb{S}^2$.

Because $91.1\%$ of $\|y\|_2^2$ resides on the twin-prime interior plateau $(y_9, \dots, y_{12})$ while $(y_1, y_2)$ carry $8.03 \times 10^{-7}\%$, the leading symplectic block $\widehat{L}(M)$ and the Rayleigh-normalized Weyl shift $\xi_{(M, y)} = \frac{y^T (M - I_{20}) y}{\|y\|_2^2}$ (or the 3-band interior pure-quaternion Weyl vector $\boldsymbol{\xi}_{(M, y)} \in \operatorname{Im}(\mathbb{H})$) act on nearly orthogonal subspaces of $SL(20, \mathbb{R})$.

#### Coupled Stride-$n$ System in $\mathbb{H}$ ####

For $n = 9$ (or compact $n = 7$) and block rows $r = 0, \dots, m_{\text{rows}} - 1$ ($k_r = (r+1)n - 1$), define $W^{(y)} \in \mathbb{H}^{m_{\text{rows}} \times 4}$, $P^{(y)} \in \mathbb{H}^{m_{\text{rows}} \times n}$, and $\mathbf{b}^{(y)} \in \mathbb{H}^{m_{\text{rows}}}$:

$$
W^{(y)}_{r,:} = \Big[\,\wp_{(M_{\text{pde}}, y)}^{\mathbf{u}}[\Delta_t^2 u_{k_r}](x_{k_r,0}),\;\; \wp_{(M_{\text{pde}}, y)}^{\mathbf{u}}[\Delta_t u_{k_r}](x_{k_r,0}),\;\; \wp_{(M_{\text{pde}}, y)}^{\mathbf{u}}[\partial_{xx} u_{k_r}](x_{k_r,0}),\;\; \wp_{(M_{\text{pde}}, y)}^{\mathbf{u}}[\partial_x u_{k_r}](x_{k_r,0})\,\Big],
$$

$$
P^{(y)}_{r,s} = \wp_{(M_s, y)}^{\mathbf{u}_s}[u_{rn+s}](x_{rn+s,0}), \qquad
b^{(y)}_r = \wp_{(M_{\text{rhs}}, y)}^{\mathbf{u}}[u_{k_r}](x_{k_r+1,0}),
$$

solving $W^{(y)}\boldsymbol{\theta} + P^{(y)}\boldsymbol{\alpha} \approx \mathbf{b}^{(y)}$ under the exact same Mode 1 (real-stacked Ridge-QR) or Mode 2 (complex-adjoint $\chi$ Ridge-QR) solvers:

| Configuration | Group & Vector | Atoms $n$ | Rows $m_{\text{rows}}$ | Solve Mode | System Size | $\text{df}_{\text{res}}$ (Real) | Window ($m_{\text{rows}} n$) |
| :--- | :--- | :---: | :---: | :--- | :---: | :---: | :---: |
| **General `QMPT-PDE`** | $SL(16, \mathbb{R})$, binomial $z$ | $7$ | $9$ | Mode 1: Real PDE + $\mathbb{H}$-Packet | $36 \times 32$ (real) | $4$ | $63$ bars |
| **General `QMPT-PDE` (Full $\mathbb{H}$)** | $SL(16, \mathbb{R})$, binomial $z$ | $7$ | $12$ | Mode 2: Full-$\mathbb{H}$ Dispersive | $24 \times 22$ ($\mathbb{C}$ via $\chi$) | $4$ | $84$ bars |
| **Prime Ratio `QPRT-PDE` (Full)** | $SL(20, \mathbb{R})$, prime $y$ | $9$ | $11$ | Mode 1: Real PDE + $\mathbb{H}$-Packet | $44 \times 40$ (real) | $4$ | $99$ bars |
| **Prime Ratio `QPRT-PDE` (Full $\mathbb{H}$)** | $SL(20, \mathbb{R})$, prime $y$ | $9$ | $14$ | Mode 2: Full-$\mathbb{H}$ Dispersive | $28 \times 26$ ($\mathbb{C}$ via $\chi$) | $4$ | $126$ bars |
| **Prime Ratio `QPRT-PDE` (Compact)** | $SL(20, \mathbb{R})$, prime $y$ | $7$ | $9$ | Mode 1: Real PDE + $\mathbb{H}$-Packet | $36 \times 32$ (real) | $4$ | $63$ bars |

Setting $\boldsymbol{\theta} = \mathbf{0}$ and $M_{\text{rhs}} = \iota_v(J_2)$ recovers the pure `QPRT`, `QMPT`, and `QLCT` packets as exact special cases; restricting $u_k$ to the real close channel $u_{k,0}$ and $\mathbf{u}_s = i$ recovers complex Formulation C of [PDEAndMatrixTransform.md](PDEAndMatrixTransform.md) identically.

---

### Forward Synthesis, Return Inversion, and Continuous Diagnostics ###

At the latest closed session bar $t = m_{\text{rows}} n$, assemble the strictly causal forward rows $\mathbf{w}_{\text{fwd}}^T \in \mathbb{H}^{1 \times 4}$ and $\mathbf{p}_{\text{fwd}}^T \in \mathbb{H}^{1 \times n}$ from bars $\{t - n + 1, \dots, t\}$ and synthesize the predicted quaternion target:

$$
\hat{b}_{\text{fwd}} = \mathbf{w}_{\text{fwd}}^T \boldsymbol{\theta} + \mathbf{p}_{\text{fwd}}^T \boldsymbol{\alpha} \;\approx\; \mathcal{M}_{(M_{\text{rhs}}, v)}^{\mathbf{u}}[u_t](x_{t+1, 0}) \in \mathbb{H}.
$$

- **Goodness-of-Fit Coherence (`r_squared`):**
  $$
  R^2 = 1 - \frac{\|W\boldsymbol{\theta} + P\boldsymbol{\alpha} - \mathbf{b}\|_2^2}{\|\mathbf{b} - \bar{b}\mathbf{1}\|_2^2}, \qquad \bar{b} = \frac{1}{m_{\text{rows}}}\sum_{r=0}^{m_{\text{rows}}-1} b_r \in \mathbb{H}.
  $$

- **One-Step Expected Return Inversion (`predicted_return`, $\hat{r}_{t+1}$):**
  Because $M_{\text{rhs}}$ is chirp-free, the synthesized target depends on the unknown standardized close return $x_{t+1,0}$ solely through the scalar shifted frequency $\omega = \xi_{\text{rhs}} - \frac{x_{t+1,0}}{\beta_{\text{rhs}}}$. Minimizing the 1D quaternion discrepancy

  $$
  \hat{\omega} = \arg\min_{\omega \in \mathbb{R}} \left\|\,c_{\beta_{\text{rhs}}}^{\mathbf{u}} \sum_{d=0}^{3} \phi_{t,d}^{\mathbf{u}}(\omega)\,e_d - \hat{b}_{\text{fwd}}\,\right\|^2
  $$

  (initialized from closed-form Gaussian/NIG inversion on the close channel and refined in 1–2 scalar Gauss–Newton steps; or exact closed form when the RHS target is restricted to $u_{t,0}$) maps directly back to the standardized and raw one-step close-return forecasts:

  $$
  \hat{x}_{t+1, 0} = \beta_{\text{rhs}}\big(\xi_{\text{rhs}} - \hat{\omega}\big), \qquad
  \hat{r}_{t+1} = s_0\,\hat{x}_{t+1, 0}.
  $$

- **Drop-In 6-Field Continuous State & PDE Stability Diagnostics:**
  Every solved bar exports the full diagnostic interface compatible with `tuxedocat` and [portfolio-backtest.py](../toolchain/portfolio-backtest.py):
  - `p` — Trailing close-channel tail probability $p = \int_{-\infty}^{x_{t,0}} u_{t-1,0}(\zeta)\,d\zeta \in [0, 1]$ (gating the binary mask when $R^2 > 0.95$).
  - `r_squared` — Joint quaternion PDE + packet coherence $R^2$.
  - `predicted_return` — Forward-inverted expected close log return $\hat{r}_{t+1}$.
  - `weyl_bias` — Quaternion energy-weighted Weyl bias $\bar{\xi} = \dfrac{\sum_{s=0}^{n-1} \|\alpha_s\|^2 \xi_{(M_s, v)}}{\sum_{s=0}^{n-1} \|\alpha_s\|^2}$.
  - `spectral_centroid` — Energy-weighted canonical frequency centroid $\bar{\nu} = \dfrac{\sum_{s=0}^{n-1} \|\alpha_s\|^2 |\nu_s|}{\sum_{s=0}^{n-1} \|\alpha_s\|^2}$.
  - `coeff_drift` — Relative state-vector drift $d_{\mathbf{c}} = \dfrac{\|\mathbf{c}_t - \mathbf{c}_{t-1}\|_2}{\|\mathbf{c}_{t-1}\|_2}$ across $\mathbf{c}_t = (\boldsymbol{\theta}_t, \boldsymbol{\alpha}_t)$.
  - **PDE Regime Indicators:** Damping stability $\operatorname{Sc}(B) \le 0$, forward diffusion $\operatorname{Sc}(C) > 0$, and PDE-to-packet energy share $\eta_{\text{pde}} = \dfrac{\|W\boldsymbol{\theta}\|_2^2}{\|W\boldsymbol{\theta}\|_2^2 + \|P\boldsymbol{\alpha}\|_2^2} \in [0, 1]$.
