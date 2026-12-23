trait Ext<'b> { fn ext(&self, x: &'b u8) -> &'static u8; }
fn widen<F: Fn()>(_f: F, x: &u8) -> &'static u8 {
    fn both<F, G: for<'c> Fn(&'c F, &'c u8) -> &'c u8>(g: G, f: &'static F, x: &'static u8) -> &'static u8 { g(f, x) }
    let g = |_: &_, y| y;
    both(g, Box::leak(Box::new(_f)), x)
}
fn main() -> u8 { let r; { let x = 3u8; r = widen(|| (), &x); } *r }
