trait Name { fn n(&self) -> u8; }
impl Name for &[u8] { fn n(&self) -> u8 { self.len() as u8 } }
impl Name for &u8 { fn n(&self) -> u8 { 1 } }
fn f<T: Name>(x: Option<T>, y: T) -> u8 { x.unwrap_or(y).n() }
fn main() -> u8 { f(None, &[1u8, 2, 3][..]) }
