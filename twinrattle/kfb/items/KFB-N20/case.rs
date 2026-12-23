use std::sync::atomic::{AtomicU8, Ordering::SeqCst};
static LOG: AtomicU8 = AtomicU8::new(0);
struct D(u8);
impl Drop for D { fn drop(&mut self) { LOG.store(LOG.load(SeqCst) * 5 + self.0, SeqCst); } }
fn f<T>(_t: T) {}
fn main() -> u8 { f(D(3)); LOG.load(SeqCst) }
