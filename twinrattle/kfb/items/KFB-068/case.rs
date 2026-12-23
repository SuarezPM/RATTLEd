struct S { x: u8, y: u8 }
fn main() -> u8 {
    let mut b = Box::new(S { x: 1, y: 2 });
    let p = &raw mut b;
    let x = &mut b.x;
    *x += 1;
    unsafe { std::mem::forget(std::ptr::replace(p, Box::new(S { x: 10, y: 20 }))); }
    b.y
}
