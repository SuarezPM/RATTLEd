struct S;
trait A { fn n(&self) -> u8; }
trait B { fn n(&self) -> u8; }
impl<T> A for (T,) where (T,): A { fn n(&self) -> u8 { 1 } }
impl<T> B for &(T,) { fn n(&self) -> u8 { 2 } }
fn main() -> u8 { (&(S,)).n() }
