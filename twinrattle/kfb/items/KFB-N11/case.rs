struct S;
trait A { fn n(&self) -> u8; }
trait B { fn n(&self) -> u8; }
impl A for S where for<'a> &'a mut u8: Copy { fn n(&self) -> u8 { 1 } }
impl B for &S { fn n(&self) -> u8 { 2 } }
fn main() -> u8 { (&S).n() }
