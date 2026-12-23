use std::sync::Mutex;
fn main() { let m = Mutex::new(3u8); println!("{}", *m.lock().unwrap()); println!("{}", std::thread::spawn(|| 4u8).join().unwrap()); }
