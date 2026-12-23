const X: u8 = 5;
static S: u8 = if X > 2 { 3 } else { 4 };
fn main() -> u8 { std::hint::black_box(&S); S }
