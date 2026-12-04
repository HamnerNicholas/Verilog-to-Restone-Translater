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

    assign ab_xor = a ^ b;
    assign ab_and = a & b;
    assign cin_and = ab_xor & cin;

    assign sum = ab_xor ^ cin;
    assign cout = ab_and | cin_and;

endmodule