#ifdef __TEST_MAIN__
#include "cli/CLI_FUNCTION.h"
#include "filter/MatrixProductPacket.h"
#include <cassert>
#include <cmath>
#include <complex>
#include <iostream>
#include <vector>

int main(int argc, char* argv[]) {
    (void)argc;
    (void)argv;

    using namespace filter;

    // 1. Verify degree-12 binomial vector Z (m = 12) and SL(12, R) unimodularity + guardrails across all 7 matrices
    static_assert(MATRIX_PRODUCT_DIM == 12);
    assert(MATRIX_PRODUCT_Z.size() == 12);
    assert(std::abs(MATRIX_PRODUCT_Z0 - 1.0) < 1e-15);
    assert(std::abs(MATRIX_PRODUCT_Z[0] - 0.75) < 1e-15);
    assert(std::abs(MATRIX_PRODUCT_Z[1] - 0.2578125) < 1e-15);
    assert(std::abs(MATRIX_PRODUCT_Z[11] - std::pow(0.0625, 12)) < 1e-28);

    for (size_t j = 0; j < static_cast<size_t>(MATRIX_PRODUCT_MATRICES_COUNT); ++j) {
        assert(std::abs(mpt_det(MATRIX_PRODUCT_MATRICES[j]) - 1.0) < 1e-12);
        assert(mpt_passes_guardrails(MATRIX_PRODUCT_MATRICES[j]));
        assert(std::abs(MATRIX_PRODUCT_OMEGAS[j]) >= MATRIX_PRODUCT_OMEGA_MIN);
        assert(std::abs(MATRIX_PRODUCT_OMEGAS[j]) <= MATRIX_PRODUCT_OMEGA_MAX);
        const double expected_sign = (j % 2 == 0) ? 1.0 : -1.0;
        assert(MATRIX_PRODUCT_OMEGAS[j] * expected_sign > 0.0);
        if (j > 0) {
            assert((std::abs(MATRIX_PRODUCT_OMEGAS[j]) - std::abs(MATRIX_PRODUCT_OMEGAS[j - 1])) >= MATRIX_PRODUCT_MIN_OMEGA_GAP);
        }
    }

    // 2. Verify Guardrail 1 explicitly rejects a pure skew-symmetric 90-degree block rotation in SO(12)
    Matrix12x12 skew_rot{};
    for (size_t b = 0; b < MATRIX_PRODUCT_DIM; b += 2) {
        skew_rot.m[b][b + 1] =  1.0;
        skew_rot.m[b + 1][b] = -1.0;
    }
    assert(std::abs(mpt_det(skew_rot) - 1.0) < 1e-15);
    assert(std::abs(mpt_quadratic_form(skew_rot, MATRIX_PRODUCT_Z)) < 1e-15);
    assert(!mpt_passes_skew_guardrail(skew_rot, MATRIX_PRODUCT_Z));
    assert(!mpt_passes_guardrails(skew_rot));

    // 3. Verify exact reduction to classical Fourier transform when omega = z^T M z / z_0 = 1.0
    std::array<double, MATRIX_PRODUCT_DIM> unit_z{};
    unit_z[0] = 1.0;
    const Matrix12x12 identity_12 = mpt_identity();
    const std::complex<double> g_mpt = gaussian_mpt(identity_12, unit_z, 1.0, 0.35, -0.08, 0.90);
    const std::complex<double> g_ft  = gaussian_fourier(0.35, -0.08, 0.90);
    assert(std::abs(g_mpt - g_ft) < 1e-14);

    const std::complex<double> h_mpt = hyperbolic_mpt(identity_12, unit_z, 1.0, 0.35, -0.08, 0.90, 2.20, -0.45);
    const std::complex<double> h_ft  = hyperbolic_fourier(0.35, -0.08, 0.90, 2.20, -0.45);
    assert(std::abs(h_mpt - h_ft) < 1e-14);

    // 4. Verify CLI factory wiring
    assert(cli::filter_factory("gaussian-matrix-product") != nullptr);
    assert(cli::filter_factory("hyperbolic-matrix-product") != nullptr);

    std::cout << "All 12x12 MatrixProductPacket unit tests passed.\n";
    return 0;
}
#endif
