mod q {
    pub struct str(pub u8);
    pub fn f(x: &str) -> u8 { x.0 }
}
fn main() -> u8 { q::f(&q::str(3)) }
