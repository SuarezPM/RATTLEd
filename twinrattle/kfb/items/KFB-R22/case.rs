struct T;
impl T { fn f(&self, _: u8) -> u8 { 2 } }
struct D(T);
impl std::ops::Deref for D { type Target = T; fn deref(&self) -> &T { &self.0 } }
impl D { fn f(&self, _: impl Copy) -> u8 { 1 } }
fn main() -> u8 { D(T).f(0u8) }
