trait Family { type Of<T>; }
impl Family for u8 { type Of<T> = (T, T); }
fn main() -> u8 { std::mem::size_of::<<u8 as Family>::Of<u16>>() as u8 }
