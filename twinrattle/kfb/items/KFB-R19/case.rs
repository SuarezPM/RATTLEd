fn f<I: Iterator<Item = u8>>(mut i: I) -> u8 { let n = i.size_hint().0 as u8; n * 10 + i.nth(1).unwrap_or(9) }
fn main() -> u8 { let mut a = [1u8, 2, 3].into_iter(); let d: &mut dyn Iterator<Item = u8> = &mut a; f(d) }
