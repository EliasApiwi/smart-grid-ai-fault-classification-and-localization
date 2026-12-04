`timescale 1ns/1ps
// Self-checking testbench: verifies 20 kHz sample cadence (400 samples per 50 Hz cycle),
// no false trigger on the healthy sine, and fault-inception trigger latency < 1 ms.
module tb_dfr_adc_wavelet_core;
    reg clk = 1'b0, rst_n = 1'b0, clear_trig = 1'b0;
    reg signed [11:0] adc_data = 12'sd0;
    wire sample_strobe, detail_valid, fault_trig_out;
    wire signed [15:0] detail_d1;

    dfr_adc_wavelet_core dut (.clk(clk), .rst_n(rst_n), .adc_data(adc_data), .clear_trig(clear_trig),
                              .sample_strobe(sample_strobe), .detail_d1(detail_d1),
                              .detail_valid(detail_valid), .fault_trig_out(fault_trig_out));
    always #10 clk = ~clk;                       // 50 MHz

    real     PI = 3.14159265358979;
    real     t_s;
    integer  sample_idx = 0, strobe_count = 0, errors = 0;
    time     last_strobe = 0, period;
    time     t_incept = 0, t_trig = 0;
    integer  incept_sample = 600;                // 30 ms after start
    reg      incepted = 1'b0, trig_seen = 1'b0;
    real     v;

    // ADC model: updates its output just after every sampling strobe
    always @(posedge sample_strobe) begin
        t_s = sample_idx / 20000.0;
        v = 1000.0 * $sin(2.0 * PI * 50.0 * t_s);
        if (sample_idx >= incept_sample) begin
            // fault: amplitude step plus 3 kHz decaying transient
            v = v + 1500.0 * $sin(2.0 * PI * 3000.0 * (t_s - incept_sample / 20000.0))
                          * $exp(-(t_s - incept_sample / 20000.0) / 0.0012) + 400.0;
            if (!incepted) begin incepted = 1'b1; t_incept = $time; end
        end
        #1 adc_data = $rtoi(v);
        sample_idx = sample_idx + 1;
    end

    // cadence check
    always @(posedge sample_strobe) begin
        strobe_count = strobe_count + 1;
        if (last_strobe != 0) begin
            period = $time - last_strobe;
            if (period != 50000) begin
                errors = errors + 1;
                $display("FAIL: sample period %0t ns, expected 50000 ns", period);
            end
        end
        last_strobe = $time;
    end

    // trigger monitor
    always @(posedge fault_trig_out) begin
        if (!incepted) begin
            errors = errors + 1;
            $display("FAIL: false trigger before fault inception at %0t", $time);
        end else if (!trig_seen) begin
            trig_seen = 1'b1;
            t_trig = $time;
        end
    end

    initial begin
        #100 rst_n = 1'b1;
        #(60_000_000);                            // 60 ms = 3 cycles
        if (strobe_count < 1195 || strobe_count > 1205) begin
            errors = errors + 1;
            $display("FAIL: %0d strobes in 60 ms, expected about 1200 (400 per cycle)", strobe_count);
        end
        if (!trig_seen) begin
            errors = errors + 1;
            $display("FAIL: fault trigger never asserted");
        end else begin
            $display("Trigger latency = %0t ns after inception sample", t_trig - t_incept);
            if ((t_trig - t_incept) >= 1_000_000) begin
                errors = errors + 1;
                $display("FAIL: trigger latency not below 1 ms");
            end
        end
        if (errors == 0) $display("TB PASS: 20 kHz cadence, no false trigger, latency < 1 ms");
        else             $display("TB FAIL: %0d error(s)", errors);
        $finish;
    end
endmodule
