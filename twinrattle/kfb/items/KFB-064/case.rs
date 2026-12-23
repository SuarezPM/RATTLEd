fn f<T: Copy>(a: T, b: T) -> bool {
    let mut v = [const { let v: Vec<T> = Vec::with_capacity(4); let g = || 0u8; (v, g) }; 2];
    v[0].0.push(a);
    v[1].0.push(b);
    v[0].0.as_ptr() == v[1].0.as_ptr()
}
fn main() -> u8 { f(1u64, 2) as u8 }
