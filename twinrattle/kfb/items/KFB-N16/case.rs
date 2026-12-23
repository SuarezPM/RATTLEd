struct W<T>(T);
trait A { fn n(&self) -> u8; }
trait B { fn n(&self) -> u8; }
impl<T: Iterator<Item = u8> + Iterator<Item = u16>> A for W<T> { fn n(&self) -> u8 { 1 } }
impl<T> B for &W<T> { fn n(&self) -> u8 { 2 } }
fn main() -> u8 { (&W([1u8].into_iter())).n() }
