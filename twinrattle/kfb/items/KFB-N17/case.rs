fn main() -> u8 { let (mut a, b) = (3u8, 4u8); let r = match std::hint::black_box(0) { 0 => &mut a, _ => &b }; *r }
