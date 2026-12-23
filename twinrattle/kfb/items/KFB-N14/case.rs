struct S;
trait P<X> {}
trait Q<X> {}
impl P<u8> for S {}
impl Q<u16> for S {}
trait A<X> { fn n(&self) -> u8; }
trait B { fn n(&self) -> u8; }
impl<X> A<X> for S where S: P<X> + Q<X> { fn n(&self) -> u8 { 1 } }
impl B for &S { fn n(&self) -> u8 { 2 } }
fn main() -> u8 { (&S).n() }
