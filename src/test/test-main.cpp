#ifdef __TEST_MAIN__
#include "cli/CLI_FUNCTION.h"
#include "filter/GeneralFractionalPacket.h"
#include "filter/MatrixProductPacket.h"
#include "filter/PrimeRatioTransform.h"
#include "filter/PDEAndMatrixTransform.h"
#include "filter/QuaternionTransform.h"
#include "signal/Generator.h"
#include "stats/distributions.h"
#include <boost/math/special_functions/bessel.hpp>
#include <array>
#include <cassert>
#include <chrono>
#include <cmath>
#include <complex>
#include <iostream>
#include <numbers>
#include <vector>

int main(int argc, char* argv[]) {
    (void)argc;
    (void)argv;

    using namespace filter;

    // 1. Verify degree-16 binomial vector Z (m = 16), Rayleigh basepoint \xi_{I_16} == 0, and SL(16, R) guardrails
    static_assert(MATRIX_PRODUCT_DIM == 16);
    assert(MATRIX_PRODUCT_Z.size() == 16);
    assert(std::abs(MATRIX_PRODUCT_Z0 - 1.0) < 1e-15);
    assert(std::abs(MATRIX_PRODUCT_Z[0] - 1.0) < 1e-15);
    assert(std::abs(MATRIX_PRODUCT_Z[1] - 0.46875) < 1e-15);
    assert(std::abs(MATRIX_PRODUCT_Z[2] - 0.13671875) < 1e-15);
    assert(std::abs(MATRIX_PRODUCT_Z[15] - std::pow(0.0625, 16)) < 1e-34);
    assert(MATRIX_PRODUCT_Z_NORM_SQ > 1.2392 && MATRIX_PRODUCT_Z_NORM_SQ < 1.2393);

    const Matrix16x16 I16 = mpt_identity();
    assert(std::abs(mpt_rayleigh_quotient(I16) - 1.0) < 1e-15);
    assert(std::abs(mpt_weyl_shift(I16)) < 1e-15);

    // Verify scale invariance z -> \lambda z of Rayleigh-normalized \xi_M
    std::array<double, MATRIX_PRODUCT_DIM> scaled_z{};
    for (size_t i = 0; i < MATRIX_PRODUCT_DIM; ++i) {
        scaled_z[i] = 17.5 * MATRIX_PRODUCT_Z[i];
    }
    for (size_t j = 0; j < static_cast<size_t>(MATRIX_PRODUCT_MATRICES_COUNT); ++j) {
        assert(std::abs(mpt_det(MATRIX_PRODUCT_MATRICES[j]) - 1.0) < 1e-12);
        assert(mpt_leading_minor2(MATRIX_PRODUCT_MATRICES[j]) >= MATRIX_PRODUCT_MIN_MINOR2);
        assert(mpt_passes_guardrails(MATRIX_PRODUCT_MATRICES[j]));
        assert(std::abs(mpt_weyl_shift(MATRIX_PRODUCT_MATRICES[j], scaled_z) - MATRIX_PRODUCT_WEYL_SHIFTS[j]) < 1e-14);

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

    // 3. Verify basepoint preservation \iota(I_2) == I_16 and exact LCT \subset MPT across all GENERAL_LST_MATRICES
    const Matrix16x16 emb_id = mpt_embed_lct(1.0, 0.0, 0.0, 1.0);
    for (size_t r = 0; r < MATRIX_PRODUCT_DIM; ++r) {
        for (size_t c = 0; c < MATRIX_PRODUCT_DIM; ++c) {
            assert(std::abs(emb_id.m[r][c] - I16.m[r][c]) < 1e-15);
        }
    }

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

        const std::complex<double> g_mpt = gaussian_mpt(M_emb, MATRIX_PRODUCT_Z, test_x, test_mu, test_sigma);
        const std::complex<double> g_lct = gaussian_lct(L2, test_x, test_mu, test_sigma);
        assert(std::abs(g_mpt - g_lct) < 1e-14);

        const std::complex<double> h_mpt = hyperbolic_mpt(M_emb, MATRIX_PRODUCT_Z, test_x, test_mu, test_sigma, test_alpha, test_beta);
        const std::complex<double> h_lct = hyperbolic_lct(L2, test_x, test_mu, test_sigma, test_alpha, test_beta);
        assert(std::abs(h_mpt - h_lct) < 1e-14);
    }

    // 4. Verify LCT \subset MPT across Fractional Fourier SO(2), Classical Fourier (a = d = 0), Singular Branch (b = 0),
    //    AND 20D Prime-Ratio Vector y (PrimeRatioTransform.md) under Rayleigh normalization!
    constexpr std::array<double, 24> primes24 = {2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71, 73, 79, 83, 89};
    std::array<double, PRIME_RATIO_DIM> prime_ratio_y{};
    for (size_t i = 1; i <= PRIME_RATIO_DIM; ++i) {
        prime_ratio_y[i - 1] = static_cast<double>(mpt_binom(PRIME_RATIO_DIM, i))
                             * std::pow(primes24[i] / primes24[i + 1], static_cast<int>(i))
                             * std::pow(primes24[i + 2] / primes24[i + 3], static_cast<int>(PRIME_RATIO_DIM - i));
    }

    const double theta = 0.37 * std::numbers::pi;
    const data::LSTSpaceTuple frft_mat{std::cos(theta), std::sin(theta), -std::sin(theta), std::cos(theta)};
    const data::LSTSpaceTuple fourier_mat{0.0, -1.0, 1.0, 0.0};
    const data::LSTSpaceTuple singular_mat{1.25, 0.0, -0.60, 0.80};

    for (const auto & special_L : {frft_mat, fourier_mat, singular_mat}) {
        const Matrix16x16 M_sp = mpt_embed_lct(special_L.a, special_L.b, special_L.c, special_L.d);
        assert(std::abs(mpt_det(M_sp) - 1.0) < 1e-12);
        assert(std::abs(mpt_weyl_shift(M_sp)) < 1e-14);
        assert(std::abs(gaussian_mpt(M_sp, MATRIX_PRODUCT_Z, test_x, test_mu, test_sigma) - gaussian_lct(special_L, test_x, test_mu, test_sigma)) < 1e-14);
        assert(std::abs(hyperbolic_mpt(M_sp, MATRIX_PRODUCT_Z, test_x, test_mu, test_sigma, test_alpha, test_beta) - hyperbolic_lct(special_L, test_x, test_mu, test_sigma, test_alpha, test_beta)) < 1e-14);

        const Matrix20x20 M_prime = prt_embed_lct(special_L.a, special_L.b, special_L.c, special_L.d);
        assert(std::abs(prt_det(M_prime) - 1.0) < 1e-12);
        assert(std::abs(prt_weyl_shift(M_prime)) < 1e-14);
        assert(std::abs(gaussian_prt(M_prime, PRIME_RATIO_Y, test_x, test_mu, test_sigma) - gaussian_lct(special_L, test_x, test_mu, test_sigma)) < 1e-14);
        assert(std::abs(hyperbolic_prt(M_prime, PRIME_RATIO_Y, test_x, test_mu, test_sigma, test_alpha, test_beta) - hyperbolic_lct(special_L, test_x, test_mu, test_sigma, test_alpha, test_beta)) < 1e-14);
    }

    // 5. Prove strict proper inclusion (LCT \subsetneq MPT): when \xi_M != 0, |\mathcal{M}[N(0, \sigma^2)](t)| peaks at t_* = \beta_M \xi_M != 0
    const CanonicalSL2Block L0 = MATRIX_PRODUCT_CANONICAL_BLOCKS[0];
    const double xi0 = MATRIX_PRODUCT_WEYL_SHIFTS[0];
    const double t_peak = L0.beta * xi0;
    assert(std::abs(t_peak) > 0.1);
    const double mag_at_peak = std::abs(gaussian_mpt(0, t_peak, 0.0, test_sigma));
    const double mag_at_zero = std::abs(gaussian_mpt(0, 0.0, 0.0, test_sigma));
    assert(mag_at_peak > mag_at_zero + 1e-3);

    // 6. Verify 20x20 PrimeRatioTransform (11x9 system) compile-time primes, twin-prime vector y, SL(20, R) guardrails, and LCT \subsetneq PRT
    static_assert(PRIME_RATIO_DIM == 20);
    static_assert(PRIME_RATIO_SEQUENCE_LEN == 24);
    static_assert(PRIME_RATIO_MATRICES_COUNT == 9);
    static_assert(PRIME_RATIO_SYS_COLUMNS == 9);
    static_assert(PRIME_RATIO_SYS_ROWS == 11);
    for (size_t k = 0; k < 24; ++k) {
        assert(static_cast<double>(PRIME_RATIO_PRIMES[k]) == primes24[k]);
    }
    assert(std::abs(PRIME_RATIO_Y0 - std::pow(5.0 / 7.0, 20)) < 1e-15);
    for (size_t i = 0; i < PRIME_RATIO_DIM; ++i) {
        assert(std::abs(PRIME_RATIO_Y[i] - prime_ratio_y[i]) <= 1e-12 * prime_ratio_y[i]);
    }
    assert(PRIME_RATIO_Y[8] > 29794.0 && PRIME_RATIO_Y[8] < 29794.1);
    assert(PRIME_RATIO_Y[11] > 27203.6 && PRIME_RATIO_Y[11] < 27203.7);
    assert(PRIME_RATIO_Y_NORM > 53486.2 && PRIME_RATIO_Y_NORM < 53486.3);

    const Matrix20x20 I20 = prt_identity();
    assert(std::abs(prt_rayleigh_quotient(I20) - 1.0) < 1e-15);
    assert(std::abs(prt_weyl_shift(I20)) < 1e-15);

    Matrix20x20 skew_rot20{};
    for (size_t b = 0; b < PRIME_RATIO_DIM; b += 2) {
        skew_rot20.m[b][b + 1] =  1.0;
        skew_rot20.m[b + 1][b] = -1.0;
    }
    assert(std::abs(prt_det(skew_rot20) - 1.0) < 1e-15);
    assert(!prt_passes_skew_guardrail(skew_rot20, PRIME_RATIO_Y));
    assert(!prt_passes_guardrails(skew_rot20));

    const Matrix20x20 prt_emb_id = prt_embed_lct(1.0, 0.0, 0.0, 1.0);
    for (size_t r = 0; r < PRIME_RATIO_DIM; ++r) {
        for (size_t c = 0; c < PRIME_RATIO_DIM; ++c) {
            assert(std::abs(prt_emb_id.m[r][c] - I20.m[r][c]) < 1e-15);
        }
    }

    std::array<double, PRIME_RATIO_DIM> scaled_y{};
    for (size_t i = 0; i < PRIME_RATIO_DIM; ++i) {
        scaled_y[i] = 23.5 * PRIME_RATIO_Y[i];
    }
    for (size_t j = 0; j < static_cast<size_t>(PRIME_RATIO_MATRICES_COUNT); ++j) {
        assert(std::abs(prt_det(PRIME_RATIO_MATRICES[j]) - 1.0) < 1e-12);
        assert(prt_leading_minor2(PRIME_RATIO_MATRICES[j]) >= PRIME_RATIO_MIN_MINOR2);
        assert(prt_passes_guardrails(PRIME_RATIO_MATRICES[j]));
        assert(std::abs(prt_weyl_shift(PRIME_RATIO_MATRICES[j], scaled_y) - PRIME_RATIO_WEYL_SHIFTS[j]) < 1e-14);

        const CanonicalSL2Block L = PRIME_RATIO_CANONICAL_BLOCKS[j];
        assert(std::abs((L.alpha * L.delta - L.beta * L.gamma) - 1.0) < 1e-13);
        assert(std::abs(PRIME_RATIO_OMEGAS[j]) >= PRIME_RATIO_OMEGA_MIN);
        assert(std::abs(PRIME_RATIO_OMEGAS[j]) <= PRIME_RATIO_OMEGA_MAX);
        assert(std::abs(PRIME_RATIO_WEYL_SHIFTS[j]) >= PRIME_RATIO_MIN_WEYL_SHIFT);
        const double expected_sign = (j % 2 == 0) ? 1.0 : -1.0;
        assert(PRIME_RATIO_OMEGAS[j] * expected_sign > 0.0);
        if (j > 0) {
            assert((std::abs(PRIME_RATIO_OMEGAS[j]) - std::abs(PRIME_RATIO_OMEGAS[j - 1])) >= PRIME_RATIO_MIN_OMEGA_GAP);
        }
    }

    for (size_t j = 0; j < static_cast<size_t>(GENERAL_MATRICES_COUNT); ++j) {
        const auto & L2 = GENERAL_LST_MATRICES[j];
        const Matrix20x20 M_prt = prt_embed_lct(L2.a, L2.b, L2.c, L2.d);
        assert(std::abs(prt_det(M_prt) - 1.0) < 1e-12);
        assert(std::abs(prt_weyl_shift(M_prt)) < 1e-14);
        assert(std::abs(gaussian_prt(M_prt, PRIME_RATIO_Y, test_x, test_mu, test_sigma) - gaussian_lct(L2, test_x, test_mu, test_sigma)) < 1e-14);
        assert(std::abs(hyperbolic_prt(M_prt, PRIME_RATIO_Y, test_x, test_mu, test_sigma, test_alpha, test_beta) - hyperbolic_lct(L2, test_x, test_mu, test_sigma, test_alpha, test_beta)) < 1e-14);
    }

    const CanonicalSL2Block L0_prt = PRIME_RATIO_CANONICAL_BLOCKS[0];
    const double xi0_prt = PRIME_RATIO_WEYL_SHIFTS[0];
    const double t_peak_prt = L0_prt.beta * xi0_prt;
    assert(std::abs(t_peak_prt) > 0.1);
    assert(std::abs(gaussian_prt(0, t_peak_prt, 0.0, test_sigma)) > std::abs(gaussian_prt(0, 0.0, 0.0, test_sigma)) + 1e-3);

    // 7. Verify Bessel-free Gauss-Hermite NIG CDF & Fourier return inversion accuracy
    {
        const double nig_mu = 0.002;
        const double nig_sig = 0.025;
        const double nig_alpha = 65.0;
        const double nig_beta = -12.0;
        const double nig_gamma = std::sqrt(nig_alpha * nig_alpha - nig_beta * nig_beta);
        const double inv_sqrt_2pi = 1.0 / std::sqrt(2.0 * std::numbers::pi);
        const double bessel_val = boost::math::cyl_bessel_k(-0.5, nig_sig * nig_gamma);
        const double norm_c = std::pow(nig_gamma, -0.5) * inv_sqrt_2pi / (std::pow(nig_alpha, -1.0) * std::pow(nig_sig, -0.5) * bessel_val);
        const double cdf_gh_lower = nig_cdf_gh(nig_mu - 6.0 * nig_sig, nig_mu, nig_sig, nig_alpha, nig_beta);
        assert(std::abs(nig_cdf_gh(0.002, nig_mu, nig_sig, nig_alpha, nig_beta) - 0.5879197298) < 1e-8);
        for (double x_eval : {-0.05, -0.01, 0.002, 0.02, 0.06}) {
            const double cdf_gh = nig_cdf_gh(x_eval, nig_mu, nig_sig, nig_alpha, nig_beta);
            const double cdf_ref = distributions::hypebolic::cdf(x_eval, nig_sig, nig_mu, nig_alpha, nig_beta, norm_c);
            assert(std::isfinite(cdf_gh) && std::isfinite(cdf_ref));
            assert(std::abs((cdf_gh - cdf_gh_lower) - cdf_ref) < 1e-8);
        }

        // Exact Fourier inversion recovery for Gaussian and Hyperbolic targets
        const double s_test = 0.02;
        const double u_true = 1.15;
        const auto target_g = gaussian_fourier(u_true, 0.25, 0.85);
        const double rec_g = invert_gaussian_fourier_return(target_g, 0.25, 0.85, s_test);
        assert(std::abs(rec_g - s_test * u_true) < 1e-3 * s_test);

        const auto target_h = hyperbolic_fourier(u_true, 0.25, 0.85, 2.30, -0.45);
        const double rec_h = invert_hyperbolic_fourier_return(target_h, 0.25, 0.85, 2.30, -0.45, s_test);
        assert(std::abs(rec_h - s_test * u_true) < 1e-3 * s_test);

        // Out-of-phase target (Re(y) <= 0) must decay cleanly to 0.0
        assert(invert_gaussian_fourier_return(std::complex<double>(-0.25, 0.05), 0.25, 0.85, s_test) == 0.0);
    }

    // 8. End-to-end synthetic stream check across all 6 transform filters:
    //    verify strict warmup/R^2<=0.95 masking to IDLE AND continuous diagnostics emission
    std::vector<events::Signal> synth_signals;
    synth_signals.reserve(400);
    for (int k = 0; k < 400; ++k) {
        const double base_r = 0.01 * std::sin(0.17 * k) + ((k % 19 == 0) ? 0.065 : ((k % 23 == 0) ? -0.060 : 0.0));
        const double mu_k = 0.001 * std::cos(0.05 * k);
        const double sig_k = 0.018 + 0.003 * std::abs(std::sin(0.09 * k));
        const auto ts = std::chrono::sys_seconds{std::chrono::seconds{1700000000LL + 86400LL * k}};
        synth_signals.emplace_back(
            ts, "TEST", data::SignalDirection::LONG, data::SignalReason::CONTINUATION,
            mu_k, sig_k, base_r, 20, 0.99, 95.0, 110.0, -0.05, 0.10, 5, 100.0, 5.0, 0.001
        );
    }

    auto verify_filter_stream = [&](Filter & flt, bool expect_nonzero_weyl) {
        const auto out = flt.process_signals(synth_signals);
        assert(out.size() == synth_signals.size());
        // Warmup bars (< 360) must be strictly masked to IDLE
        for (size_t k = 0; k < 360; ++k) {
            assert(out[k].direction() == data::SignalDirection::IDLE);
        }
        size_t solved_count = 0;
        bool saw_nonzero_weyl = false;
        bool saw_nonzero_drift = false;
        for (size_t k = 360; k < out.size(); ++k) {
            const auto & s = out[k];
            assert(std::isfinite(s.p()) && std::isfinite(s.r_squared()) && std::isfinite(s.predicted_return()));
            assert(std::isfinite(s.weyl_bias()) && std::isfinite(s.spectral_centroid()) && std::isfinite(s.coeff_drift()));
            if (s.spectral_centroid() > 0.0) {
                ++solved_count;
            }
            if (std::abs(s.weyl_bias()) > 1e-9) {
                saw_nonzero_weyl = true;
            }
            if (s.coeff_drift() > 1e-9) {
                saw_nonzero_drift = true;
            }
            // Any bar with R^2 <= R2_THRESHOLD or p <= MAX_P (for LONG) must be strictly IDLE
            if (s.r_squared() <= R2_THRESHOLD || s.p() <= MAX_P) {
                assert(s.direction() == data::SignalDirection::IDLE);
            }
        }
        assert(solved_count > 20);
        assert(saw_nonzero_drift);
        if (expect_nonzero_weyl) {
            assert(saw_nonzero_weyl);
        } else {
            assert(!saw_nonzero_weyl);
        }
    };

    GaussianGeneralFractionalPacket g_gen_filter;
    HyperbolicGeneralFractionalPacket h_gen_filter;
    GaussianMatrixProductPacket g_mpt_filter;
    HyperbolicMatrixProductPacket h_mpt_filter;
    GaussianPrimeRatioTransform g_prt_filter;
    HyperbolicPrimeRatioTransform h_prt_filter;
    verify_filter_stream(g_gen_filter, false);
    verify_filter_stream(h_gen_filter, false);
    verify_filter_stream(g_mpt_filter, true);
    verify_filter_stream(h_mpt_filter, true);
    verify_filter_stream(g_prt_filter, true);
    verify_filter_stream(h_prt_filter, true);

    // 9. Verify Formulation C (PDEAndMatrixTransform):
    //    - Unimodular chirp-free targets (MPT & PRT) with exact Weyl shifts
    //    - Exact M-domain spatial derivative intertwining identity (chirp-free, general symplectic, and singular I_m)
    //    - Chirp-free target return inversion (Gaussian & Hyperbolic NIG)
    //    - End-to-end synthetic stream across General MPT-PDE & Prime Ratio PRT-PDE (Mixed Real-PDE, Full-Complex, and Compact n=7)
    {
        // 9a. Shifted chirp-free targets in SL(16, R) and SL(20, R)
        const Matrix16x16 M_cf_mpt = pde_make_chirp_free_target_mpt(1.25, -0.35);
        assert(std::abs(mpt_det(M_cf_mpt) - 1.0) < 1e-12);
        const CanonicalSL2Block L_cf_mpt = mpt_canonical_sl2(M_cf_mpt);
        assert(std::abs(L_cf_mpt.alpha) < 1e-14 && std::abs(L_cf_mpt.delta) < 1e-14);
        assert(std::abs(L_cf_mpt.beta - 1.25) < 1e-13);
        assert(std::abs(mpt_weyl_shift(M_cf_mpt) - (-0.35)) < 1e-13);

        const auto g_cf_mpt = gaussian_chirp_free_target(1.25, -0.35, mpt_c_lct(1.25), test_x, test_mu, test_sigma);
        assert(std::abs(g_cf_mpt - gaussian_mpt(M_cf_mpt, MATRIX_PRODUCT_Z, test_x, test_mu, test_sigma)) < 1e-13);
        const auto h_cf_mpt = hyperbolic_chirp_free_target(1.25, -0.35, mpt_c_lct(1.25), test_x, test_mu, test_sigma, test_alpha, test_beta);
        assert(std::abs(h_cf_mpt - hyperbolic_mpt(M_cf_mpt, MATRIX_PRODUCT_Z, test_x, test_mu, test_sigma, test_alpha, test_beta)) < 1e-13);

        const Matrix20x20 M_cf_prt = pde_make_chirp_free_target_prt(0.80, 0.45);
        assert(std::abs(prt_det(M_cf_prt) - 1.0) < 1e-12);
        const CanonicalSL2Block L_cf_prt = prt_canonical_sl2(M_cf_prt);
        assert(std::abs(L_cf_prt.alpha) < 1e-14 && std::abs(L_cf_prt.delta) < 1e-14);
        assert(std::abs(L_cf_prt.beta - 0.80) < 1e-13);
        assert(std::abs(prt_weyl_shift(M_cf_prt) - 0.45) < 1e-13);

        const auto g_cf_prt = gaussian_chirp_free_target(0.80, 0.45, mpt_c_lct(0.80), test_x, test_mu, test_sigma);
        assert(std::abs(g_cf_prt - gaussian_prt(M_cf_prt, PRIME_RATIO_Y, test_x, test_mu, test_sigma)) < 1e-13);
        const auto h_cf_prt = hyperbolic_chirp_free_target(0.80, 0.45, mpt_c_lct(0.80), test_x, test_mu, test_sigma, test_alpha, test_beta);
        assert(std::abs(h_cf_prt - hyperbolic_prt(M_cf_prt, PRIME_RATIO_Y, test_x, test_mu, test_sigma, test_alpha, test_beta)) < 1e-13);

        // 9b. Verify exact M-domain spatial derivative intertwining identity \Lambda_0 = \alpha_0 \partial_t - i\gamma_0 t - i\xi_0
        const double h_fd = 1e-5;
        auto check_intertwining = [&](const CanonicalSL2Block & L_anc, double xi_anc) {
            const auto c_anc = mpt_c_lct(L_anc.beta);
            const auto g0 = gaussian_m_transform_and_derivs(L_anc, xi_anc, c_anc, test_x, test_mu, test_sigma);
            const auto gp = gaussian_m_transform_and_derivs(L_anc, xi_anc, c_anc, test_x + h_fd, test_mu, test_sigma);
            const auto gm = gaussian_m_transform_and_derivs(L_anc, xi_anc, c_anc, test_x - h_fd, test_mu, test_sigma);
            const std::complex<double> dval_dt = (gp.val - gm.val) / (2.0 * h_fd);
            const std::complex<double> ddx_dt  = (gp.dx  - gm.dx)  / (2.0 * h_fd);
            const std::complex<double> op_mul(0.0, -(L_anc.gamma * test_x + xi_anc));
            const std::complex<double> g_dx_ref  = L_anc.alpha * dval_dt + op_mul * g0.val;
            const std::complex<double> g_dxx_ref = L_anc.alpha * ddx_dt  + op_mul * g0.dx;
            assert(std::abs(g0.dx - g_dx_ref) < 1e-7);
            assert(std::abs(g0.dxx - g_dxx_ref) < 1e-6);

            const auto h0 = hyperbolic_m_transform_and_derivs(L_anc, xi_anc, c_anc, test_x, test_mu, test_sigma, test_alpha, test_beta);
            const auto hp = hyperbolic_m_transform_and_derivs(L_anc, xi_anc, c_anc, test_x + h_fd, test_mu, test_sigma, test_alpha, test_beta);
            const auto hm = hyperbolic_m_transform_and_derivs(L_anc, xi_anc, c_anc, test_x - h_fd, test_mu, test_sigma, test_alpha, test_beta);
            const std::complex<double> hdval_dt = (hp.val - hm.val) / (2.0 * h_fd);
            const std::complex<double> hddx_dt  = (hp.dx  - hm.dx)  / (2.0 * h_fd);
            const std::complex<double> h_dx_ref  = L_anc.alpha * hdval_dt + op_mul * h0.val;
            const std::complex<double> h_dxx_ref = L_anc.alpha * hddx_dt  + op_mul * h0.dx;
            assert(std::abs(h0.dx - h_dx_ref) < 1e-7);
            assert(std::abs(h0.dxx - h_dxx_ref) < 1e-6);
        };
        check_intertwining(PDE_PRT_RHS_BLOCK, PDE_PRT_RHS_WEYL_SHIFT);               // Chirp-free anchor (alpha_0 = 0)
        check_intertwining(L_cf_prt, 0.45);                                          // Chirp-free shifted anchor (xi_0 != 0)
        check_intertwining(PRIME_RATIO_CANONICAL_BLOCKS[0], PRIME_RATIO_WEYL_SHIFTS[0]); // General symplectic anchor (alpha_0 != 0)

        // Singular branch M_pde = I_m recovers exact spatial Gaussian PDF and its 1st/2nd derivatives (Formulation A limit)
        const CanonicalSL2Block L_id{1.0, 0.0, 0.0, 1.0};
        const auto g_id = gaussian_m_transform_and_derivs(L_id, 0.0, std::complex<double>(0.0, 0.0), test_x, test_mu, test_sigma);
        const double v_test = test_sigma * test_sigma;
        const double pdf_ref = (1.0 / (std::sqrt(2.0 * std::numbers::pi) * test_sigma))
                             * std::exp(-0.5 * (test_x - test_mu) * (test_x - test_mu) / v_test);
        const double dx_ref = -((test_x - test_mu) / v_test) * pdf_ref;
        const double dxx_ref = (((test_x - test_mu) * (test_x - test_mu)) / (v_test * v_test) - 1.0 / v_test) * pdf_ref;
        assert(std::abs(g_id.val - pdf_ref) < 1e-14);
        assert(std::abs(g_id.dx - dx_ref) < 1e-14);
        assert(std::abs(g_id.dxx - dxx_ref) < 1e-14);

        // 9c. Chirp-free return inversion recovery (both centered and Weyl-shifted targets)
        const double s_test = 0.02;
        const double x_true = 1.15;
        const auto tgt_g0 = gaussian_chirp_free_target(1.0, 0.0, PDE_PRT_RHS_C_PREFACTOR, x_true, 0.25, 0.85);
        assert(std::abs(invert_chirp_free_gaussian_return(tgt_g0, 1.0, 0.0, PDE_PRT_RHS_C_PREFACTOR, 0.25, 0.85, s_test) - s_test * x_true) < 1e-3 * s_test);
        const auto tgt_h0 = hyperbolic_chirp_free_target(1.0, 0.0, PDE_PRT_RHS_C_PREFACTOR, x_true, 0.25, 0.85, 2.30, -0.45);
        assert(std::abs(invert_chirp_free_hyperbolic_return(tgt_h0, 1.0, 0.0, PDE_PRT_RHS_C_PREFACTOR, 0.25, 0.85, 2.30, -0.45, s_test) - s_test * x_true) < 1e-3 * s_test);

        const auto c_sh = mpt_c_lct(0.80);
        const auto tgt_gs = gaussian_chirp_free_target(0.80, 0.45, c_sh, x_true, 0.25, 0.85);
        assert(std::abs(invert_chirp_free_gaussian_return(tgt_gs, 0.80, 0.45, c_sh, 0.25, 0.85, s_test) - s_test * x_true) < 1e-3 * s_test);
        const auto tgt_hs = hyperbolic_chirp_free_target(0.80, 0.45, c_sh, x_true, 0.25, 0.85, 2.30, -0.45);
        assert(std::abs(invert_chirp_free_hyperbolic_return(tgt_hs, 0.80, 0.45, c_sh, 0.25, 0.85, 2.30, -0.45, s_test) - s_test * x_true) < 1e-3 * s_test);

        // Out-of-phase target must decay cleanly to 0.0
        const std::complex<double> anti_phase = -(PDE_PRT_RHS_C_PREFACTOR * std::sqrt(2.0 * std::numbers::pi)) * std::complex<double>(0.25, -0.05);
        assert(invert_chirp_free_gaussian_return(anti_phase, 1.0, 0.0, PDE_PRT_RHS_C_PREFACTOR, 0.25, 0.85, s_test) == 0.0);

        // 9d. End-to-end stream verification across all Formulation C variants
        GaussianPDEMatrixProductTransform g_pde_mpt_mixed;
        GaussianPDEMatrixProductTransform g_pde_mpt_complex(PDESolveMode::FULL_COMPLEX_DISPERSIVE);
        HyperbolicPDEMatrixProductTransform h_pde_mpt_mixed;
        GaussianPDEPrimeRatioTransform g_pde_prt_full;
        GaussianPDEPrimeRatioTransform g_pde_prt_complex(PDESolveMode::FULL_COMPLEX_DISPERSIVE);
        GaussianPDEPrimeRatioTransform g_pde_prt_compact(PDESolveMode::MIXED_REAL_PDE_COMPLEX_PACKET, PDE_PRT_COMPACT_ATOMS);
        HyperbolicPDEPrimeRatioTransform h_pde_prt_full;
        HyperbolicPDEPrimeRatioTransform h_pde_prt_compact(PDESolveMode::MIXED_REAL_PDE_COMPLEX_PACKET, PDE_PRT_COMPACT_ATOMS);

        assert(g_pde_mpt_mixed.atoms_count() == 7 && g_pde_mpt_mixed.sys_rows() == 11);
        assert(g_pde_mpt_complex.atoms_count() == 7 && g_pde_mpt_complex.sys_rows() == 13);
        assert(g_pde_prt_full.atoms_count() == 9 && g_pde_prt_full.sys_rows() == 13);
        assert(g_pde_prt_complex.atoms_count() == 9 && g_pde_prt_complex.sys_rows() == 15);
        assert(g_pde_prt_compact.atoms_count() == 7 && g_pde_prt_compact.sys_rows() == 11);

        verify_filter_stream(g_pde_mpt_mixed, true);
        verify_filter_stream(g_pde_mpt_complex, true);
        verify_filter_stream(h_pde_mpt_mixed, true);
        verify_filter_stream(g_pde_prt_full, true);
        verify_filter_stream(g_pde_prt_complex, true);
        verify_filter_stream(g_pde_prt_compact, true);
        verify_filter_stream(h_pde_prt_full, true);
        verify_filter_stream(h_pde_prt_compact, true);

        // Mixed Real-PDE mode must produce strictly real (A, B, C, D) and bounded PDE energy share in [0, 1]
        for (const PDEAndMatrixTransform * mixed_flt : {
            static_cast<const PDEAndMatrixTransform *>(&g_pde_mpt_mixed),
            static_cast<const PDEAndMatrixTransform *>(&h_pde_mpt_mixed),
            static_cast<const PDEAndMatrixTransform *>(&g_pde_prt_full),
            static_cast<const PDEAndMatrixTransform *>(&h_pde_prt_full),
            static_cast<const PDEAndMatrixTransform *>(&g_pde_prt_compact),
            static_cast<const PDEAndMatrixTransform *>(&h_pde_prt_compact)
        }) {
            const auto & c = mixed_flt->last_coeff();
            assert(c.valid(mixed_flt->atoms_count()));
            assert(c.A().imag() == 0.0 && c.B().imag() == 0.0 && c.C().imag() == 0.0 && c.D().imag() == 0.0);
            assert(c.pde_energy_share() >= 0.0 && c.pde_energy_share() <= 1.0);
        }
    }

    // 10. Verify CLI factory wiring (21 active filters: 11 complex + 10 quaternion; *-fractional removed)
    assert(cli::filter_names.size() == 21);
    assert(!cli::filter_names.contains("gaussian-fractional"));
    assert(!cli::filter_names.contains("hyperbolic-fractional"));
    assert(cli::filter_factory("gaussian-fractional") == nullptr);
    assert(cli::filter_factory("hyperbolic-fractional") == nullptr);
    assert(cli::filter_factory("baseline") != nullptr);
    assert(cli::filter_factory("gaussian-general") != nullptr);
    assert(cli::filter_factory("hyperbolic-general") != nullptr);
    assert(cli::filter_factory("gaussian-matrix-product") != nullptr);
    assert(cli::filter_factory("hyperbolic-matrix-product") != nullptr);
    assert(cli::filter_factory("gaussian-prime-ratio") != nullptr);
    assert(cli::filter_factory("hyperbolic-prime-ratio") != nullptr);
    assert(cli::filter_factory("gaussian-pde-matrix-product") != nullptr);
    assert(cli::filter_factory("hyperbolic-pde-matrix-product") != nullptr);
    assert(cli::filter_factory("gaussian-pde-prime-ratio") != nullptr);
    assert(cli::filter_factory("hyperbolic-pde-prime-ratio") != nullptr);
    assert(cli::filter_factory("gaussian-quaternion-general") != nullptr);
    assert(cli::filter_factory("hyperbolic-quaternion-general") != nullptr);
    assert(cli::filter_factory("gaussian-quaternion-matrix-product") != nullptr);
    assert(cli::filter_factory("hyperbolic-quaternion-matrix-product") != nullptr);
    assert(cli::filter_factory("gaussian-quaternion-prime-ratio") != nullptr);
    assert(cli::filter_factory("hyperbolic-quaternion-prime-ratio") != nullptr);
    assert(cli::filter_factory("gaussian-quaternion-pde-matrix-product") != nullptr);
    assert(cli::filter_factory("hyperbolic-quaternion-pde-matrix-product") != nullptr);
    assert(cli::filter_factory("gaussian-quaternion-pde-prime-ratio") != nullptr);
    assert(cli::filter_factory("hyperbolic-quaternion-pde-prime-ratio") != nullptr);

    // 11. Verify 60-bar trailing split-discontinuity guard in strategy::Generator
    {
        std::vector<data::Bar> clean_bars;
        std::vector<data::Bar> split_2to1_bars;
        std::vector<data::Bar> rev_split_bars;
        const auto t0 = std::chrono::sys_seconds{std::chrono::seconds{1700000000}};
        for (int i = 0; i < 60; ++i) {
            const auto ts = t0 + std::chrono::hours(24 * i);
            const double p = 100.0 + 0.5 * i;
            clean_bars.emplace_back(ts, "TEST", p, p * 1.02, p * 0.98, p * 1.005, 1000000);
            const double p2 = (i < 30) ? (100.0 + 0.5 * i) : (50.0 + 0.25 * (i - 30)); // 2:1 unadjusted split at bar 30
            split_2to1_bars.emplace_back(ts, "TEST", p2, p2 * 1.02, p2 * 0.98, p2 * 1.005, 1000000);
            const double p3 = (i < 45) ? 2.0 : 50.0; // 1:25 reverse split at bar 45
            rev_split_bars.emplace_back(ts, "TEST", p3, p3 * 1.02, p3 * 0.98, p3, 1000000);
        }
        assert(!strategy::Generator::has_window_split_discontinuity(clean_bars));
        assert(strategy::Generator::has_window_split_discontinuity(split_2to1_bars));
        assert(strategy::Generator::has_window_split_discontinuity(rev_split_bars));
        // Once the split ages out of the 60-bar lookback window, the guard clears
        const auto post_split_tail = std::span<const data::Bar>(split_2to1_bars).subspan(30);
        assert(!strategy::Generator::has_window_split_discontinuity(post_split_tail));
    }

    // 12. Verify QuaternionTransform algebra, complex-adjoint isometry, complex-limit parity, and all 10 Quaternion filters
    {
        // 12a. Hamilton product, inverse, conjugation, and non-commutativity
        const Quaternion qi = QUATERNION_BASIS[1];
        const Quaternion qj = QUATERNION_BASIS[2];
        const Quaternion qk = QUATERNION_BASIS[3];
        const Quaternion ijk = qi * qj * qk;
        assert(std::abs(ijk.a + 1.0) < 1e-14 && ijk.vec_norm_sq() < 1e-28);
        assert(((qi * qj) - qk).norm_sq() < 1e-28);
        assert(((qj * qi) + qk).norm_sq() < 1e-28);

        const Quaternion q_test(1.2, -0.7, 2.3, 0.5);
        const Quaternion q_id = q_test * q_test.inv();
        assert(std::abs(q_id.a - 1.0) < 1e-14 && q_id.vec_norm_sq() < 1e-28);

        // 12b. Complex-adjoint chi: H^{m x n} -> C^{2m x 2n} exact isometry & round-trip recovery
        const std::vector<Quaternion> Q_mat = {
            Quaternion(1.0,  0.5, -0.3,  0.2), Quaternion(-0.4, 1.1,  0.7, -0.6),
            Quaternion(0.2, -0.8,  1.3,  0.4), Quaternion( 0.9, 0.3, -0.5,  1.2),
            Quaternion(-0.6, 0.4,  0.2, -1.1), Quaternion( 0.7, -0.2, 0.9,  0.3)
        };
        const std::vector<Quaternion> a_vec = {
            Quaternion(0.8, -0.3, 0.4, 0.5),
            Quaternion(-0.2, 0.9, -0.7, 0.1)
        };
        std::vector<Quaternion> y_exact(3);
        for (size_t r = 0; r < 3; ++r) {
            y_exact[r] = Q_mat[r * 2 + 0] * a_vec[0] + Q_mat[r * 2 + 1] * a_vec[1];
        }
        const Eigen::MatrixXcd chi_Q = quaternion_complex_adjoint(Q_mat, 3, 2);
        const Eigen::VectorXcd chi_a = quaternion_vector_adjoint(a_vec);
        const Eigen::VectorXcd chi_y = quaternion_vector_adjoint(y_exact);
        assert((chi_Q * chi_a - chi_y).norm() < 1e-13);
        const std::vector<Quaternion> a_rec = quaternion_vector_from_adjoint(chi_a);
        assert(a_rec.size() == 2);
        assert((a_rec[0] - a_vec[0]).norm() < 1e-14 && (a_rec[1] - a_vec[1]).norm() < 1e-14);

        // 12c. Exact 1-channel complex parity (ch 0 only, axis = i)
        QuaternionChannelParams ch1;
        ch1.active[0] = true;
        ch1.μ[0] = 0.12;
        ch1.σ[0] = 0.85;
        const double x_q = -0.37;
        const Quaternion q_lct = eval_quaternion_lct(0, ch1, QUAT_AXIS_ANCHOR, x_q);
        const std::complex<double> c_lct = gaussian_lct(0, x_q, ch1.μ[0], ch1.σ[0]);
        assert(std::abs(q_lct.a - c_lct.real()) < 1e-14 && std::abs(q_lct.b - c_lct.imag()) < 1e-14);
        assert(std::abs(q_lct.c) < 1e-15 && std::abs(q_lct.d) < 1e-15);

        const Quaternion q_mpt = eval_quaternion_mpt(0, ch1, QUAT_AXIS_ANCHOR, x_q);
        const std::complex<double> c_mpt = gaussian_mpt(0, x_q, ch1.μ[0], ch1.σ[0]);
        assert(std::abs(q_mpt.a - c_mpt.real()) < 1e-14 && std::abs(q_mpt.b - c_mpt.imag()) < 1e-14);

        const Quaternion q_prt = eval_quaternion_prt(0, ch1, QUAT_AXIS_ANCHOR, x_q);
        const std::complex<double> c_prt = gaussian_prt(0, x_q, ch1.μ[0], ch1.σ[0]);
        assert(std::abs(q_prt.a - c_prt.real()) < 1e-14 && std::abs(q_prt.b - c_prt.imag()) < 1e-14);

        const QuaternionMTransformDerivatives q_md = eval_quaternion_m_derivs(
            PDE_PRT_RHS_BLOCK, PDE_PRT_RHS_WEYL_SHIFT, PDE_PRT_RHS_C_PREFACTOR, ch1, QUAT_AXIS_ANCHOR, x_q
        );
        const MTransformDerivatives c_md = gaussian_m_transform_and_derivs(
            PDE_PRT_RHS_BLOCK, PDE_PRT_RHS_WEYL_SHIFT, PDE_PRT_RHS_C_PREFACTOR, x_q, ch1.μ[0], ch1.σ[0]
        );
        assert(std::abs(q_md.val.a - c_md.val.real()) < 1e-14 && std::abs(q_md.dx.b - c_md.dx.imag()) < 1e-14 && std::abs(q_md.dxx.a - c_md.dxx.real()) < 1e-14);

        // 12d. End-to-end streaming OHLC verification across all 10 Quaternion filters (+ Mode 2 dispersive PDE)
        auto verify_quat_stream = [](Filter & flt) {
            const auto t0 = std::chrono::sys_seconds{std::chrono::seconds{1700000000}};
            double price = 100.0;
            size_t solved_count = 0;
            for (int k = 0; k < 440; ++k) {
                const auto ts = t0 + std::chrono::hours(24 * k);
                // Fat-tailed oscillating OHLC series so both Gaussian and NIG (excess kurtosis > 0) solve cleanly
                const double spike = (k % 23 == 0) ? ((k % 46 == 0) ? 0.045 : -0.042) : 0.0;
                const double ret = 0.001 + 0.011 * std::sin(0.17 * k) + 0.004 * std::cos(0.31 * k) + spike;
                const double gap = 0.003 * std::cos(0.23 * k) + ((k % 19 == 0) ? 0.012 : 0.0);
                const double open_p = price * std::exp(gap);
                const double close_p = price * std::exp(ret);
                const double body_hi = std::max(open_p, close_p);
                const double body_lo = std::min(open_p, close_p);
                const double high_p = body_hi * (1.0 + 0.006 + 0.004 * std::abs(std::sin(0.29 * k)) + ((k % 17 == 0) ? 0.015 : 0.0));
                const double low_p  = body_lo * (1.0 - 0.005 - 0.004 * std::abs(std::cos(0.37 * k)) - ((k % 21 == 0) ? 0.014 : 0.0));

                events::MarketEvent me({{"QTEST", data::Bar(ts, "QTEST", open_p, high_p, low_p, close_p, 1000000)}});
                flt.process_market_event(me);

                const double mu = 0.001 + 0.001 * std::sin(0.05 * k);
                const double sigma = 0.015 + 0.002 * std::abs(std::cos(0.07 * k));
                const data::SignalDirection dir = (ret >= 0.0) ? data::SignalDirection::LONG : data::SignalDirection::SHORT;
                events::Signal sig(
                    ts, "QTEST", dir, data::SignalReason::CONTINUATION,
                    mu, sigma, ret, 25, 0.0, close_p * 0.90, close_p * 1.15, -0.05, 0.05, 0.0, close_p, 0.0, 0.0
                );
                const auto out = flt.process_signals({sig});
                assert(out.size() == 1);
                assert(std::isfinite(out[0].r_squared()) && std::isfinite(out[0].p()) && std::isfinite(out[0].predicted_return()));
                assert(std::isfinite(out[0].weyl_bias()) && std::isfinite(out[0].spectral_centroid()) && std::isfinite(out[0].coeff_drift()));
                if (out[0].r_squared() != 0.0) {
                    ++solved_count;
                }
                price = close_p;
            }
            assert(solved_count >= 50);
        };

        GaussianQuaternionGeneralPacket g_qlct;
        HyperbolicQuaternionGeneralPacket h_qlct;
        GaussianQuaternionMatrixProductPacket g_qmpt;
        HyperbolicQuaternionMatrixProductPacket h_qmpt;
        GaussianQuaternionPrimeRatioPacket g_qprt;
        HyperbolicQuaternionPrimeRatioPacket h_qprt;
        GaussianQuaternionPDEMatrixProductTransform g_qmpt_pde_m1;
        GaussianQuaternionPDEMatrixProductTransform g_qmpt_pde_m2(QuaternionPDESolveMode::FULL_QUATERNION_DISPERSIVE);
        HyperbolicQuaternionPDEMatrixProductTransform h_qmpt_pde_m1;
        GaussianQuaternionPDEPrimeRatioTransform g_qprt_pde_m1;
        GaussianQuaternionPDEPrimeRatioTransform g_qprt_pde_m2(QuaternionPDESolveMode::FULL_QUATERNION_DISPERSIVE);
        HyperbolicQuaternionPDEPrimeRatioTransform h_qprt_pde_m1;

        assert(g_qmpt_pde_m1.atoms_count() == 7 && g_qmpt_pde_m1.sys_rows() == 9);
        assert(g_qmpt_pde_m2.atoms_count() == 7 && g_qmpt_pde_m2.sys_rows() == 12);
        assert(g_qprt_pde_m1.atoms_count() == 9 && g_qprt_pde_m1.sys_rows() == 11);
        assert(g_qprt_pde_m2.atoms_count() == 9 && g_qprt_pde_m2.sys_rows() == 14);

        verify_quat_stream(g_qlct);
        verify_quat_stream(h_qlct);
        verify_quat_stream(g_qmpt);
        verify_quat_stream(h_qmpt);
        verify_quat_stream(g_qprt);
        verify_quat_stream(h_qprt);
        verify_quat_stream(g_qmpt_pde_m1);
        verify_quat_stream(g_qmpt_pde_m2);
        verify_quat_stream(h_qmpt_pde_m1);
        verify_quat_stream(g_qprt_pde_m1);
        verify_quat_stream(g_qprt_pde_m2);
        verify_quat_stream(h_qprt_pde_m1);

        // Mode 1 must keep PDE theta strictly real (vector parts identically 0) and energy share in [0, 1]
        for (const QuaternionPDETransformBase * m1_flt : {
            static_cast<const QuaternionPDETransformBase *>(&g_qmpt_pde_m1),
            static_cast<const QuaternionPDETransformBase *>(&h_qmpt_pde_m1),
            static_cast<const QuaternionPDETransformBase *>(&g_qprt_pde_m1),
            static_cast<const QuaternionPDETransformBase *>(&h_qprt_pde_m1)
        }) {
            const auto & c = m1_flt->last_coeff();
            assert(c.valid(m1_flt->atoms_count()));
            assert(c.A().vec_norm_sq() == 0.0 && c.B().vec_norm_sq() == 0.0 && c.C().vec_norm_sq() == 0.0 && c.D().vec_norm_sq() == 0.0);
            assert(c.pde_energy_share() >= 0.0 && c.pde_energy_share() <= 1.0);
        }
    }

    std::cout << "All MatrixProductPacket (8x7), PrimeRatioTransform (11x9), Formulation C PDEAndMatrixTransform, QuaternionTransform (QLCT/QMPT/QPRT/QMPT-PDE/QPRT-PDE), and Generator split-guard unit tests passed.\n";
    return 0;
}
#endif
