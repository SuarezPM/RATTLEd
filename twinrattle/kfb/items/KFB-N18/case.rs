trait Fun { type R; }
impl<R> Fun for fn() -> R { type R = R; }
type Never = <fn() -> ! as Fun>::R;
fn g(p: *const Never) -> u8 { unsafe { *p } }
fn main() -> u8 { if std::hint::black_box(false) { g(std::ptr::null()) } else { 3 } }
