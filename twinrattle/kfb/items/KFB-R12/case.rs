fn less<T: PartialOrd>(a: T, b: T) -> bool { a < b }
fn main() -> u8 { less(1.0f64, 2.0) as u8 }
