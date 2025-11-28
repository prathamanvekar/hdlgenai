module simple_counter(input logic clk, input logic rst, output logic[3:0] out);
  always_ff @(posedge clk or posedge rst) begin
    if (rst) out <= 0;
    else out <= out + 1;
  end
endmodule
