"""Multi-resolution db4 wavelet feature extraction + dual-head AI engine.

Head 1: fault classifier (11 classes), Head 2: fault distance regressor (km).
All numbers are measured on synthetic data from line_sim.py (seeded, reproducible).
"""
import json
import time
from pathlib import Path

import numpy as np
import pywt
from sklearn.ensemble import GradientBoostingRegressor, RandomForestClassifier
from sklearn.metrics import confusion_matrix, mean_absolute_error
from sklearn.model_selection import train_test_split

import line_sim as ls

ROOT = Path(__file__).resolve().parent
FEATURE_WIN = ls.N_CYC            # one cycle of post-fault data for phasors
WAVE_WIN = 128                    # samples after inception for wavelet energies


def _phasor(x):
    n = len(x)
    k = np.arange(n)
    return np.sqrt(2) / n * np.sum(x * np.exp(-2j * np.pi * k / n))


def _seq(ia, ib, ic):
    a = ls.A
    return (ia + ib + ic) / 3, (ia + a * ib + a**2 * ic) / 3, (ia + a**2 * ib + a * ic) / 3


def wavelet_energies(x, incept):
    """db4 level-4 detail energies D1..D4 of a window around fault inception."""
    seg = x[incept - 16: incept + WAVE_WIN - 16]
    coeffs = pywt.wavedec(seg, "db4", level=4, mode="periodization")
    return np.array([np.sum(c**2) for c in coeffs[1:][::-1]])   # D1 (finest) .. D4


def features(sig, incept, td_us):
    pre = [_phasor(sig[p, incept - FEATURE_WIN:incept]) for p in range(3)]
    post = [_phasor(sig[p, incept + 40:incept + 40 + FEATURE_WIN]) for p in range(3)]
    dlt = [post[p] - pre[p] for p in range(3)]
    i0, i1, i2 = _seq(*dlt)
    mags = np.abs(dlt)
    scale = max(mags.max(), 1e-6)
    ref = max(np.abs(pre).mean(), 1.0)
    e = np.array([wavelet_energies(sig[p], incept) for p in range(3)])
    e_tot = e.sum() + 1e-9
    f = list(mags / scale)                              # normalized |dIa|,|dIb|,|dIc|
    f += [abs(i0) / scale, abs(i2) / scale, abs(i1) / scale]
    f += [np.log10(scale / ref + 1e-9)]
    f += list(e.sum(axis=1) / e_tot)                    # per-phase wavelet energy share
    f += list(e.sum(axis=0) / e_tot)                    # D1..D4 share
    e0 = wavelet_energies(np.real(sig.sum(axis=0)) / 3, incept)   # zero-sequence current I0
    f += [np.log10(e0.sum() / e_tot + 1e-12)]
    return np.array(f), td_us


def build_dataset(n_per_class=420, seed=7):
    rng = np.random.default_rng(seed)
    X, Td, y, d = [], [], [], []
    for ci, kind in enumerate(ls.CLASSES):
        for _ in range(n_per_class):
            dist = rng.uniform(1, 99)
            sig, inc = ls.simulate(kind, dist, rng.uniform(0, 180), np.exp(rng.uniform(np.log(0.1), np.log(50))), rng)
            td = ls.tw_arrival_difference_us(dist, rng)
            f, td = features(sig, inc, td)
            X.append(f); Td.append(td); y.append(ci); d.append(dist if kind != "Healthy" else np.nan)
    return np.array(X), np.array(Td), np.array(y), np.array(d)


def train_and_evaluate(seed=7):
    X, Td, y, d = build_dataset(seed=seed)
    idx = np.arange(len(y))
    tr, te = train_test_split(idx, test_size=0.3, stratify=y, random_state=seed)
    clf = RandomForestClassifier(n_estimators=60, max_depth=14, n_jobs=1, random_state=seed).fit(X[tr], y[tr])
    pred = clf.predict(X[te])
    acc = float((pred == y[te]).mean())
    cm = confusion_matrix(y[te], pred, labels=range(len(ls.CLASSES)))
    # single-sample inference latency (features already extracted, as on the relay)
    lat = []
    for i in te[:200]:
        t0 = time.perf_counter(); clf.predict(X[i:i + 1]); lat.append((time.perf_counter() - t0) * 1e3)
    # distance head: faulted samples only; features = TW arrival difference + relay-end features
    fa = ~np.isnan(d)
    Xr = np.column_stack([Td, X])
    trr = np.array([i for i in tr if fa[i]]); ter = np.array([i for i in te if fa[i]])
    reg = GradientBoostingRegressor(n_estimators=250, max_depth=3, learning_rate=0.08, random_state=seed).fit(Xr[trr], d[trr])
    dp = reg.predict(Xr[ter])
    mae = float(mean_absolute_error(d[ter], dp))
    res = dict(n_samples=int(len(y)), n_test=int(len(te)), accuracy=acc,
               classifier_latency_ms_median=float(np.median(lat)), classifier_latency_ms_p99=float(np.percentile(lat, 99)),
               distance_mae_km=mae, distance_p95_abs_err_km=float(np.percentile(np.abs(d[ter] - dp), 95)),
               n_test_distance=int(len(ter)))
    return dict(res=res, cm=cm, d_true=d[ter], d_pred=dp, clf=clf, reg=reg)


if __name__ == "__main__":
    out = train_and_evaluate()
    print(json.dumps(out["res"], indent=2))
    (ROOT / "benchmark_results.json").write_text(json.dumps(out["res"], indent=2))
