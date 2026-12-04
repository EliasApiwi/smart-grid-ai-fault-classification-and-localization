"""Synthetic 225 kV / 100 km transmission-line fault simulator (phasor + transient model).

Generates 3-phase relay-end currents sampled at 20 kHz (400 samples/cycle) for the 11 classes
Healthy, AG, BG, CG, AB, BC, CA, ABG, BCG, CAG, ABC.  Sequence-network fault currents are
computed exactly per fault type; a damped decaying-DC offset and a distance-dependent
high-frequency traveling-wave transient are superimposed.
"""
import numpy as np

FS = 20_000.0
F0 = 50.0
N_CYC = 400
LINE_KM = 100.0
V_LL = 225e3
Z1_KM = 0.03 + 0.32j      # ohm/km  positive/negative sequence
Z0_KM = 0.20 + 1.00j      # ohm/km  zero sequence
ZS1 = 2.0 + 20.0j         # ohm  source positive/negative
ZS0 = 4.0 + 30.0j         # ohm  source zero
V_WAVE = 2.92e5           # km/s modal (aerial) propagation velocity
CLASSES = ["Healthy", "AG", "BG", "CG", "AB", "BC", "CA", "ABG", "BCG", "CAG", "ABC"]
A = np.exp(2j * np.pi / 3)

# reference-phase roll for each class (sequence set is solved for a reference phase)
_ROLL = {"AG": 0, "BG": 1, "CG": 2, "BC": 0, "CA": 1, "AB": 2, "BCG": 0, "CAG": 1, "ABG": 2, "ABC": 0}


def _sequence_currents(kind, d, rf):
    e = V_LL / np.sqrt(3)
    z1 = ZS1 + Z1_KM * d
    z0 = ZS0 + Z0_KM * d
    if kind.endswith("G") and len(kind) == 2:          # single line-to-ground
        i = e / (2 * z1 + z0 + 3 * rf)
        return i, i, i                                  # I0, I1, I2
    if kind in ("AB", "BC", "CA"):                      # line-to-line
        i1 = e / (2 * z1 + rf)
        return 0.0, i1, -i1
    if kind in ("ABG", "BCG", "CAG"):                   # double line-to-ground
        zg = z0 + 3 * rf
        i1 = e / (z1 + z1 * zg / (z1 + zg))
        i2 = -i1 * zg / (z1 + zg)
        i0 = -i1 * z1 / (z1 + zg)
        return i0, i1, i2
    i1 = e / (z1 + rf)                                   # ABC
    return 0.0, i1, 0.0


def phase_phasors(kind, d, rf):
    i0, i1, i2 = _sequence_currents(kind, d, rf)
    ref = np.array([i0 + i1 + i2, i0 + A**2 * i1 + A * i2, i0 + A * i1 + A**2 * i2])
    return np.roll(ref, _ROLL[kind])


def simulate(kind, d_km, angle_deg, rf, rng, n_samples=2 * N_CYC, incept=N_CYC, load_a=350.0, noise=0.004):
    """Return (3, n) current array [A] and inception sample index."""
    t = np.arange(n_samples) / FS
    w = 2 * np.pi * F0
    ph0 = np.deg2rad(angle_deg)
    load = load_a * rng.uniform(0.6, 1.2)
    lphi = np.deg2rad(rng.uniform(-20, 20))
    shifts = np.array([0, -2 * np.pi / 3, 2 * np.pi / 3])
    pre = np.stack([np.sqrt(2) * load * np.cos(w * t + ph0 - lphi + s) for s in shifts])
    sig = pre.copy()
    if kind != "Healthy":
        ip = phase_phasors(kind, d_km, rf)            # superimposed (fault) current phasors, rms
        tf = np.maximum(t - incept / FS, 0.0)
        on = (t >= incept / FS).astype(float)
        tau = 0.045                                     # decaying DC time constant [s]
        f_tw = float(np.clip(V_WAVE / (4 * max(d_km, 3.0)), 700.0, 8000.0))
        imax = np.abs(ip).max()
        for p in range(3):
            mag, arg = np.abs(ip[p]) * np.sqrt(2), np.angle(ip[p])
            ac = mag * np.cos(w * t + ph0 + arg)
            dc = -mag * np.cos(ph0 + arg) * np.exp(-tf / tau)
            coupling = 0.25 * mag + 0.03 * imax * np.sqrt(2)     # modal coupling into every phase
            tw = coupling * np.exp(-tf / 0.0012) * np.sin(2 * np.pi * f_tw * tf)
            sig[p] = pre[p] + on * (ac + dc + tw)
    sig = sig + rng.normal(0, noise * np.sqrt(2) * load_a * 4, sig.shape)
    return sig, incept


def tw_arrival_difference_us(d_km, rng, jitter_us=1.0, vel_err=0.0015):
    """Two-ended GPS-timestamped first-wavefront difference t_local - t_remote [us]."""
    v = V_WAVE * (1 + rng.normal(0, vel_err))
    return ((2 * d_km - LINE_KM) / v) * 1e6 + rng.normal(0, jitter_us * np.sqrt(2))
