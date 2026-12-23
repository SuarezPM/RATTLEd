trait Out { type O; fn out(self: Box<Self>, x: Box<dyn std::any::Any>) -> Option<Self::O>; }
fn id<'a>(x: &'a u8) -> &'a u8 { x }
fn stat<A, R>(_: &A, f: impl Fn(A) -> R + 'static) -> Box<dyn Fn(A) -> R + 'static> { Box::new(f) }
fn make<'a>(x: &'a u8) -> Box<dyn Fn(()) -> &'a u8 + 'static> { let _ = id(x); stat(&(), |()| -> &'a u8 { &0 }) }
fn main() -> u8 { let x = 3u8; *make(&x)(()) + 3 }
