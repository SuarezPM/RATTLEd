fn needs<T: ?Sized>() -> bool { std::mem::needs_drop::<T>() }
fn main() -> u8 { needs::<[String]>() as u8 }
