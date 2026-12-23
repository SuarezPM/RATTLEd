#[derive(Clone)]
struct S<T: Iterator>(T::Item);
fn main() -> u8 { let s: S<std::vec::IntoIter<u8>> = S(3); s.clone().0 }
