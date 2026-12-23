use std::cell::UnsafeCell;
const C: u8 = { let c = &UnsafeCell::new(0u8); unsafe { *c.get() = 3; *c.get() } };
fn main() -> u8 { C }
