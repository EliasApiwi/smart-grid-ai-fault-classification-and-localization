[![CI](https://github.com/iliasskjaja/smart-grid-ai-fault-classification-and-localization/actions/workflows/ci.yml/badge.svg)](https://github.com/iliasskjaja/smart-grid-ai-fault-classification-and-localization/actions/workflows/ci.yml)

![Single-line diagram and 6-language architecture](assets/smart_grid_ai_dfr_single_line.png)
![DFR oscillogram with db4 wavelet detail](assets/three_phase_fault_oscillogram_dwt.png)
![Fault classification confusion matrix](assets/fault_classification_confusion_matrix.png)
![Fault distance regression](assets/fault_distance_km_regression.png)
![ANSI 21 Mho and ANSI 79 recloser sequence](assets/ansi21_impedance_mho_and_recloser_sequence.png)
![Transmission Control Center SCADA HMI](assets/web_control_center_screenshot.png)

# Smart Grid AI Fault Classification & Pinpoint Localization Twin
**225 kV / 110 kV, 50 Hz, 100 km transmission line: fault detection, classification and traveling-wave / wavelet localization across six engineering languages.**

Each layer plays the role it has in a real substation: FPGA digital fault recorder, numerical protection relay, line-bay PLC, line physics model, AI engine and control-room HMI.

## 1. Six-language architecture matrix

| Layer | Folder | Language | Industrial role | Key files |
|---|---|---|---|---|
| Acquisition | `fpga_dfr_acquisition/` | Verilog (IEEE 1364-2005) | 20 kHz DFR sampling, db4 high-pass wavelet filter, hardware transient trigger | `dfr_adc_wavelet_core.v`, `tb_dfr_adc_wavelet_core.v` |
| Protection | `cpp_protection_ied/` | C++17 | Fortescue I0/I1/I2, ANSI 21 Mho, ANSI 50 detector, trip decision < 8 ms | `traveling_wave_relay.cpp/.hpp`, `CMakeLists.txt` |
| Bay control | `plc_auto_recloser/` | IEC 61131-3 Structured Text | ANSI 79 SP/TP auto-reclose, ANSI 25 sync-check, ANSI 86 lockout | `FB_AutoRecloser_ANSI79.st`, `MAIN_LINE_BAY_PLC.st` |
| Line physics | `matlab_line_transients/` | MATLAB / GNU Octave | Distributed-parameter line, modal decomposition, traveling-wave lattice, 11 fault classes | `transmission_line_fault_model.m` |
| AI engine | `python_ai_localization/` | Python 3 | db4 D1-D4 energies + I0, fault classifier, distance regressor, figures | `wavelet_ai_pipeline.py`, `line_sim.py`, `generate_assets.py` |
| Control room | `web_control_center/` | TypeScript, HTML5, CSS | SCADA HMI: fault pin (km), breaker poles, wavelet bars, AI confidence | `index.html`, `fault_locator_hmi.ts`, `styles.css` |

Signal chain: CT/CVT -> DFR (trigger) -> IED (trip) -> PLC (reclose) -> AI (class + km) -> HMI.

## 2. Line parameters (per km)

| Quantity | Positive / negative sequence (aerial mode) | Zero sequence (ground mode) |
|---|---|---|
| R | 0.03 ohm/km | 0.20 ohm/km |
| L | 1.02 mH/km (X1 = 0.32 ohm/km at 50 Hz) | 3.20 mH/km (X0 about 1.0 ohm/km) |
| C | 11.5 nF/km | 7.8 nF/km |
| Surge impedance Zc = sqrt(L/C) | about 298 ohm | about 641 ohm |
| Velocity v = 1/sqrt(LC) | about 2.92e5 km/s | about 2.0e5 km/s |

Line length 100 km, so Z1 = 3 + j32 ohm, one-way aerial travel time about 0.34 ms.

## 3. Daubechies db4 wavelet formulation

The db4 scaling filter h[n] (8 taps) and wavelet (high-pass) filter g[n] = (-1)^n h[7-n] decompose a current x[k]:

- Approximation: a_(j+1)[n] = sum_k h[k - 2n] a_j[k]
- Detail: d_(j+1)[n] = sum_k g[k - 2n] a_j[k]
- Detail energy at level j: E_j = sum_n d_j[n]^2, for j = 1..4

At 20 kHz sampling the bands are D1 5-10 kHz, D2 2.5-5 kHz, D3 1.25-2.5 kHz, D4 0.6-1.25 kHz. db4 has four vanishing moments, so a smooth 50 Hz sine produces almost no detail output while a fault inception produces a sharp spike. The FPGA uses g in Q1.15 fixed point: [-347, -1078, 1011, 6129, -917, -20673, 23424, -7549] / 32768.

The AI features per event are: normalized superimposed phase-current magnitudes, I0/I2/I1 ratios, per-phase and per-band (D1-D4) wavelet energy shares and the zero-sequence current wavelet energy.

## 4. AI benchmarks (measured)

Measured by `python python_ai_localization/generate_assets.py` on seeded synthetic data from `line_sim.py` (4620 events, 11 classes, fault distance 1-99 km, inception angle 0-180 deg, fault resistance 0.1-50 ohm, 30 % held out for testing). Full output in `python_ai_localization/benchmark_results.json`.

| Metric | Result | Target |
|---|---|---|
| Classifier (Random Forest, 60 trees) accuracy on 1386 held-out events | **100.00 %** | > 99 % |
| Classifier single-event inference latency (median / p99) | **0.91 ms / 1.01 ms** | < 10 ms |
| Distance regressor (Gradient Boosting) MAE on 1260 faulted events | **0.226 km** | < 0.35 km |
| Distance 95th percentile absolute error | 0.55 km | |

Important scope notes: the data is simulated, not recorded from a utility. The distance regressor uses a two-ended, GPS-timestamped first-wavefront arrival difference (1 microsecond timing jitter, 0.15 % velocity uncertainty) together with the relay-end features, which is how double-ended traveling-wave locators work. The 20 kHz DFR alone cannot resolve distance to better than about 7 km by timing. Results on field data would differ.

## 5. Build and run

### Python AI engine and figures
```bash
cd python_ai_localization
pip install -r requirements.txt
python generate_assets.py          # trains both heads, writes benchmark_results.json and 5 figures in ../assets/
```

### C++17 protection relay
```bash
cd cpp_protection_ied
g++ -std=c++17 -O2 -Wall -Wextra traveling_wave_relay.cpp -o relay && ./relay
# or: cmake -B build && cmake --build build && ctest --test-dir build
```
Output of the built-in self-test (synthetic AG faults, 20 kHz samples):
```
[PASS] Fortescue balanced set: I1=1.000 |I0|=1.5e-16 |I2|=8.3e-17
[PASS] AG @ 20.0 km Rf=2: trip=1 zone=1 |Z|=6.79 ohm (z/|z1|=21.1 km) |I0|=1219 A decision=5.05 ms (cpu 7 us)
[PASS] AG @ 40.0 km Rf=5: trip=1 zone=1 |Z|=14.39 ohm (z/|z1|=44.8 km) |I0|=867 A decision=5.05 ms (cpu 5 us)
[PASS] AG @ 64.2 km Rf=5: trip=1 zone=1 |Z|=21.67 ohm (z/|z1|=67.4 km) |I0|=699 A decision=5.05 ms (cpu 5 us)
[PASS] AG @ 70.0 km Rf=5: trip=1 zone=1 |Z|=23.71 ohm (z/|z1|=73.8 km) |I0|=654 A decision=5.05 ms (cpu 6 us)
[PASS] AG @ 95.0 km Rf=5: trip=0 zone=2 |Z|=31.90 ohm (z/|z1|=99.3 km) |I0|=534 A decision=8.75 ms (cpu 6 us)
SELF-TEST PASSED
```
Trip decision time is the 5 ms quarter-cycle least-squares phasor window plus detection latency (about 5.05 ms), below the 8 ms target. A fault at 95 km does not trip Zone 1.

### Verilog DFR core
```bash
cd fpga_dfr_acquisition
iverilog -g2005 -o tb dfr_adc_wavelet_core.v tb_dfr_adc_wavelet_core.v && vvp tb
```
The testbench checks the 50 000 ns sample period (400 samples per 50 Hz cycle), no trigger on the healthy sine, and trigger latency below 1 ms after fault inception.

### IEC 61131-3 PLC
Import `FB_AutoRecloser_ANSI79.st` and `MAIN_LINE_BAY_PLC.st` into CODESYS, OpenPLC Editor or TIA Portal (SCL source). Map `%IX0.0`-`%IX1.1` to the IED trip contacts, breaker auxiliary contacts and sync-check relay, and `%QX0.0`-`%QX1.1` to the breaker coils and SCADA alarms. Defaults: single-pole dead time 0.8 s, three-pole 1.5 s, reclaim 10 s, one shot.

### MATLAB / GNU Octave line model
```matlab
cd matlab_line_transients
transmission_line_fault_model      % writes one CSV per fault class into generated_waveforms/
```

### Web control center
```bash
cd web_control_center
npx tsc -p .                        # compiles fault_locator_hmi.ts -> fault_locator_hmi.js (already included)
python -m http.server 8000          # open http://localhost:8000/index.html
# auto-trigger the demo fault: http://localhost:8000/index.html?auto=1&fault=AG&km=64.2
python capture_screenshot.py        # headless Chrome (Playwright), writes assets/web_control_center_screenshot.png
```
The HMI runs on a simulated feed (scenario values for the wavelet bars and confidence); in a deployment it would consume the Python engine output.

## 6. Repository layout
```
fpga_dfr_acquisition/   cpp_protection_ied/   plc_auto_recloser/
matlab_line_transients/ python_ai_localization/ web_control_center/ assets/
```

## License

MIT, see [LICENSE](LICENSE). Author: Iliass Kjaja, electrical engineering and automation student. This is a simulation and teaching project, not a certified engineering tool.

## Write-ups

- [Designing an ANSI 21 Distance Relay in C++17](https://iliasskjaja.github.io/articles/ansi21-distance-relay-cpp17.html)
- [Traveling-Wave Fault Location: from Physics to a Machine Learning Pipeline](https://iliasskjaja.github.io/articles/traveling-wave-fault-location.html)
