fn main() -> u8 { let x = 4u8; macro_rules! m { () => { x } } m!() }
