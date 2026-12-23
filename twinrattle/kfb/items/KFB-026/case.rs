fn size<T>(_: &[T]) -> u8 { size_of::<T>() as u8 }
struct V<T>(Vec<T>);
impl<T> std::ops::Deref for V<T> { type Target = [T]; fn deref(&self) -> &[T] { &self.0 } }
impl PartialEq<V<u8>> for V<i32> { fn eq(&self, _: &V<u8>) -> bool { true } }
fn main() -> u8 { let a = V(vec![1]); let b = V(vec![1u8]); let _ = a == b; size(&a) }
