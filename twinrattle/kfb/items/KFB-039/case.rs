use std::ops::AddAssign;
struct N(u8);
impl AddAssign<u8> for N { fn add_assign(&mut self, n: u8) { self.0 += n; } }
fn main() -> u8 {
    let (mut a, mut b) = (N(1), N(1));
    let pb = &raw mut b;
    let mut r = &mut a;
    let p = &raw mut r;
    *r += { unsafe { *p = &mut *pb; } 5 };
    a.0 * 10 + b.0
}
