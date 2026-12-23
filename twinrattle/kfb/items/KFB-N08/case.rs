fn main() -> u8 { std::mem::size_of::<extern "C" fn(u8) -> u8>() as u8 }
