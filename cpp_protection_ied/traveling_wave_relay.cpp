#include "traveling_wave_relay.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>

namespace relay {

static const cplx kA = std::polar(1.0, 2.0 * M_PI / 3.0);

SequenceComponents fortescue(cplx a, cplx b, cplx c) {
    SequenceComponents s;
    s.i0 = (a + b + c) / 3.0;
    s.i1 = (a + kA * b + kA * kA * c) / 3.0;
    s.i2 = (a + kA * kA * b + kA * c) / 3.0;
    return s;
}

cplx fit_phasor(const std::vector<double>& x, std::size_t start, std::size_t n) {
    const double w = 2.0 * M_PI * kF0 / kFs;
    double scc = 0, sss = 0, scs = 0, sc = 0, ss = 0, sxc = 0, sxs = 0, sx = 0;
    for (std::size_t k = 0; k < n; ++k) {
        const double c = std::cos(w * (start + k)), s = std::sin(w * (start + k)), v = x[start + k];
        scc += c * c; sss += s * s; scs += c * s; sc += c; ss += s; sxc += v * c; sxs += v * s; sx += v;
    }
    // normal equations 3x3, Cramer's rule
    const double N = static_cast<double>(n);
    double M[3][3] = {{scc, scs, sc}, {scs, sss, ss}, {sc, ss, N}};
    double r[3] = {sxc, sxs, sx};
    auto det = [](double m[3][3]) {
        return m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) -
               m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) +
               m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]);
    };
    const double d = det(M);
    double sol[3];
    for (int col = 0; col < 3; ++col) {
        double T[3][3];
        for (int i = 0; i < 3; ++i)
            for (int j = 0; j < 3; ++j) T[i][j] = (j == col) ? r[i] : M[i][j];
        sol[col] = det(T) / d;
    }
    // x ~ A cos(wt) + B sin(wt) = Re{(A - jB) e^{jwt}}
    return cplx(sol[0], -sol[1]) / std::sqrt(2.0);
}

bool mho_inside(cplx z, cplx z_reach) { return std::abs(z - z_reach / 2.0) < std::abs(z_reach) / 2.0; }

TripDecision TravelingWaveRelay::evaluate(const std::vector<double>& va, const std::vector<double>& ia,
                                          const std::vector<double>& ib, const std::vector<double>& ic,
                                          std::size_t inception) const {
    TripDecision d;
    // 1) ANSI 50 superimposed-current detector: sample-wise |i(k) - i(k - 1 cycle)|
    std::size_t det = 0;
    bool found = false;
    for (std::size_t k = inception - 1; k < ia.size() && !found; ++k) {
        if (k < kSamplesPerCycle) continue;
        const double di = std::max({std::fabs(ia[k] - ia[k - kSamplesPerCycle]), std::fabs(ib[k] - ib[k - kSamplesPerCycle]),
                                    std::fabs(ic[k] - ic[k - kSamplesPerCycle])});
        if (di > set_.pickup_delta_amps) { det = k; found = true; }
    }
    if (!found) return d;
    // 2) quarter-cycle phasors after detection (5 ms), phase-A loop with zero-sequence compensation
    const std::size_t s = det;
    if (s + kFastWindow > ia.size()) return d;
    const cplx A = fit_phasor(ia, s, kFastWindow), B = fit_phasor(ib, s, kFastWindow), C = fit_phasor(ic, s, kFastWindow);
    const cplx V = fit_phasor(va, s, kFastWindow);
    d.seq = fortescue(A, B, C);
    const cplx k0 = (set_.z0_per_km - set_.z1_per_km) / (3.0 * set_.z1_per_km);
    const cplx iloop = A + k0 * 3.0 * d.seq.i0;
    const cplx z = V / iloop;
    d.apparent_z_ohm = std::abs(z);
    const cplx z1line = set_.z1_per_km * set_.length_km;
    d.apparent_km = (z / set_.z1_per_km).real() > 0 ? std::abs(z) / std::abs(set_.z1_per_km) : 0.0;
    if (mho_inside(z, z1line * set_.zone1_reach_pu)) { d.trip = true; d.zone = Zone::Zone1; }
    else if (mho_inside(z, z1line * set_.zone2_reach_pu)) { d.zone = Zone::Zone2; }
    // trip decision time: (detection - inception) + fit window, plus 1 sample for output latch
    d.decision_time_ms = ((det - inception) + kFastWindow + 1) / kFs * 1e3;
    return d;
}

} // namespace relay

#ifndef RELAY_NO_MAIN
// ---------- self-test: synthetic AG faults, checks Fortescue, Mho zones and < 8 ms trip ----------
using namespace relay;

struct Case { double km; double rf; double angle_deg; };

