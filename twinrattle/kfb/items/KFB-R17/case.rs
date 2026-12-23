use std::sync::Arc;
struct S(u8);
impl S { fn f(self: &Arc<Self>) -> u8 { self.0 } }
fn main() -> u8 { Arc::new(S(1)).f() }
