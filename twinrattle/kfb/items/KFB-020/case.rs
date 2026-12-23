fn go<F: Fn() -> u8>(f: F) -> u8 { f() }
#[inline(never)]
fn call<F: Fn() -> u8>(f: F) -> u8 { (&[go])[0](f) }
fn main() -> u8 { let k = std::hint::black_box(5u8); call(move || k) }
