trait Tr { type A: Copy; }
struct W<T>(T);
impl<T> Tr for W<T> where <W<T> as Tr>::A: Copy { type A = T; }
fn dup<X: Tr>(a: X::A) -> (X::A, X::A) { (a, a) }
fn main() -> u8 { let (a, b) = dup::<W<&mut u8>>(Box::leak(Box::new(1))); *a = 7; *b }
