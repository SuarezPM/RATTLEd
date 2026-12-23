struct A(&'static u8);
impl Drop for A { fn drop(&mut self) { println!("drop"); } }
fn run() { let a = A(&1); let f = move || { let _ = *a.0; }; f(); drop(f); println!("closure gone"); }
fn main() -> u8 { run(); 0 }
