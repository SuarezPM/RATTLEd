struct S(u8);
impl Copy for S {}
impl Clone for S { fn clone(&self) -> S { S(2) } }
fn dup<T: Copy>(x: &T) -> T { *x }
fn main() -> u8 { dup(&S(1)).0 }
