#[repr(packed)]
struct P(u8, u32);
fn main() -> u8 { std::mem::size_of::<P>() as u8 }
