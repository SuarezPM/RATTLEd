const F: &dyn Fn(u8) -> u8 = &|x| x + 1;
fn main() -> u8 { let p: (*const u8, *const [usize; 3]) = unsafe { std::mem::transmute(F) }; unsafe { (*p.1)[1] as u8 } }
