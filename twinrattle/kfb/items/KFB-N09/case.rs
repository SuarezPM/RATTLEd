mod m {
    use std::alloc::{GlobalAlloc, Layout, System};
    use std::sync::atomic::{AtomicU8, Ordering::SeqCst};
    pub static SEEN: AtomicU8 = AtomicU8::new(0);
    struct A;
    unsafe impl GlobalAlloc for A {
        unsafe fn alloc(&self, l: Layout) -> *mut u8 { SEEN.store(1, SeqCst); unsafe { System.alloc(l) } }
        unsafe fn dealloc(&self, p: *mut u8, l: Layout) { unsafe { System.dealloc(p, l) } }
    }
    #[global_allocator]
    static G: A = A;
}
fn main() -> u8 { let b = std::hint::black_box(Box::new(5u8)); m::SEEN.load(std::sync::atomic::Ordering::SeqCst) + *b - 5 }
