fn main() -> u8 { let x = std::hint::black_box(255u8); (x + std::hint::black_box(1)) & 1 }
