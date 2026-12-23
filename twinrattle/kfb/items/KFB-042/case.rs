struct L;
impl Drop for L { fn drop(&mut self) { println!("drop"); } }
fn run(c: bool) -> u8 {
    let l = L;
    let mut v = 1u8;
    let r = &mut v;
    let mut f = move || { let _k = &l; let x = match c { true => r, false => &0u8 }; *x };
    let n = f();
    println!("after");
    n
}
fn main() -> u8 { run(true) }
