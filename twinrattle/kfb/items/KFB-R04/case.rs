macro_rules! show { () => {{ let x = 1u8; format!("{x}") }} }
fn main() -> u8 { let x = 2u8; let s = show!(); s.as_bytes()[0] - 48 + x - 2 }
