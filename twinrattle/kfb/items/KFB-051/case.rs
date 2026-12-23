#[inline(never)]
fn f<T>() -> u8 {
    let inner = &const { let b = async { #[allow(unused)] let x: T; }; let n = std::mem::size_of_val(&b); std::mem::forget(b); n };
    let b = async { #[allow(unused)] let x: T; };
    (*inner == std::mem::size_of_val(&b)) as u8
}
fn main() -> u8 { f::<[u64; 20]>() }
