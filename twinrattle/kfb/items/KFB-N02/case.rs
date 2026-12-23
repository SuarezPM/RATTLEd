macro_rules! declare { ($x:ident) => { let $x = 3u8; } }
fn main() -> u8 { declare!(y); y }
