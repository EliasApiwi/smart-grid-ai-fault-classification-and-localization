// dfr_adc_wavelet_core.v : High-speed Digital Fault Recorder channel (IEEE 1364-2005 Verilog)
//  - 50 MHz system clock, synchronous ADC sampling strobe at 20 kHz (2500 clocks) = 400 samples / 50 Hz cycle
//  - Daubechies db4 high-pass (detail, D1 band 5-10 kHz) 8-tap FIR, Q1.15 coefficients
//  - Hardware transient trigger: |detail| above threshold for TRIG_COUNT consecutive samples
// One instance per phase current channel (Ia, Ib, Ic). fault_trig_out latches until clear_trig.
module dfr_adc_wavelet_core #(
    parameter CLK_HZ      = 50_000_000,
    parameter FS_HZ       = 20_000,
    parameter THRESHOLD   = 16'd300,   // detail-coefficient trigger level [ADC counts]
    parameter TRIG_COUNT  = 2,         // consecutive samples above threshold
    parameter WARMUP      = 16         // samples ignored after reset while the FIR fills
)(
    input  wire                clk,
    input  wire                rst_n,
    input  wire signed [11:0]  adc_data,       // 12-bit two's complement, converted on sample_strobe
    input  wire                clear_trig,
    output reg                 sample_strobe,  // 20 kHz sampling tick
    output reg  signed [15:0]  detail_d1,      // db4 high-pass output
    output reg                 detail_valid,
    output reg                 fault_trig_out
);
    localparam integer DIV = CLK_HZ / FS_HZ;   // 2500

    // db4 high-pass analysis filter g[n] = (-1)^n h[7-n], Q1.15
    localparam signed [15:0] G0 = -16'sd347;
    localparam signed [15:0] G1 = -16'sd1078;
    localparam signed [15:0] G2 =  16'sd1011;
    localparam signed [15:0] G3 =  16'sd6129;
    localparam signed [15:0] G4 = -16'sd917;
    localparam signed [15:0] G5 = -16'sd20673;
    localparam signed [15:0] G6 =  16'sd23424;
    localparam signed [15:0] G7 = -16'sd7549;

    reg [15:0] div_cnt;
    reg signed [11:0] x0, x1, x2, x3, x4, x5, x6, x7;   // x0 newest
    reg        strobe_d;
    reg [7:0]  warm_cnt;
    reg [3:0]  over_cnt;

    // sample strobe generator
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            div_cnt <= 16'd0;
            sample_strobe <= 1'b0;
        end else if (div_cnt == DIV - 1) begin
            div_cnt <= 16'd0;
            sample_strobe <= 1'b1;
        end else begin
            div_cnt <= div_cnt + 16'd1;
            sample_strobe <= 1'b0;
        end
    end

    // ADC capture / delay line (synchronous with the strobe)
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            x0 <= 12'sd0; x1 <= 12'sd0; x2 <= 12'sd0; x3 <= 12'sd0;
            x4 <= 12'sd0; x5 <= 12'sd0; x6 <= 12'sd0; x7 <= 12'sd0;
        end else if (sample_strobe) begin
            x0 <= adc_data; x1 <= x0; x2 <= x1; x3 <= x2;
            x4 <= x3; x5 <= x4; x6 <= x5; x7 <= x6;
        end
    end

    // FIR multiply-accumulate (combinational), registered on the cycle after the strobe
    // oldest sample x7 pairs with G0 ... newest x0 pairs with G7
    wire signed [31:0] acc =
          x7 * G0 + x6 * G1 + x5 * G2 + x4 * G3
        + x3 * G4 + x2 * G5 + x1 * G6 + x0 * G7;
    wire signed [31:0] acc_q = acc >>> 15;
    wire signed [15:0] acc_sat = (acc_q >  32'sd32767) ? 16'sd32767 :
                                 (acc_q < -32'sd32768) ? -16'sd32768 : acc_q[15:0];
    wire [15:0] abs_d = acc_sat[15] ? (~acc_sat + 16'd1) : acc_sat;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            strobe_d <= 1'b0; detail_d1 <= 16'sd0; detail_valid <= 1'b0;
        end else begin
            strobe_d <= sample_strobe;
            detail_valid <= strobe_d;
            if (strobe_d) detail_d1 <= acc_sat;
        end
    end

    // hardware transient trigger
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            warm_cnt <= 8'd0; over_cnt <= 4'd0; fault_trig_out <= 1'b0;
        end else begin
            if (clear_trig) begin
                fault_trig_out <= 1'b0; over_cnt <= 4'd0;
            end
            if (strobe_d) begin
                if (warm_cnt < WARMUP) begin
                    warm_cnt <= warm_cnt + 8'd1;
                end else if (abs_d > THRESHOLD) begin
                    if (over_cnt + 4'd1 >= TRIG_COUNT) fault_trig_out <= 1'b1;
                    if (over_cnt != 4'd15) over_cnt <= over_cnt + 4'd1;
                end else begin
                    over_cnt <= 4'd0;
                end
            end
        end
    end
endmodule
