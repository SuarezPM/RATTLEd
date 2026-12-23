fn main() -> u8 { let mut b = Box::new(String::from("ab")); let s = *b; b = Box::new(String::from("c")); (b.len() + s.len()) as u8 }
