% transmission_line_fault_model.m  (MATLAB R2018+ / GNU Octave 6+)
% 100 km, 225 kV, 50 Hz distributed-parameter line, modal (Clarke) decomposition and Bewley
% lattice traveling-wave model. Generates relay-end currents for 11 fault classes, then
% writes one CSV per run to ./generated_waveforms/.
%   R, L, C per km: positive/negative sequence (aerial) and zero sequence (ground) mode.
clear; clc;
fs = 1e6;                         % 1 MHz traveling-wave simulation rate [Hz]
f0 = 50;  Lkm = 100;
R1 = 0.03;  L1 = 1.02e-3;  C1 = 11.5e-9;      % ohm/km, H/km, F/km (aerial mode)
R0 = 0.20;  L0 = 3.20e-3;  C0 = 7.8e-9;       % zero-sequence (ground) mode
Zc1 = sqrt(L1/C1);  v1 = 1/sqrt(L1*C1);        % surge impedance [ohm], velocity [km/s]
Zc0 = sqrt(L0/C0);  v0 = 1/sqrt(L0*C0);
fprintf('Aerial mode: Zc=%.1f ohm, v=%.3e km/s | Ground mode: Zc=%.1f ohm, v=%.3e km/s\n', Zc1, v1, Zc0, v0);

types = {'Healthy','AG','BG','CG','AB','BC','CA','ABG','BCG','CAG','ABC'};
Zs = 25;  Zr = 40;                              % equivalent source surge terminations [ohm]
gam_s = (Zs - Zc1)/(Zs + Zc1);                  % reflection coeff. at local bus
gam_r = (Zr - Zc1)/(Zr + Zc1);                  % reflection coeff. at remote bus

rng_seed = 1; rand('seed', rng_seed); %#ok<RAND>
outdir = 'generated_waveforms'; if ~exist(outdir, 'dir'), mkdir(outdir); end
t = (0:round(0.04*fs)-1)'/fs;                   % 40 ms window
t_inc = 0.02;                                   % fault inception [s]
Clarke = (1/3) * [1 1 1; 2 -1 -1; 0 sqrt(3) -sqrt(3)];  %#ok<NASGU>

for k = 1:numel(types)
    ft = types{k};
    d   = 1 + 98*rand();                        % fault distance 1..99 km
    ang = 180*rand();                           % inception angle 0..180 deg
    Rf  = 0.1 * (50/0.1)^rand();                % fault resistance 0.1..50 ohm (log-uniform)
    w = 2*pi*f0;
    Vp = 225e3*sqrt(2/3);
    ia = zeros(size(t)); ib = ia; ic = ia;
    % pre-fault load current
    Il = 350*sqrt(2);
    ia = Il*cos(w*t + deg2rad(ang));
    ib = Il*cos(w*t + deg2rad(ang) - 2*pi/3);
    ic = Il*cos(w*t + deg2rad(ang) + 2*pi/3);
    if ~strcmp(ft, 'Healthy')
        idx = faulted_phases(ft);
        % initial wave launched at the fault point: step of -Vf(t_inc)/(2*Zc/...) approximated
        Vf = Vp * abs(sin(deg2rad(ang)));       % pre-fault voltage at the fault instant
        I_launch = Vf / (2*Zc1 + Rf);
        tl = d / v1;                            % one-way delay to local bus [s]
        tr = (Lkm - d) / v1;                    % one-way delay to remote bus [s]
        tw = zeros(size(t));
        % Bewley lattice: first arrival at the local bus, reflection from remote bus returning through
        % the fault point, and the local-bus reflections (up to 6 wavefronts)
        arrivals = [tl,            I_launch;
                    3*tl,          I_launch * gam_s;
                    tl + 2*tr,     I_launch * (1 - Rf/(Rf + 2*Zc1)) * gam_r;
                    3*tl + 2*tr,   I_launch * gam_s * gam_r;
                    5*tl,          I_launch * gam_s^2;
                    tl + 4*tr,     I_launch * gam_r^2];
        for n = 1:size(arrivals,1)
            ts = t_inc + arrivals(n,1);
            tw = tw + arrivals(n,2) * (t >= ts) .* exp(-(t - ts)/2e-4);
        end
        % fundamental-frequency fault current (simple loop model) and decaying DC
        If = Vp / (abs(25 + 1j*2*pi*f0*0.06 + (R1 + 1j*w*L1)*d) + Rf);
        post = (t >= t_inc);
        for p = idx
            ph = [0, -2*pi/3, 2*pi/3];
            fcur = If*post.*cos(w*t + deg2rad(ang) + ph(p) - 1.2) ...
                 - If*cos(deg2rad(ang) + ph(p) - 1.2)*post.*exp(-(t - t_inc)/0.045);
            switch p
                case 1, ia = ia + fcur + tw;
                case 2, ib = ib + fcur + tw;
                case 3, ic = ic + fcur + tw;
            end
        end
    end
    T = [t, ia, ib, ic];
    fname = fullfile(outdir, sprintf('%02d_%s_%.1fkm.csv', k, ft, d));
    dlmwrite(fname, T, 'precision', '%.6g');
    fprintf('%-8s d=%5.1f km  angle=%5.1f deg  Rf=%5.2f ohm -> %s\n', ft, d, ang, Rf, fname);
end

function idx = faulted_phases(ft)
    idx = [];
    if any(ft == 'A'), idx(end+1) = 1; end
    if any(ft == 'B'), idx(end+1) = 2; end
    if any(ft == 'C'), idx(end+1) = 3; end
end
