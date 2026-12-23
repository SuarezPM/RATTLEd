struct S { a: u64, b: u64 }
const BASE: S = S { a: 1, b: 7 };
#[inline(never)]
fn g() -> &'static S { &S { a: 5, ..BASE } }
#[inline(never)]
fn clobber(n: u64) -> u64 { let a = std::hint::black_box([n; 64]); a[(n % 64) as usize] }
fn main() -> u8 { let s = g(); clobber(3); (s.b + s.a - 5) as u8 }
