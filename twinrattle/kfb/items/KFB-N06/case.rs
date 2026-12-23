type Pair<T> = (T, T);
fn main() -> u8 { let p: Pair<_> = (Default::default(), 3u8); std::mem::size_of_val(&p) as u8 }
