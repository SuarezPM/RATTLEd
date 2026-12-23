use std::sync::atomic::{AtomicU8, Ordering::SeqCst};
static LOG: AtomicU8 = AtomicU8::new(0);
struct D(u8);
impl Drop for D { fn drop(&mut self) { LOG.store(LOG.load(SeqCst) * 5 + self.0, SeqCst); } }
fn main() -> u8 { { let a = [D(1), D(2), D(3)]; let [x, ..] = a; drop(x); } LOG.load(SeqCst) }
