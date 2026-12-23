trait Once<'a>: FnOnce(&'a u8) -> u8 {}
impl<'a, F: FnOnce(&'a u8) -> u8> Once<'a> for F {}
fn twice<F: for<'a> Once<'a> + Copy>(f: F) -> u8 { f(&0); f(&0) }
fn main() -> u8 { let mut n = 0u8; twice(move |_: &u8| { n += 1; n }) }
