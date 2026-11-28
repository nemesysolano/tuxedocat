#ifdef __TEST_MAIN__
#include "cli/CLI_FUNCTION.h"
#include "filter/GeneralFractionalPacket.h"
#include "filter/MatrixProductPacket.h"
#include <cassert>
#include <cmath>
#include <complex>
#include <iostream>
#include <numbers>
#include <vector>

int main(int argc, char* argv[]) {
    (void)argc;
    (void)argv;

    using namespace filter;

    // 1. Verify degree-16 binomial vector Z (m = 16) and SL(16, R) unimodularity + guardrails across all 7 dictionary matrices
    static_assert(MATRIX_PRODUCT_DIM == 16);
    assert(MATRIX_PRODUCT_Z.size() == 16);
    assert(std::abs(MATRIX_PRODUCT_Z0 - 1.0) < 1e-15);
    assert(std::abs(MATRIX_PRODUCT_Z[0] - 1.0) < 1e-15);
    assert(std::abs(MATRIX_PRODUCT_Z[1] - 0.46875) < 1e-15);
    assert(std::abs(MATRIX_PRODUCT_Z[2] - 0.13671875) < 1e-15);
    assert(std::abs(MATRIX_PRODUCT_Z[15] - std::pow(0.0625, 16)) < 1e-34);

    for (size_t j = 0; j < static_cast<size_t>(MATRIX_PRODUCT_MATRICES_COUNT); ++j) {
        assert(std::abs(mpt_det(MATRIX_PRODUCT_MATRICES[j]) - 1.0) < 1e-12);
        assert(mpt_leading_minor2(MATRIX_PRODUCT_MATRICES[j]) >= MATRIX_PRODUCT_MIN_MINOR2);
        assert(mpt_passes_guardrails(MATRIX_PRODUCT_MATRICES[j]));
        const CanonicalSL2Block L = MATRIX_PRODUCT_CANONICAL_BLOCKS[j];
        assert(std::abs((L.alpha * L.delta - L.beta * L.gamma) - 1.0) < 1e-13);
        assert(std::abs(MATRIX_PRODUCT_OMEGAS[j]) >= MATRIX_PRODUCT_OMEGA_MIN);
        assert(std::abs(MATRIX_PRODUCT_OMEGAS[j]) <= MATRIX_PRODUCT_OMEGA_MAX);
        assert(std::abs(MATRIX_PRODUCT_WEYL_SHIFTS[j]) >= MATRIX_PRODUCT_MIN_WEYL_SHIFT);
        const double expected_sign = (j % 2 == 0) ? 1.0 : -1.0;
        assert(MATRIX_PRODUCT_OMEGAS[j] * expected_sign > 0.0);
        if (j > 0) {
            assert((std::abs(MATRIX_PRODUCT_OMEGAS[j]) - std::abs(MATRIX_PRODUCT_OMEGAS[j - 1])) >= MATRIX_PRODUCT_MIN_OMEGA_GAP);
        }
    }

    // 2. Verify Guardrail 1 explicitly rejects a pure skew-symmetric 90-degree block rotation in SO(16)
    Matrix16x16 skew_rot{};
    for (size_t b = 0; b < MATRIX_PRODUCT_DIM; b += 2) {
        skew_rot.m[b][b + 1] =  1.0;
        skew_rot.m[b + 1][b] = -1.0;
    }
    assert(std::abs(mpt_det(skew_rot) - 1.0) < 1e-15);
    assert(std::abs(mpt_quadratic_form(skew_rot, MATRIX_PRODUCT_Z)) < 1e-15);
    assert(!mpt_passes_skew_guardrail(skew_rot, MATRIX_PRODUCT_Z));
    assert(!mpt_passes_guardrails(skew_rot));

    // 3. Prove LCT \subset MPT: verify mpt_embed_lct into SL(16, R) reproduces EVERY GeneralFractionalPacket LCT matrix identically
    const double test_x = 0.42;
    const double test_mu = -0.11;
    const double test_sigma = 0.85;
    const double test_alpha = 2.30;
    const double test_beta = -0.45;

    for (size_t j = 0; j < static_cast<size_t>(GENERAL_MATRICES_COUNT); ++j) {
        const auto & L2 = GENERAL_LST_MATRICES[j];
        const Matrix16x16 M_emb = mpt_embed_lct(L2.a, L2.b, L2.c, L2.d);
        assert(std::abs(mpt_det(M_emb) - 1.0) < 1e-12);
        assert(std::abs(mpt_leading_minor2(M_emb) - 1.0) < 1e-12);
        assert(std::abs(mpt_weyl_shift(M_emb)) < 1e-14);

        const std::complex<double> g_mpt = gaussian_mpt(M_emb, MATRIX_PRODUCT_Z, MATRIX_PRODUCT_Z0, test_x, test_mu, test_sigma);
        const std::complex<double> g_lct = gaussian_lct(L2, test_x, test_mu, test_sigma);
        assert(std::abs(g_mpt - g_lct) < 1e-14);

        const std::complex<double> h_mpt = hyperbolic_mpt(M_emb, MATRIX_PRODUCT_Z, MATRIX_PRODUCT_Z0, test_x, test_mu, test_sigma, test_alpha, test_beta);
        const std::complex<double> h_lct = hyperbolic_lct(L2, test_x, test_mu, test_sigma, test_alpha, test_beta);
        assert(std::abs(h_mpt - h_lct) < 1e-14);
    }

    // 4. Verify LCT \subset MPT across Fractional Fourier SO(2), Classical Fourier (a = d = 0), and Singular Branch (b = 0)
    const double theta = 0.37 * std::numbers::pi;
    const data::LSTSpaceTuple frft_mat{std::cos(theta), std::sin(theta), -std::sin(theta), std::cos(theta)};
    const data::LSTSpaceTuple fourier_mat{0.0, -1.0, 1.0, 0.0};
    const data::LSTSpaceTuple singular_mat{1.25, 0.0, -0.60, 0.80};

    for (const auto & special_L : {frft_mat, fourier_mat, singular_mat}) {
        const Matrix16x16 M_sp = mpt_embed_lct(special_L.a, special_L.b, special_L.c, special_L.d);
        assert(std::abs(mpt_det(M_sp) - 1.0) < 1e-12);
        assert(std::abs(mpt_weyl_shift(M_sp)) < 1e-14);

        const std::complex<double> g_mpt = gaussian_mpt(M_sp, MATRIX_PRODUCT_Z, MATRIX_PRODUCT_Z0, test_x, test_mu, test_sigma);
        const std::complex<double> g_lct = gaussian_lct(special_L, test_x, test_mu, test_sigma);
        assert(std::abs(g_mpt - g_lct) < 1e-14);

        const std::complex<double> h_mpt = hyperbolic_mpt(M_sp, MATRIX_PRODUCT_Z, MATRIX_PRODUCT_Z0, test_x, test_mu, test_sigma, test_alpha, test_beta);
        const std::complex<double> h_lct = hyperbolic_lct(special_L, test_x, test_mu, test_sigma, test_alpha, test_beta);
        assert(std::abs(h_mpt - h_lct) < 1e-14);
    }

    // 5. Prove strict proper inclusion (LCT \subsetneq MPT): when \xi_M != 0, |\mathcal{M}[N(0, \sigma^2)](t)| peaks at t_* = \beta_M \xi_M != 0
    const CanonicalSL2Block L0 = MATRIX_PRODUCT_CANONICAL_BLOCKS[0];
    const double xi0 = MATRIX_PRODUCT_WEYL_SHIFTS[0];
    const double t_peak = L0.beta * xi0;
    assert(std::abs(t_peak) > 0.1);
    const double mag_at_peak = std::abs(gaussian_mpt(0, t_peak, 0.0, test_sigma));
    const double mag_at_zero = std::abs(gaussian_mpt(0, 0.0, 0.0, test_sigma));
    assert(mag_at_peak > mag_at_zero + 1e-3);

    // 6. Verify CLI factory wiring
    assert(cli::filter_factory("gaussian-matrix-product") != nullptr);
    assert(cli::filter_factory("hyperbolic-matrix-product") != nullptr);

    std::cout << "All generalized 16x16 MatrixProductPacket (LCT \\subsetneq MPT) unit tests passed.\n";
    return 0;
}
#endif
