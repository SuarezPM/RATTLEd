#[inline(never)]
fn f<T>() -> u8 {
    let r = &const { (std::mem::ManuallyDrop::new(async { #[allow(unused)] let x: T; }), 7u8) };
    std::hint::black_box(r).1
}
fn main() -> u8 { f::<[u64; 20]>() }
