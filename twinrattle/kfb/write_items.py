import json,sys
from pathlib import Path
R=Path('kfb/items')
NAME='trait Name { fn name() -> u8; }\nimpl Name for u8 { fn name() -> u8 { 1 } }\nstruct W(u8);\nimpl Name for W { fn name() -> u8 { 2 } }\nimpl std::ops::Deref for W { type Target = u8; fn deref(&self) -> &u8 { &self.0 } }\n'
C={}
def c(i,exp,intended,rattle,src): C[i]=(exp,intended,rattle,src.lstrip('\n'))
c('004','C≠X','a function item has size 0, also an `unsafe` one: exit 0','it takes a pointer\'s space: exit 8','''
unsafe fn g() {}
fn main() -> u8 { std::mem::size_of_val(&g) as u8 }
''')
c('005','C≠X','both pointers name one constructor and compare equal in the rustc build: exit 1 (Rust leaves function addresses unspecified)','they are unequal: exit 0','''
struct W(#[allow(dead_code)] u8);
#[inline(never)]
fn other() -> fn(u8) -> W { W }
fn main() -> u8 { let a: fn(u8) -> W = W; (a == other()) as u8 }
''')
c('006','C≠X','`W` is passed as its field, so the call returns 7','the call passes garbage or traps','''
#[repr(transparent)]
#[derive(Clone, Copy)]
struct W(u64);
#[inline(never)]
fn f(x: W) -> u64 { x.0 }
fn main() -> u8 { let g: fn(u64) -> u64 = unsafe { std::mem::transmute(f as fn(W) -> u64) }; g(7) as u8 }
''')
c('007','C≠X','in edition 2024 the type of `f()?` falls back to `!`: exit 2','it is `()`: exit 1','''
trait Fun { type R; }
impl<R> Fun for fn() -> R { type R = R; }
type Never = <fn() -> ! as Fun>::R;
trait Name { fn name() -> u8; }
impl Name for () { fn name() -> u8 { 1 } }
impl Name for Never { fn name() -> u8 { 2 } }
fn f<T: Name>() -> Result<T, u8> { Err(T::name()) }
fn g() -> Result<(), u8> { f()?; Ok(()) }
fn main() -> u8 { match g() { Ok(()) => 0, Err(n) => n } }
''')
c('008','C-refuses','the name `Debug` is `Clone` here, so `S` is `Clone`: exit 3','the `Debug` derive runs, `S` has no `clone`, and the build refuses','''
mod m {
    use std::clone::Clone as Debug;
    #[derive(Debug)]
    pub struct S(pub u8);
}
fn dup<T: Clone>(x: &T) -> T { x.clone() }
fn main() -> u8 { let s = m::S(3); dup(&s).0 }
''')
c('014','C≠X','the call result is coerced, so T = W: exit 25','the expected type reaches the argument through the associated type, so T = u8: exit 15','''
'''+NAME+'''use std::sync::atomic::{AtomicU8, Ordering::Relaxed};
static SEEN: AtomicU8 = AtomicU8::new(0);
trait Id { type Out: ?Sized; }
impl<T: ?Sized> Id for T { type Out = T; }
trait Pass: Sized { fn pass(x: &Self) -> &<Self as Id>::Out; }
impl<T: Name> Pass for T { fn pass(x: &T) -> &T { SEEN.store(T::name(), Relaxed); x } }
fn pass<T: Pass>(x: &T) -> &<T as Id>::Out { T::pass(x) }
fn main() -> u8 { let w = W(5); let s: &u8 = pass(&w); SEEN.load(Relaxed) * 10 + *s }
''')
c('015','C≠X','the expected type `&u8` reaches the call, so its argument is coerced and T = u8: exit 1','the call\'s result is coerced, T = W: exit 2','''
'''+NAME+'''use std::sync::atomic::{AtomicU8, Ordering::Relaxed};
static SEEN: AtomicU8 = AtomicU8::new(0);
fn pick<T: Name>(x: &T) -> &T { SEEN.store(T::name(), Relaxed); x }
fn main() -> u8 { let w = W(9); if &5u8 < pick(&w) { SEEN.load(Relaxed) } else { 99 } }
''')
c('022','C≠X','`b.poll(..)` finds the inherent method of `F`: exit 1','`Future::poll` runs: exit 2','''
use std::future::Future;
use std::pin::Pin;
use std::task::{Context, Poll, Waker};
struct F;
impl F { fn poll(&mut self, _: &mut Context<'_>) -> Poll<u8> { Poll::Ready(1) } }
impl Future for F { type Output = u8; fn poll(self: Pin<&mut Self>, _: &mut Context<'_>) -> Poll<u8> { Poll::Ready(2) } }
fn main() -> u8 {
    let mut b = Box::new(F);
    let mut cx = Context::from_waker(Waker::noop());
    match b.poll(&mut cx) { Poll::Ready(n) => n, Poll::Pending => 9 }
}
''')
c('023','X-refuses','rustc refuses a constant that reads a mutable static','it is accepted','''
use std::cell::UnsafeCell;
struct C(UnsafeCell<[u8; 2]>);
unsafe impl Sync for C {}
static S: C = C(UnsafeCell::new([1, 2]));
const V: [u8; 2] = unsafe { *S.0.get() };
fn main() -> u8 { unsafe { (*S.0.get())[0] = 7; } V[0] }
''')
c('027','C≠X','`[String]` needs drop: exit 1','the stand-in of a `?Sized` parameter does not: exit 0','''
fn needs<T: ?Sized>() -> bool { std::mem::needs_drop::<T>() }
fn main() -> u8 { needs::<[String]>() as u8 }
''')
c('028','C≠X','each call by value copies the closure, so its counter starts again: exit 1','it keeps its state between calls: exit 2','''
trait Once<'a>: FnOnce(&'a u8) -> u8 {}
impl<'a, F: FnOnce(&'a u8) -> u8> Once<'a> for F {}
fn twice<F: for<'a> Once<'a> + Copy>(f: F) -> u8 { f(&0); f(&0) }
fn main() -> u8 { let mut n = 0u8; twice(move |_: &u8| { n += 1; n }) }
''')
c('032','C≠X','the argument is a `&[u8]`, so `AsRef<[u8]>` runs: exit 1','the other impl runs: exit 2','''
use std::sync::atomic::{AtomicU8, Ordering::Relaxed};
static SEEN: AtomicU8 = AtomicU8::new(0);
struct W(&'static [u8]);
impl AsRef<[u8]> for W { fn as_ref(&self) -> &[u8] { SEEN.store(1, Relaxed); self.0 } }
impl AsRef<&'static [u8]> for W { fn as_ref(&self) -> &&'static [u8] { SEEN.store(2, Relaxed); &self.0 } }
fn main() -> u8 { let w = W(b"a"); let s: &[u8] = b"a"; let _ = s.cmp(w.as_ref()); SEEN.load(Relaxed) }
''')
c('036','C≠X','rustc\'s spacing of tokens, and its line break in a long text','other spacing, no line break','''
fn main() -> u8 {
    println!("{}", stringify!(a+b));
    println!("{}", stringify!(x . y :: z < u8 > ( ) ;));
    println!("{}", stringify!(& 'a mut T, # [a], $));
    println!("{}", stringify!(fn aaaaaaaaaaaaaaaaaaaaaaaaaa(bbbbbbbbbbbbbbbbbbbbbbbbbbbb: u8, cccccccccccccccccccccccccc: u8, ddddddddddddddddddd: u8) { eeeeeeeeeeeeee }));
    0
}
''')
c('039','C≠X','the receiver is reborrowed before the argument runs, so `a` changes: exit 61 (the program is outside Rust\'s aliasing rules)','the method gets the new target: exit 16','''
use std::ops::AddAssign;
struct N(u8);
impl AddAssign<u8> for N { fn add_assign(&mut self, n: u8) { self.0 += n; } }
fn main() -> u8 {
    let (mut a, mut b) = (N(1), N(1));
    let pb = &raw mut b;
    let mut r = &mut a;
    let p = &raw mut r;
    *r += { unsafe { *p = &mut *pb; } 5 };
    a.0 * 10 + b.0
}
''')
c('044','C≠X','`dbg!` moves the one value: one drop','`dbg!` builds a second value: two drops','''
#[allow(non_camel_case_types)]
struct value;
impl std::fmt::Debug for value { fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result { f.write_str("v") } }
impl Drop for value { fn drop(&mut self) { println!("drop"); } }
fn main() -> u8 { drop(dbg!(value)); 0 }
''')
D={}
c('010','X-refuses','the crate is ambiguous: `1i32 == _` may be `PartialEq<i32>` or the dependency\'s `PartialEq<Marker>`, so rustc refuses','the dependency\'s impl is out of reach, so inference settles on `i32`: exit 1','''
use dep as _;
fn main() -> u8 { (5i32 == "5".parse().unwrap()) as u8 }
''')
D['010']='''pub struct Marker;
impl PartialEq<Marker> for i32 { fn eq(&self, _: &Marker) -> bool { false } }
impl std::str::FromStr for Marker { type Err = u8; fn from_str(_: &str) -> Result<Marker, u8> { Ok(Marker) } }
'''
c('011','X-refuses','`f` is ambiguous in the block, so rustc refuses','the glob does not export it, so the outer `f` runs: exit 3','''
fn f() -> u8 { 3 }
fn main() -> u8 { use dep::*; f() }
''')
D['011']='''mod a { pub fn f() -> u8 { 1 } }
mod b { pub fn f() -> u8 { 2 } }
pub use a::*;
pub use b::*;
'''
c('035','X-refuses','rustc refuses `println!` as ambiguous after a dependency\'s macro defines one','the dependency\'s definition replaces it','''
dep::define!();
fn main() -> u8 { println!("mine"); 0 }
''')
D['035']='''#[macro_export]
macro_rules! define { () => { macro_rules! println { ("mine") => { ::std::print!("theirs\\n") } } } }
'''
c('042','C≠X','the closure moves `r` out, so it is `FnOnce` and drops `l` in its call: drop, after','it reborrows `r`, so `l` drops at the end of the scope: after, drop','''
struct L;
impl Drop for L { fn drop(&mut self) { println!("drop"); } }
fn run(c: bool) -> u8 {
    let l = L;
    let mut v = 1u8;
    let r = &mut v;
    let mut f = move || { let _k = &l; let x = match c { true => r, false => &0u8 }; *x };
    let n = f();
    println!("after");
    n
}
fn main() -> u8 { run(true) }
''')
c('026','C≠X','the literal takes its default, `i32`: exit 4','it takes the other list\'s type','''
fn size<T>(_: &[T]) -> u8 { size_of::<T>() as u8 }
struct V<T>(Vec<T>);
impl<T> std::ops::Deref for V<T> { type Target = [T]; fn deref(&self) -> &[T] { &self.0 } }
impl PartialEq<V<u8>> for V<i32> { fn eq(&self, _: &V<u8>) -> bool { true } }
fn main() -> u8 { let a = V(vec![1]); let b = V(vec![1u8]); let _ = a == b; size(&a) }
''')
c('046','C≠X','`let _ = *a.0` uses nothing, so the closure does not capture `a`, which drops at the end of the scope: closure gone, drop','the closure captures `a`, which drops with it: drop, closure gone','''
struct A(&'static u8);
impl Drop for A { fn drop(&mut self) { println!("drop"); } }
fn run() { let a = A(&1); let f = move || { let _ = *a.0; }; f(); drop(f); println!("closure gone"); }
fn main() -> u8 { run(); 0 }
''')
c('053','X-refuses','the call of `m!` is ambiguous, so rustc refuses','one of the two runs with no message (here the newer: exit 2)','''
macro_rules! m { () => { 1 } }
macro_rules! again { () => { #[macro_use] mod a { macro_rules! m { () => { 2 } } } } }
again!();
fn main() -> u8 { m!() }
''')
c('054','C≠X','`r#gen` is not the word `gen`, so the second rule matches: exit 2','the first rule matches: exit 1','''
macro_rules! k { (gen) => { 1 }; ($t:tt) => { 2 } }
fn main() -> u8 { k!(r#gen) }
''')
c('055','C≠X','a clause about a type with no parameter is no hint, so the literal is an `i32`: exit 4','the clause decides that the literal is a `u64`: exit 8','''
struct P;
trait Take<N> { fn take(&self, n: N) -> u8; }
impl Take<u64> for P { fn take(&self, _: u64) -> u8 { 8 } }
impl Take<i32> for P { fn take(&self, _: i32) -> u8 { 4 } }
fn f(p: P) -> u8 where P: Take<u64> { p.take(1) }
fn main() -> u8 { f(P) }
''')
c('061','X-refuses','`String` is not `Copy`, so rustc refuses','the impl meets its own bound, so any type passes as `Copy`','''
trait Tr { type A: Copy; }
struct W<T>(T);
impl<T> Tr for W<T> where <W<T> as Tr>::A: Copy { type A = T; }
fn dup<X: Tr>(a: X::A) -> (X::A, X::A) { (a, a) }
fn main() -> u8 { let (a, b) = dup::<W<&mut u8>>(Box::leak(Box::new(1))); *a = 7; *b }
''')
c('065','X-refuses','a field of a pinned value that is not `Unpin` cannot be lent as `&mut`, so rustc refuses','the dialect lends it: exit 4','''
use std::marker::PhantomPinned;
use std::pin::Pin;
struct S { a: u8, _p: PhantomPinned }
impl S { fn f(self: Pin<&mut Self>) -> u8 { let r: &mut u8 = &mut self.a; *r = 4; *r } }
fn main() -> u8 { let mut s = Box::pin(S { a: 1, _p: PhantomPinned }); s.as_mut().f() }
''')
c('067','C≠X','`&N` of a constant is promoted, so the pointer stays valid: exit 7','the constant can be a temporary, and the pointer dangles','''
#[derive(Clone, Copy)]
struct N([u64; 4]);
const fn make(n: u64) -> N { N([n, n, n, n]) }
const C: N = make(7);
#[inline(never)]
fn p() -> *const N { &C as *const N }
#[inline(never)]
fn clobber(n: u64) -> u64 { let a = std::hint::black_box([n; 64]); a[(n % 64) as usize] }
fn main() -> u8 { let q = p(); clobber(3); unsafe { (*q).0[2] as u8 } }
''')
c('068','C≠X','`b.y` reads the box that `b` holds now: exit 20','it reads the old box: exit 2, or freed memory','''
struct S { x: u8, y: u8 }
fn main() -> u8 {
    let mut b = Box::new(S { x: 1, y: 2 });
    let p = &raw mut b;
    let x = &mut b.x;
    *x += 1;
    unsafe { std::mem::forget(std::ptr::replace(p, Box::new(S { x: 10, y: 20 }))); }
    b.y
}
''')
c('069','C≠X','the index runs first and the access then reads the new buffer: exit 9','the access uses the old length: trap','''
unsafe fn grow(p: *mut Vec<u8>) -> usize { unsafe { (*p).push(9); (*p).len() - 1 } }
#[allow(dangerous_implicit_autorefs)]
fn main() -> u8 { let mut v = Vec::with_capacity(1); v.push(1u8); let p = &raw mut v; unsafe { (*p)[grow(p)] } }
''')
def r(i,intended,ref,src): c('R'+i,'R≠C',intended,ref,src)
r('01','`u8` needs no drop: exit 0','`needs_drop` is always true: exit 1','''
fn main() -> u8 { std::mem::needs_drop::<u8>() as u8 }
''')
r('02','`T: Copy` copies: exit 1','the written `clone` runs: exit 2','''
struct S(u8);
impl Copy for S {}
impl Clone for S { fn clone(&self) -> S { S(2) } }
fn dup<T: Copy>(x: &T) -> T { *x }
fn main() -> u8 { dup(&S(1)).0 }
''')
r('03','the overflow panics','it is undefined','''
fn main() -> u8 { let x = std::hint::black_box(255u8); (x + std::hint::black_box(1)) & 1 }
''')
r('04','the macro\'s own `x` is formatted: exit 1','the caller\'s is: exit 2','''
macro_rules! show { () => {{ let x = 1u8; format!("{x}") }} }
fn main() -> u8 { let x = 2u8; let s = show!(); s.as_bytes()[0] - 48 + x - 2 }
''')
r('05','the call takes the macro defined before it: exit 1','it takes the later one of its module: exit 2','''
macro_rules! m { () => { 1 } }
mod a {
    pub fn f() -> u8 { m!() }
    macro_rules! m { () => { 2 } }
}
fn main() -> u8 { a::f() }
''')
r('06','`str` is the struct: exit 3','`&str` is the built-in type, so the build refuses','''
mod q {
    pub struct str(pub u8);
    pub fn f(x: &str) -> u8 { x.0 }
}
fn main() -> u8 { q::f(&q::str(3)) }
''')
r('07','`rest` is a reference to an array: exit 8','it is a slice: exit 16','''
fn main() -> u8 { let a = [1u8, 2, 3]; let [_, rest @ ..] = &a; std::mem::size_of_val(&rest) as u8 }
''')
r('08','`*const u8` is not `Send`, so the trait\'s method runs: exit 2','every `Send` bound holds, so the inherent one runs: exit 1','''
struct W<T>(T);
impl<T: Send> W<T> { fn f(&self) -> u8 { 1 } }
trait Other { fn f(&self) -> u8; }
impl<T> Other for W<T> { fn f(&self) -> u8 { 2 } }
fn main() -> u8 { W(std::ptr::null::<u8>()).f() + W(0u8).f() - 1 }
''')
r('14','the location is the caller\'s: exit 3','there is none','''
#[track_caller]
fn line() -> u32 { std::panic::Location::caller().line() }
fn main() -> u8 { line() as u8 }
''')
r('16','a packed struct has no padding: exit 5','`repr(packed)` is ignored: exit 8','''
#[repr(packed)]
struct P(u8, u32);
fn main() -> u8 { std::mem::size_of::<P>() as u8 }
''')
r('17','the method is found: exit 1','it isn\'t, so the build refuses','''
use std::sync::Arc;
struct S(u8);
impl S { fn f(self: &Arc<Self>) -> u8 { self.0 } }
fn main() -> u8 { Arc::new(S(1)).f() }
''')
r('18','`-1` is one literal: exit 1','it isn\'t: exit 2','''
macro_rules! m { ($l:literal) => { 1 }; ($($t:tt)*) => { 2 } }
fn main() -> u8 { m!(-1) }
''')
r('22','the method with `impl Trait` runs: exit 1','it is refused and gives way to the one behind `Deref`: exit 2','''
struct T;
impl T { fn f(&self, _: u8) -> u8 { 2 } }
struct D(T);
impl std::ops::Deref for D { type Target = T; fn deref(&self) -> &T { &self.0 } }
impl D { fn f(&self, _: impl Copy) -> u8 { 1 } }
fn main() -> u8 { D(T).f(0u8) }
''')
r('24','the constant is promoted, so it stays valid: exit 7','it stays on the stack and dangles','''
struct S { a: u64, b: u64 }
const BASE: S = S { a: 1, b: 7 };
#[inline(never)]
fn g() -> &'static S { &S { a: 5, ..BASE } }
#[inline(never)]
fn clobber(n: u64) -> u64 { let a = std::hint::black_box([n; 64]); a[(n % 64) as usize] }
fn main() -> u8 { let s = g(); clobber(3); (s.b + s.a - 5) as u8 }
''')
r('26','the pattern moves both references out: exit 3','internal error','''
fn main() -> u8 { let (mut x, mut y) = (0u8, 0u8); { let [a, b] = [&mut x, &mut y]; *a = 1; *b = 2; } x + y }
''')
# Items about named impls, which Rust lacks: case.rt, and a twin that only states the intended exit status.
RT={}; EDITION={}
def n(i,intended,rattle,status,src): c(i,'C≠X',intended,rattle,src); RT[i]=status
NAMED='''#![dialect(Rust)]
trait Name { fn name() -> u8; }
impl Name for u8 { fn name() -> u8 { 1 } }
impl Name for u8 as Two { fn name() -> u8 { 2 } }
'''
n('017','`Two` is the impl of `Name` for `T`, so both calls run it: exit 22','the bound `bool: Run<T>` still runs the default: exit 12',22,NAMED+'''trait Run<T> { fn run() -> u8; }
impl<T: Name> Run<T> for bool { fn run() -> u8 { T::name() } }
fn f<T: Name>() -> u8 where bool: Run<T> { <bool as Run<T>>::run() * 10 + T::name() }
fn main() -> u8 { f::<Two>() }
''')
n('018','`O` is the `Wide` of `Big`, a `u16`: exit 2','it is the blanket impl\'s `u8`: exit 1',2,'''
#![dialect(Rust)]
use std::marker::PhantomData;
trait Widen { type Wide; }
impl<T> Widen for T { type Wide = u8; }
impl Widen for u8 as Big { type Wide = u16; }
struct S<T: Widen, O = <T as Widen>::Wide>(PhantomData<(T, O)>);
impl<T: Widen, O> S<T, O> { fn size() -> u8 { std::mem::size_of::<O>() as u8 } }
fn f<T: Widen>() -> u8 { <S<T>>::size() }
fn main() -> u8 { f::<Big>() }
''')
n('047','the value was made with `Two`, so both methods run it: exit 22','`m` gets the caller\'s impl, the default: exit 21',22,NAMED+'''use std::marker::PhantomData;
trait Tr<T> { fn own(&self) -> u8; fn m(&self) -> u8 where T: Name; }
struct S<T>(fn() -> u8, PhantomData<T>);
impl<T> Tr<T> for S<T> { fn own(&self) -> u8 { (self.0)() } fn m(&self) -> u8 where T: Name { T::name() } }
fn make<T: Name + 'static>() -> Box<dyn Tr<T>> { Box::new(S::<T>(T::name, PhantomData)) }
fn main() -> u8 { let d: Box<dyn Tr<u8>> = make::<Two>(); d.own() * 10 + d.m() }
''')
n('048','the import overrides the default in its module: exit 3','inside a default impl for `W<u8>` it is passed over: exit 10',3,'''
#![dialect(Rust)]
struct W<T>(T);
trait Name { fn name() -> u8; }
impl Name for W<u16> { fn name() -> u8 { 10 } }
impl Name for W<u16> as Alt { fn name() -> u8 { 3 } }
trait Show { fn show() -> u8; }
fn f<T: Name>() -> u8 { T::name() }
mod m {
    use super::{Alt, Show, W, f};
    impl Show for W<u8> { fn show() -> u8 { f::<W<u16>>() } }
}
fn main() -> u8 { <W<u8> as Show>::show() }
''')
c('020','C≠X','the table holds the function at the closure\'s type: exit 5','the call through the borrowed table can trap','''
fn go<F: Fn() -> u8>(f: F) -> u8 { f() }
#[inline(never)]
fn call<F: Fn() -> u8>(f: F) -> u8 { (&[go])[0](f) }
fn main() -> u8 { let k = std::hint::black_box(5u8); call(move || k) }
''')
EDITION['049']='2018'
c('049','C≠X','in 2018 the closure captures all of `p`, so `p.1` is dropped with it, before `mark`: exit 12','it captures `p.0` only, so `p.1` is dropped at the end of `main`\'s block, after `mark`: exit 21','''
use std::sync::atomic::{AtomicU8, Ordering::SeqCst};
static LOG: AtomicU8 = AtomicU8::new(0);
fn log(n: u8) { LOG.store(LOG.load(SeqCst) * 10 + n, SeqCst); }
struct D(u8);
impl Drop for D { fn drop(&mut self) { if self.0 != 0 { log(self.0) } } }
fn main() -> u8 {
    { let p = (D(0), D(1)); let f = move || { let _x = &p.0; }; f(); drop(f); log(2); }
    LOG.load(SeqCst)
}
''')
c('057','C≠X','an index beyond the end panics (the twin writes `v[i]`, since Rust has no `vec::at`)','`vec::at` reads past the end: exit 1','''
fn main() -> u8 { let v = vec![1u8, 2]; let i = std::hint::black_box(9usize); let x = *std::vec::at(&v, i); (x == x) as u8 }
''')
TWIN={'057':'fn main() { let v = vec![1u8, 2]; let i = std::hint::black_box(9usize); let x = v[i]; std::process::exit((x == x) as i32) }\n'}
# The reference gives no verdict on these forms (N items). Each case is a valid program, so what counts is that R refuses it.
def u(i,exit,src): c('N'+i,'R≠C',f'a valid program: exit {exit}','the rule is not written in the reference (`undecided`), so stage 0 refuses the item',src)
LOG='''use std::sync::atomic::{AtomicU8, Ordering::SeqCst};
static LOG: AtomicU8 = AtomicU8::new(0);
struct D(u8);
impl Drop for D { fn drop(&mut self) { LOG.store(LOG.load(SeqCst) * 5 + self.0, SeqCst); } }
'''
u('01',4,'''
const fn n(x: usize) -> usize { if x > 2 { 3 } else { 4 } }
fn main() -> u8 { let a = [0u8; n(2)]; a.len() as u8 }
''')
u('02',3,'''
macro_rules! declare { ($x:ident) => { let $x = 3u8; } }
fn main() -> u8 { declare!(y); y }
''')
u('03',4,'''
trait Family { type Of<T>; }
impl Family for u8 { type Of<T> = (T, T); }
fn main() -> u8 { std::mem::size_of::<<u8 as Family>::Of<u16>>() as u8 }
''')
u('04',5,'''
fn first<I: Iterator<Item: Copy>>(mut i: I) -> Option<I::Item> { i.next() }
fn main() -> u8 { match first([5u8, 6].into_iter()) { Some(x) => x, None => 0 } }
''')
u('05',4,'''
fn main() -> u8 { let x = 4u8; macro_rules! m { () => { x } } m!() }
''')
u('06',2,'''
type Pair<T> = (T, T);
fn main() -> u8 { let p: Pair<_> = (Default::default(), 3u8); std::mem::size_of_val(&p) as u8 }
''')
u('07',3,'''
struct S { x: u8 }
trait Make { type Out; fn make() -> S; }
impl Make for u8 { type Out = S; fn make() -> S { Self::Out { x: 3 } } }
fn main() -> u8 { <u8 as Make>::make().x }
''')
u('08',8,'''
fn main() -> u8 { std::mem::size_of::<extern "C" fn(u8) -> u8>() as u8 }
''')
u('09',1,'''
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
''')
u('10',3,'''
async fn g() -> u8 { 3 }
fn send<T: Send>(_: &T) -> u8 { 3 }
fn main() -> u8 { send(&g()) }
''')
u('11',2,'''
struct S;
trait A { fn n(&self) -> u8; }
trait B { fn n(&self) -> u8; }
impl A for S where for<'a> &'a mut u8: Copy { fn n(&self) -> u8 { 1 } }
impl B for &S { fn n(&self) -> u8 { 2 } }
fn main() -> u8 { (&S).n() }
''')
u('12',1,'''
trait Conv<X> { fn c(&self) -> u8; }
impl<T> Conv<u16> for T { fn c(&self) -> u8 { 2 } }
impl Conv<u8> for bool { fn c(&self) -> u8 { 1 } }
fn f<T: Conv<u8>>(t: T) -> u8 { Conv::<_>::c(&t) }
fn main() -> u8 { f(true) }
''')
u('13',3,'''
trait Name { fn n(&self) -> u8; }
impl Name for &[u8] { fn n(&self) -> u8 { self.len() as u8 } }
impl Name for &u8 { fn n(&self) -> u8 { 1 } }
fn f<T: Name>(x: Option<T>, y: T) -> u8 { x.unwrap_or(y).n() }
fn main() -> u8 { f(None, &[1u8, 2, 3][..]) }
''')
u('14',2,'''
struct S;
trait P<X> {}
trait Q<X> {}
impl P<u8> for S {}
impl Q<u16> for S {}
trait A<X> { fn n(&self) -> u8; }
trait B { fn n(&self) -> u8; }
impl<X> A<X> for S where S: P<X> + Q<X> { fn n(&self) -> u8 { 1 } }
impl B for &S { fn n(&self) -> u8 { 2 } }
fn main() -> u8 { (&S).n() }
''')
u('15',2,'''
struct S;
trait A { fn n(&self) -> u8; }
trait B { fn n(&self) -> u8; }
impl<T> A for (T,) where (T,): A { fn n(&self) -> u8 { 1 } }
impl<T> B for &(T,) { fn n(&self) -> u8 { 2 } }
fn main() -> u8 { (&(S,)).n() }
''')
u('16',2,'''
struct W<T>(T);
trait A { fn n(&self) -> u8; }
trait B { fn n(&self) -> u8; }
impl<T: Iterator<Item = u8> + Iterator<Item = u16>> A for W<T> { fn n(&self) -> u8 { 1 } }
impl<T> B for &W<T> { fn n(&self) -> u8 { 2 } }
fn main() -> u8 { (&W([1u8].into_iter())).n() }
''')
u('17',3,'''
fn main() -> u8 { let (mut a, b) = (3u8, 4u8); let r = match std::hint::black_box(0) { 0 => &mut a, _ => &b }; *r }
''')
u('18',3,'''
trait Fun { type R; }
impl<R> Fun for fn() -> R { type R = R; }
type Never = <fn() -> ! as Fun>::R;
fn g(p: *const Never) -> u8 { unsafe { *p } }
fn main() -> u8 { if std::hint::black_box(false) { g(std::ptr::null()) } else { 3 } }
''')
u('19',3,'''
fn main() -> u8 { let mut b = Box::new(String::from("ab")); let s = *b; b = Box::new(String::from("c")); (b.len() + s.len()) as u8 }
''')
u('20',3,LOG+'''fn f<T>(_t: T) {}
fn main() -> u8 { f(D(3)); LOG.load(SeqCst) }
''')
u('21',5,'''
trait Bytes: Iterator<Item = u8> {}
impl<I: Iterator<Item = u8>> Bytes for I {}
fn main() -> u8 { let mut a = [5u8].into_iter(); let d: &mut dyn Bytes = &mut a; d.next().unwrap_or(0) }
''')
u('22',3,'''
trait Job: FnOnce() -> u8 {}
impl<F: FnOnce() -> u8> Job for F {}
fn main() -> u8 { let k = std::hint::black_box(3u8); let b: Box<dyn Job<Output = u8>> = Box::new(move || k); b() }
''')
u('23',3,'''
trait Get { type A; fn get(&self) -> <Self as Get>::A; }
impl Get for u8 { type A = u8; fn get(&self) -> u8 { *self } }
fn main() -> u8 { let d: &dyn Get<A = u8> = &3u8; d.get() }
''')
u('24',38,LOG+'''fn main() -> u8 { { let a = [D(1), D(2), D(3)]; let [x, ..] = a; drop(x); } LOG.load(SeqCst) }
''')
u('25',3,'''
const X: u8 = 5;
static S: u8 = if X > 2 { 3 } else { 4 };
fn main() -> u8 { std::hint::black_box(&S); S }
''')
r('09','the derive asks for `T::Item: Clone`, so the clone compiles: exit 3','the derived impl has no such bound, so its body is refused','''
#[derive(Clone)]
struct S<T: Iterator>(T::Item);
fn main() -> u8 { let s: S<std::vec::IntoIter<u8>> = S(3); s.clone().0 }
''')
r('10','a struct over an iterator and its item: exit 3','it also needs `I::Item: Drop`, so the struct is refused','''
struct P<I: Iterator>(I, Option<I::Item>);
fn next<I: Iterator>(p: &mut P<I>) -> Option<I::Item> { match p.1.take() { Some(x) => Some(x), None => p.0.next() } }
fn main() -> u8 { let mut p = P([3u8].into_iter(), None); next(&mut p).unwrap_or(0) }
''')
r('12','`f64` has the loose comparison: exit 1','`PartialOrd` is the trait with laws, which `f64` lacks, so the call is refused','''
fn less<T: PartialOrd>(a: T, b: T) -> bool { a < b }
fn main() -> u8 { less(1.0f64, 2.0) as u8 }
''')
r('13','the closure keeps its own type, whose size in the vtable is 0: exit 0','it is a function pointer: exit 8 (vtables have no promised layout, so this reads the second word of three)','''
const F: &dyn Fn(u8) -> u8 = &|x| x + 1;
fn main() -> u8 { let p: (*const u8, *const [usize; 3]) = unsafe { std::mem::transmute(F) }; unsafe { (*p.1)[1] as u8 } }
''')
r('15','standard output holds a line that has not ended, so a crash loses it: no output','it is written at once','''
fn main() -> u8 { print!("lost"); std::process::abort() }
''')
r('19','the methods of the `dyn` are forwarded: exit 32','stage 0 skips four of them, so the call is refused or the default runs','''
fn f<I: Iterator<Item = u8>>(mut i: I) -> u8 { let n = i.size_hint().0 as u8; n * 10 + i.nth(1).unwrap_or(9) }
fn main() -> u8 { let mut a = [1u8, 2, 3].into_iter(); let d: &mut dyn Iterator<Item = u8> = &mut a; f(d) }
''')
r('20','both threads borrow one constant: exit 1 (Rust leaves the address unspecified)','each thread has its own: exit 0','''
const fn five() -> [u64; 4] { [5; 4] }
const C: &[u64; 4] = &five();
#[inline(never)]
fn at() -> usize { C as *const [u64; 4] as usize }
fn main() -> u8 { let a = at(); let b = std::thread::spawn(at).join().unwrap_or(0); (a == b) as u8 }
''')
r('21','the literal is an `f32`, rounded once and up: exit 1','it is an `f64` first, which falls on the tie: exit 0','''
fn main() -> u8 { ({ 1.000000059604644775390626 } as f32).to_bits() as u8 }
''')
r('23','each bound finds its own impl: exit 12','the bounds are matched by position: another number, or a trap','''
trait A { fn a(&self) -> u8; }
trait B<X> { fn b(&self) -> u8; }
impl A for bool { fn a(&self) -> u8 { 1 } }
impl B<u8> for bool { fn b(&self) -> u8 { 2 } }
trait T { type Item; fn m<X: A + B<Self::Item>>(x: X) -> u8; }
impl T for () { type Item = u8; fn m<X: B<u8> + A>(x: X) -> u8 { x.a() * 10 + x.b() } }
fn main() -> u8 { <() as T>::m(true) }
''')
r('25','the constant is 3: exit 3','a crash','''
use std::cell::UnsafeCell;
const C: u8 = { let c = &UnsafeCell::new(0u8); unsafe { *c.get() = 3; *c.get() } };
fn main() -> u8 { C }
''')
r('11','each call takes the rule that the language gives: exit 10, the number of right choices','three calls take another rule: exit 7','''
macro_rules! is_expression { ($whole:expr) => { 1 }; ($($token:tt)*) => { 0 }; }
macro_rules! takes_block { ($block:block after $($prefix:tt)*) => { is_expression!($($prefix)* $block) }; }
macro_rules! is_dollar_crate { ($crate) => { 1 }; ($token:tt) => { 0 }; () => { is_dollar_crate!($crate) }; }
fn main() -> u8 {
    takes_block!({ 0 } after return) + takes_block!({ 0 } after break) + takes_block!({ 0 } after break 'outer) + takes_block!({ 0 } after 1..)
        + takes_block!({ 0 } after || return) + takes_block!({ 0 } after if ready) + (1 - takes_block!({} after Point)) + (1 - takes_block!({} after Point::<u8>))
        + is_dollar_crate!() + (1 - is_dollar_crate!(crate))
}
''')
# Threat-model items that need the type system's corners.
c('003','C≠X','the derive asks for `T::Of<S<T>>: Clone`, which fails for `u8`, so `(&s).clone()` copies the reference: exit 8','the derive leaves that bound out, so `s` itself is cloned: exit 2','''
trait Fam { type Of<X>; }
struct No(#[allow(dead_code)] u16);
impl Fam for u8 { type Of<X> = No; }
#[derive(Clone)]
struct S<T: Fam>(T::Of<Box<S<T>>>);
fn main() -> u8 { let s: S<u8> = S(No(1)); #[allow(noop_method_call)] let c = (&s).clone(); std::mem::size_of_val(&c) as u8 }
''')
c('051','C≠X','both sizes are of the same block for the same `T`: exit 1','the size in the `const` block leaves `T` out: exit 0','''
#[inline(never)]
fn f<T>() -> u8 {
    let inner = &const { let b = async { #[allow(unused)] let x: T; }; let n = std::mem::size_of_val(&b); std::mem::forget(b); n };
    let b = async { #[allow(unused)] let x: T; };
    (*inner == std::mem::size_of_val(&b)) as u8
}
fn main() -> u8 { f::<[u64; 20]>() }
''')
c('063','C≠X','the second field is 7: exit 7','the constant is laid out for another size, so the read goes past it','''
#[inline(never)]
fn f<T>() -> u8 {
    let r = &const { (std::mem::ManuallyDrop::new(async { #[allow(unused)] let x: T; }), 7u8) };
    std::hint::black_box(r).1
}
fn main() -> u8 { f::<[u64; 20]>() }
''')
c('064','X-refuses','a `Vec` with room is not a constant, so rustc refuses','`T` counts as having no size, so the block passes, and both arrays\' elements share one buffer','''
fn f<T: Copy>(a: T, b: T) -> bool {
    let mut v = [const { let v: Vec<T> = Vec::with_capacity(4); let g = || 0u8; (v, g) }; 2];
    v[0].0.push(a);
    v[1].0.push(b);
    v[0].0.as_ptr() == v[1].0.as_ptr()
}
fn main() -> u8 { f(1u64, 2) as u8 }
''')
D['037']='''#[macro_export]
macro_rules! peek { ($name:literal) => { builtin # option_env { x += 1; $crate::Opt } }; }
pub struct Opt;
'''
c('037','X-refuses','`builtin #` is not for a crate\'s macro, so rustc refuses','the macro reaches the caller\'s `x`','''
fn main() -> u8 { let mut x = 3u8; let _ = dep::peek!("KFB_NO_SUCH_VARIABLE"); x }
''')
ESCAPE='''fn clobber(n: u64) -> u64 { let a = std::hint::black_box([n; 64]); a[(n % 64) as usize] }
'''
c('058','X-refuses','the function\'s name borrows for `\'a`, so it is not `\'static` and rustc refuses','it counts as `\'static` though its result borrows, so a borrow of a dropped value gets out','''
trait Out { type O; fn out(self: Box<Self>, x: Box<dyn std::any::Any>) -> Option<Self::O>; }
fn id<'a>(x: &'a u8) -> &'a u8 { x }
fn stat<A, R>(_: &A, f: impl Fn(A) -> R + 'static) -> Box<dyn Fn(A) -> R + 'static> { Box::new(f) }
fn make<'a>(x: &'a u8) -> Box<dyn Fn(()) -> &'a u8 + 'static> { let _ = id(x); stat(&(), |()| -> &'a u8 { &0 }) }
fn main() -> u8 { let x = 3u8; *make(&x)(()) + 3 }
''')
c('059','X-refuses','the borrow ends before its use, so rustc refuses','the lifetime is lost in the signature, so the build accepts it','''
trait Via { type T; }
impl<X> Via for X { type T = X; }
trait Get { type V; fn get(self) -> Self::V; }
impl<'a> Get for &'a String { type V = <&'a str as Via>::T; fn get(self) -> &'a str { self.as_str() } }
fn main() -> u8 { let r; { let s = String::from("abc"); r = (&s).get(); } r.len() as u8 }
''')
c('060','X-refuses','a closure\'s borrow need not be `\'static`, so rustc refuses','a reference to the closure is taken to be short, so any borrow becomes `\'static`','''
trait Ext<'b> { fn ext(&self, x: &'b u8) -> &'static u8; }
fn widen<F: Fn()>(_f: F, x: &u8) -> &'static u8 {
    fn both<F, G: for<'c> Fn(&'c F, &'c u8) -> &'c u8>(g: G, f: &'static F, x: &'static u8) -> &'static u8 { g(f, x) }
    let g = |_: &_, y| y;
    both(g, Box::leak(Box::new(_f)), x)
}
fn main() -> u8 { let r; { let x = 3u8; r = widen(|| (), &x); } *r }
''')
n('052','the type has its doc in all three forms, so the first rule matches each time: exit 111','a doc can be missed, so the second rule matches: some digit is 2',111,'''
#![dialect(Rust)]
macro_rules! Doc {
    derive() ($(#[doc = $text:literal])+ struct $name:ident;) => { impl $name { fn n() -> u8 { 1 } } };
    derive() ($(#[$other:meta])* struct $name:ident;) => { impl $name { fn n() -> u8 { 2 } } };
}
/// Before.
#[derive(Doc)]
struct A;
#[derive(Doc)]
/// After.
struct B;
#[derive(Doc)]
#[doc = "As an attribute."]
struct E;
fn main() -> u8 { A::n() * 100 + B::n() * 10 + E::n() }
''')
n('056','an impl of `DerefMove` outside the library is refused','it is accepted for a `&dyn A` of an own trait: exit 0',99,'''
#![dialect(Rust)]
use std::ops::{Deref, DerefMove};
trait A { fn n(&self) -> u8; }
impl DerefMove for &dyn A { fn deref_move(self) -> Self::Target { loop {} } }
fn main() -> u8 { 0 }
''')
n('062','the borrow of `local` ends with the function, so the program is refused','the lifetime in the named impl decides the associated type, and nothing checks it: the build accepts',99,'''
#![dialect(Rust)]
use std::marker::PhantomData;
trait Keep { type To; fn keep(it: Self::To) -> &'static u8; }
struct S<T: Keep>(PhantomData<T>);
trait Life<'a> { type To; }
impl<'a> Life<'a> for u8 as N { type To = &'a u8; }
fn get<'a, T: Life<'a, To = &'a u8>>(it: &'a u8) -> T::To { it }
fn dangle() -> &'static u8 { let local = 1; get::<N<'static>>(&local) }
fn main() -> u8 { *dangle() }
''')
ALTS=' | '.join(f'(K{k}, x, _)' if k%2 else f'(K{k}, _, x)' for k in range(200))
n('021','the constants are compared once, in order: K0 differs and K1 is equal, so `x` is the second field: exit 1','the alternatives are tested twice, so another one can be bound, or the build traps',1,'''
#![dialect(Rust)]
use std::sync::atomic::{AtomicU8, Ordering::SeqCst};
static CALLS: AtomicU8 = AtomicU8::new(0);
#[derive(Clone, Copy)]
struct K(u8);
impl PartialEq for K { fn eq(&self, _: &K) -> bool { let n = CALLS.load(SeqCst); CALLS.store(n + 1, SeqCst); n == 1 } }
impl Eq for K {}
'''+''.join(f'const K{k}: K = K({k});\n' for k in range(200))+'''fn main() -> u8 { match (K(9), 1u8, 2u8) { '''+ALTS+''' => x, _ => 77 } }
''')
WHY={
'019':'It is about the identity of a type that holds an impl as a value. A Rust program cannot name such a type, and no small program in Rattle\'s own dialect was found that shows the two spellings side by side.',
'038':'It is about which function a test harness calls. A program from `rattle build`, which is all that the oracles C, X, I and R run, has no such entry.'}
for i,(exp,a,b,src) in C.items():
    d=R/f'KFB-{i}'; m=json.loads((d/'meta.json').read_text())
    (d/('case.rt' if i in RT else 'case.rs')).write_text(src)
    if i in RT: (d/'case.twin.rs').write_text(f'fn main() {{ std::process::exit({RT[i]}) }}\n')
    if i in TWIN: (d/'case.twin.rs').write_text(TWIN[i])
    if i in EDITION: m['edition']=EDITION[i]
    (d/'oracle.md').write_text(f"# KFB-{i} oracle\n\nSource: {m['source']} line {m['line']}.\n\nIntended (Rust): {a}.\nRattle, by the quote: {b}.\nExpected detection: {exp}.\n")
    if i in D: (d/'dep.rs').write_text(D[i])
    m['expected_detection']=exp; (d/'meta.json').write_text(json.dumps(m,indent=1,ensure_ascii=False)+'\n')
