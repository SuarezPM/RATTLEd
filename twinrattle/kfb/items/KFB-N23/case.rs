trait Get { type A; fn get(&self) -> <Self as Get>::A; }
impl Get for u8 { type A = u8; fn get(&self) -> u8 { *self } }
fn main() -> u8 { let d: &dyn Get<A = u8> = &3u8; d.get() }
