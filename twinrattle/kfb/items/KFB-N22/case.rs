trait Job: FnOnce() -> u8 {}
impl<F: FnOnce() -> u8> Job for F {}
fn main() -> u8 { let k = std::hint::black_box(3u8); let b: Box<dyn Job<Output = u8>> = Box::new(move || k); b() }
