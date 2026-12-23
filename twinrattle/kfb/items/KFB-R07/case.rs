fn main() -> u8 { let a = [1u8, 2, 3]; let [_, rest @ ..] = &a; std::mem::size_of_val(&rest) as u8 }
