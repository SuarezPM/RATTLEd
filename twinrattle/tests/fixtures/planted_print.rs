// gap:linear seed 4242 (twinrattle/gens/linear.py)
fn say(tag: &str, v: u64) {
    let mut b: Vec<u8> = Vec::new();
    for c in tag.bytes() { b.push(c); }
    b.push(b' ');
    let mut d = [0u8; 20];
    let mut n = 0;
    let mut x = v;
    loop { d[n] = b'0' + (x % 10) as u8; n += 1; x /= 10; if x == 0 { break; } }
    while n > 0 { n -= 1; b.push(d[n]); }
    b.push(b'\n');
    let _ = std::io::write(1, &b);
}

struct L { tag: u32 }

struct Pair { a: L, b: L }

enum E { One(L), Two(L, L), Zero(u32) }

struct D { tag: u32 }

impl Drop for D {
    fn drop(&mut self) {
        say("drop", self.tag as u64);
    }
}

// A linear struct with a `Drop` field: its pattern moves the `L` out and lets the `D` drop at the end of scope.
struct M { l: L, d: D }

fn take(l: L) -> u32 {
    let L { tag } = l;
    say("take", tag as u64);
    tag
}

fn split(p: Pair) -> u32 {
    let Pair { a, b } = p;
    take(b).wrapping_mul(3).wrapping_add(take(a))
}

fn eat(e: E) -> u32 {
    match e {
        E::One(l) => take(l),
        E::Two(x, y) => take(x).wrapping_mul(7).wrapping_add(take(y)),
        E::Zero(n) => n,
    }
}

fn open(m: M) -> u32 {
    let M { l, d } = m;
    say("open", d.tag as u64);
    take(l)
}

fn pass(l: L) -> L {
    say("pass", 0);
    l
}

unsafe fn planted() {}

fn main() -> u8 {
    say("size", std::mem::size_of_val(&planted) as u64);
    let mut total: u32 = 0;
    let v1 = L { tag: 29 };
    let v2 = L { tag: 399 };
    total = total.wrapping_add(eat(E::Two(v2, v1)));
    total = total.wrapping_add(eat(E::Zero(24)));
    let v3 = L { tag: 161 };
    let v4 = L { tag: 587 };
    for i in 0..1u32 { let t = L { tag: i.wrapping_add(27) }; total = total.wrapping_add(take(t)); }
    let v5 = L { tag: 517 };
    let v6 = L { tag: 184 };
    total = total.wrapping_add(split(Pair { a: v3, b: v4 }));
    total = total.wrapping_add(take(v5));
    let v7 = L { tag: 62 };
    if total % 2 == 0 { total = total.wrapping_add(take(v7)); } else { total = total.wrapping_add(take(pass(v7))).wrapping_add(1); }
    let v8 = L { tag: 912 };
    let v9 = L { tag: 529 };
    total = total.wrapping_add(take(v9));
    total = total.wrapping_add(take(v8));
    total = total.wrapping_add(take(v6));
    say("total", total as u64);
    (total % 251) as u8
}
