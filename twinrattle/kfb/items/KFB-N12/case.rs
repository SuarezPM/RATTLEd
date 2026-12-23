trait Conv<X> { fn c(&self) -> u8; }
impl<T> Conv<u16> for T { fn c(&self) -> u8 { 2 } }
impl Conv<u8> for bool { fn c(&self) -> u8 { 1 } }
fn f<T: Conv<u8>>(t: T) -> u8 { Conv::<_>::c(&t) }
fn main() -> u8 { f(true) }
