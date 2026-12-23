macro_rules! m { () => { 1 } }
mod a {
    pub fn f() -> u8 { m!() }
    macro_rules! m { () => { 2 } }
}
fn main() -> u8 { a::f() }
