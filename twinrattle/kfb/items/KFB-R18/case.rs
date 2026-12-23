macro_rules! m { ($l:literal) => { 1 }; ($($t:tt)*) => { 2 } }
fn main() -> u8 { m!(-1) }
