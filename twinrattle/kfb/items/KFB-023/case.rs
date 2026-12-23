use std::cell::UnsafeCell;
struct C(UnsafeCell<[u8; 2]>);
unsafe impl Sync for C {}
static S: C = C(UnsafeCell::new([1, 2]));
const V: [u8; 2] = unsafe { *S.0.get() };
fn main() -> u8 { unsafe { (*S.0.get())[0] = 7; } V[0] }
