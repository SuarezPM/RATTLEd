trait Bytes: Iterator<Item = u8> {}
impl<I: Iterator<Item = u8>> Bytes for I {}
fn main() -> u8 { let mut a = [5u8].into_iter(); let d: &mut dyn Bytes = &mut a; d.next().unwrap_or(0) }
