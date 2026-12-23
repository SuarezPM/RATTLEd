#[derive(Clone, Copy)]
struct N([u64; 4]);
const fn make(n: u64) -> N { N([n, n, n, n]) }
const C: N = make(7);
#[inline(never)]
fn p() -> *const N { &C as *const N }
#[inline(never)]
fn clobber(n: u64) -> u64 { let a = std::hint::black_box([n; 64]); a[(n % 64) as usize] }
fn main() -> u8 { let q = p(); clobber(3); unsafe { (*q).0[2] as u8 } }
