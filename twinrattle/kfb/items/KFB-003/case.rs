trait Fam { type Of<X>; }
struct No(#[allow(dead_code)] u16);
impl Fam for u8 { type Of<X> = No; }
#[derive(Clone)]
struct S<T: Fam>(T::Of<Box<S<T>>>);
fn main() -> u8 { let s: S<u8> = S(No(1)); #[allow(noop_method_call)] let c = (&s).clone(); std::mem::size_of_val(&c) as u8 }
