// Real-time numerical protection relay: Fortescue components, ANSI 21 Mho, fast trip decision.
#pragma once
#include <array>
#include <complex>
#include <cstddef>
#include <vector>

namespace relay {

using cplx = std::complex<double>;
constexpr double kFs = 20000.0;          // samples per second
constexpr double kF0 = 50.0;             // nominal frequency [Hz]
constexpr std::size_t kSamplesPerCycle = 400;
constexpr std::size_t kFastWindow = 100; // quarter cycle = 5 ms least-squares window

struct SequenceComponents { cplx i0, i1, i2; };

struct LineSettings {
    cplx z1_per_km{0.03, 0.32};
    cplx z0_per_km{0.20, 1.00};
    double length_km = 100.0;
    double zone1_reach_pu = 0.80;        // Zone 1 = 80 % of line
    double zone2_reach_pu = 1.20;
    double pickup_delta_amps = 600.0;    // ANSI 50 superimposed-current pickup (rms)
};

enum class Zone { None, Zone1, Zone2 };

struct TripDecision {
    bool trip = false;
    Zone zone = Zone::None;
    double apparent_z_ohm = 0.0;
    double apparent_km = 0.0;
    double decision_time_ms = 0.0;       // time from sample 0 of the window to the trip decision
    SequenceComponents seq{};
};

// Fortescue transform: phasors (A,B,C) -> (I0,I1,I2)
SequenceComponents fortescue(cplx a, cplx b, cplx c);

// Least-squares fit of A*cos(w t)+B*sin(w t)+C over `n` samples starting at `start` -> rms phasor.
// Exact for a sinusoid plus DC offset, which gives a valid phasor in a quarter cycle.
cplx fit_phasor(const std::vector<double>& x, std::size_t start, std::size_t n);

// ANSI 21 Mho: |Z - Zr/2| < |Zr/2| with the reach angle equal to the line angle.
bool mho_inside(cplx z, cplx z_reach);

class TravelingWaveRelay {
public:
    explicit TravelingWaveRelay(LineSettings s = {}) : set_(s) {}
    // Evaluate one phase-A-to-ground style loop (generic phase) plus sequence components.
    // va, ia, ib, ic are sample buffers; `inception` is the first faulted sample index.
    TripDecision evaluate(const std::vector<double>& va, const std::vector<double>& ia,
                          const std::vector<double>& ib, const std::vector<double>& ic,
                          std::size_t inception) const;
    const LineSettings& settings() const { return set_; }
private:
    LineSettings set_;
};

} // namespace relay
