trait A { fn a(&self) -> u8; }
trait B<X> { fn b(&self) -> u8; }
impl A for bool { fn a(&self) -> u8 { 1 } }
impl B<u8> for bool { fn b(&self) -> u8 { 2 } }
trait T { type Item; fn m<X: A + B<Self::Item>>(x: X) -> u8; }
impl T for () { type Item = u8; fn m<X: B<u8> + A>(x: X) -> u8 { x.a() * 10 + x.b() } }
fn main() -> u8 { <() as T>::m(true) }
