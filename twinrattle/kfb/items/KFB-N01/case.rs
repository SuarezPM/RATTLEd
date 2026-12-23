const fn n(x: usize) -> usize { if x > 2 { 3 } else { 4 } }
fn main() -> u8 { let a = [0u8; n(2)]; a.len() as u8 }
