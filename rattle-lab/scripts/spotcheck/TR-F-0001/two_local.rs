struct P { a: Box<u64>, b: u64 }
fn addr(p: &P) -> *const u64 { &p.b }
fn main() {
    let p = Box::new(P { a: Box::new(1), b: 42 });
    let q: *const u64 = &p.b;
    let a = p.a;
    let other = Box::new(P { a: Box::new(2), b: 7 });
    println!("{}", unsafe { *q });
    drop((a, other));
}
