async fn g() -> u8 { 3 }
fn send<T: Send>(_: &T) -> u8 { 3 }
fn main() -> u8 { send(&g()) }
