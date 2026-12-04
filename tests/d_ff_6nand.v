// Gated D Latch sub-module using primitive NAND gates
module d_latch_gate (
    input  wire d,
    input  wire en,
    output wire q,
    output wire q_bar
);
    wire d_bar;
    wire s_n, r_n;

    not  u_inv  (d_bar, d);
    nand u_nand1(s_n, d, en);
    nand u_nand2(r_n, d_bar, en);
    
    // Cross-coupled NAND SR latch
    nand u_nand3(q, s_n, q_bar);
    nand u_nand4(q_bar, r_n, q);
endmodule

// Positive Edge-Triggered D Flip-Flop (Master-Slave)
module d_ff_gate (
    input  wire clk,
    input  wire d,
    output wire q,
    output wire q_bar
);
    wire clk_bar;
    wire q_master;
    wire q_master_bar; // Unused internal complementary output

    // Invert clock so Master is active on clk = 0, Slave on clk = 1
    not u_clk_inv (clk_bar, clk);

    // Master Latch (captures D when clk is LOW)
    d_latch_gate master_latch (
        .d     (d),
        .en    (clk_bar),
        .q     (q_master),
        .q_bar (q_master_bar)
    );

    // Slave Latch (transfers q_master to Q on rising edge when clk goes HIGH)
    d_latch_gate slave_latch (
        .d     (q_master),
        .en    (clk),
        .q     (q),
        .q_bar (q_bar)
    );
endmodule