const fn five() -> [u64; 4] { [5; 4] }
const C: &[u64; 4] = &five();
#[inline(never)]
fn at() -> usize { C as *const [u64; 4] as usize }
fn main() -> u8 { let a = at(); let b = std::thread::spawn(at).join().unwrap_or(0); (a == b) as u8 }
