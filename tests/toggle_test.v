module toggle_test (
    input  wire clk,
    output reg  q
);

    always @(posedge clk)
        q <= ~q;

endmodule