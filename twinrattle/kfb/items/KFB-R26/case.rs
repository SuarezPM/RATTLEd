fn main() -> u8 { let (mut x, mut y) = (0u8, 0u8); { let [a, b] = [&mut x, &mut y]; *a = 1; *b = 2; } x + y }