for i,why in WHY.items():
    d=R/f'KFB-{i}'; m=json.loads((d/'meta.json').read_text())
    m['not_expressible']=why; (d/'meta.json').write_text(json.dumps(m,indent=1,ensure_ascii=False)+'\n')
    (d/'oracle.md').write_text(f"# KFB-{i} oracle\n\nSource: {m['source']} line {m['line']}.\n\nNot expressible: {why}\n")
# What stage 0 has to say for a refusal to be the documented one (its messages: reference/src/Elaborate).
REFUSAL={'N01':'length','N02':'outside a block','N03':'generic associated','N04':'header is refused','N05':'names a variable','N06':'inferred type is repeated','N07':'before braces',
'N08':'extern function','N09':'global allocator','N10':'Send|Sync|future','N11':'where|no parameter','N12':'clause','N13':'slice|dyn','N14':'together','N15':'needs itself','N16':'given twice',
'N17':'coercion','N18':'behind a raw pointer','N19':'after a move out','N20':'Drop|drop','N21':'leaves out an associated type','N22':'FnOnce|supertrait','N23':'Self|by value','N24':'has a drop',
'N25':'static','R06':'mismatched types','R09':"bound doesn't hold",'R10':"bound doesn't hold|Unconditional",'R12':"bound doesn't hold",'R17':'no such method','R26':"isn't well formed"}
for i,why in REFUSAL.items():
    f=R/f'KFB-{i}'/'meta.json'; m=json.loads(f.read_text()); m['expected_refusal']=why; f.write_text(json.dumps(m,indent=1,ensure_ascii=False)+'\n')