static void synth(const Case& c, std::vector<double>& va, std::vector<double>& ia, std::vector<double>& ib,
                  std::vector<double>& ic, std::size_t inc) {
    const LineSettings ls;
    const double w = 2 * M_PI * kF0 / kFs, load = 350.0;
    const cplx z1 = ls.z1_per_km * c.km, z0 = ls.z0_per_km * c.km, zs1{2, 20}, zs0{4, 30};
    const double e = 225e3 / std::sqrt(3.0);
    const cplx i1 = e / (2.0 * (zs1 + z1) + (zs0 + z0) + 3.0 * c.rf);   // AG: I0 = I1 = I2
    const cplx ifa = 3.0 * i1;
    const cplx k0 = (ls.z0_per_km - ls.z1_per_km) / (3.0 * ls.z1_per_km);
    const double th = c.angle_deg * M_PI / 180.0, tau = 0.045 * kFs;
    const std::size_t n = 2 * kSamplesPerCycle + 100;
    va.assign(n, 0); ia.assign(n, 0); ib.assign(n, 0); ic.assign(n, 0);
    const cplx vpre = std::polar(e / 1000.0 * 1000.0 * 0.98, 0.0);
    // faulted-phase voltage at the relay for a bolted-loop: V = Zloop * (Ia + k0*3I0) with Rf on the fault current
    const cplx iloop = ifa + k0 * 3.0 * i1;
    const cplx vfault = z1 * iloop + c.rf * ifa;
    for (std::size_t k = 0; k < n; ++k) {
        const double ph = w * k + th;
        double a = std::sqrt(2) * load * std::cos(ph), b = std::sqrt(2) * load * std::cos(ph - 2 * M_PI / 3),
               cc = std::sqrt(2) * load * std::cos(ph + 2 * M_PI / 3);
        double v = std::sqrt(2) * std::abs(vpre) * std::cos(ph + 0.0);
        if (k >= inc) {
            const double t = static_cast<double>(k - inc);
            a += std::sqrt(2) * std::abs(ifa) * (std::cos(ph + std::arg(ifa)) - std::cos(th + std::arg(ifa)) * std::exp(-t / tau));
            v = std::sqrt(2) * std::abs(vfault) * std::cos(ph + std::arg(vfault));
        }
        va[k] = v; ia[k] = a; ib[k] = b; ic[k] = cc;
    }
}

int main() {
    TravelingWaveRelay r;
    const std::size_t inc = kSamplesPerCycle + 37;
    int failures = 0;
    // 1. Fortescue sanity: balanced positive-sequence set
    {
        const auto s = fortescue(cplx(1, 0), std::polar(1.0, -2 * M_PI / 3), std::polar(1.0, 2 * M_PI / 3));
        const bool ok = std::abs(s.i1 - 1.0) < 1e-12 && std::abs(s.i0) < 1e-12 && std::abs(s.i2) < 1e-12;
        std::printf("[%s] Fortescue balanced set: I1=%.3f |I0|=%.1e |I2|=%.1e\n", ok ? "PASS" : "FAIL", std::abs(s.i1), std::abs(s.i0), std::abs(s.i2));
        failures += !ok;
    }
    // 2. Faults inside Zone 1 must trip in < 8 ms; faults beyond 90 km must not trip Zone 1
    const Case cases[] = {{20, 2, 30}, {40, 5, 75}, {64.2, 5, 40}, {70, 5, 120}, {95, 5, 40}};
    for (const Case& c : cases) {
        std::vector<double> va, ia, ib, ic;
        synth(c, va, ia, ib, ic, inc);
        const auto t0 = std::chrono::steady_clock::now();
        const TripDecision d = r.evaluate(va, ia, ib, ic, inc);
        const double cpu_us = std::chrono::duration<double, std::micro>(std::chrono::steady_clock::now() - t0).count();
        const bool expect_trip = c.km <= 70.0;
        const bool ok = (d.trip == expect_trip) && (!d.trip || d.decision_time_ms < 8.0);
        std::printf("[%s] AG @ %.1f km Rf=%.0f: trip=%d zone=%d |Z|=%.2f ohm (z/|z1|=%.1f km) |I0|=%.0f A decision=%.2f ms (cpu %.0f us)\n",
                    ok ? "PASS" : "FAIL", c.km, c.rf, d.trip, static_cast<int>(d.zone), d.apparent_z_ohm, d.apparent_km, std::abs(d.seq.i0), d.decision_time_ms, cpu_us);
        failures += !ok;
    }
    std::printf("%s\n", failures ? "SELF-TEST FAILED" : "SELF-TEST PASSED");
    return failures ? EXIT_FAILURE : EXIT_SUCCESS;
}
#endif
