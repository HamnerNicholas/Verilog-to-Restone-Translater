module full_adder (
    input  wire a,
    input  wire b,
    input  wire cin,
    output wire sum,
    output wire cout
);

    wire ab_xor;
    wire ab_and;
    wire cin_and;

    assign ab_xor  = a ^ b;
    assign ab_and  = a & b;
    assign cin_and = ab_xor & cin;

    assign sum  = ab_xor ^ cin;
    assign cout = ab_and | cin_and;

endmodule


module adder_16bit (
    input  wire [15:0] a,
    input  wire [15:0] b,
    input  wire        cin,

    output wire [15:0] sum,
    output wire        cout
);

    wire [16:0] carry;

    assign carry[0] = cin;
    assign cout = carry[16];

    genvar i;

    generate
        for (i = 0; i < 16; i = i + 1) begin : ADDER

            full_adder FA (
                .a    (a[i]),
                .b    (b[i]),
                .cin  (carry[i]),
                .sum  (sum[i]),
                .cout (carry[i+1])
            );

        end
    endgenerate

endmodule