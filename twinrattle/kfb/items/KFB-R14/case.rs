#[track_caller]
fn line() -> u32 { std::panic::Location::caller().line() }
fn main() -> u8 { line() as u8 }
