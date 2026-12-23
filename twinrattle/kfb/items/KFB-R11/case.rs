macro_rules! is_expression { ($whole:expr) => { 1 }; ($($token:tt)*) => { 0 }; }
macro_rules! takes_block { ($block:block after $($prefix:tt)*) => { is_expression!($($prefix)* $block) }; }
macro_rules! is_dollar_crate { ($crate) => { 1 }; ($token:tt) => { 0 }; () => { is_dollar_crate!($crate) }; }
fn main() -> u8 {
    takes_block!({ 0 } after return) + takes_block!({ 0 } after break) + takes_block!({ 0 } after break 'outer) + takes_block!({ 0 } after 1..)
        + takes_block!({ 0 } after || return) + takes_block!({ 0 } after if ready) + (1 - takes_block!({} after Point)) + (1 - takes_block!({} after Point::<u8>))
        + is_dollar_crate!() + (1 - is_dollar_crate!(crate))
}
