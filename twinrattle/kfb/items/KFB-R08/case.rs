struct W<T>(T);
impl<T: Send> W<T> { fn f(&self) -> u8 { 1 } }
trait Other { fn f(&self) -> u8; }
impl<T> Other for W<T> { fn f(&self) -> u8 { 2 } }
fn main() -> u8 { W(std::ptr::null::<u8>()).f() + W(0u8).f() - 1 }
