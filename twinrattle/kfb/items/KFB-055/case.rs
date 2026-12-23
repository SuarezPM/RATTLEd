struct P;
trait Take<N> { fn take(&self, n: N) -> u8; }
impl Take<u64> for P { fn take(&self, _: u64) -> u8 { 8 } }
impl Take<i32> for P { fn take(&self, _: i32) -> u8 { 4 } }
fn f(p: P) -> u8 where P: Take<u64> { p.take(1) }
fn main() -> u8 { f(P) }
