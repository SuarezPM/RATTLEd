"""Other shapes of KFB items whose first case C refuses (TR-T016, TR-T017), through C and X: python kfb/attempts.py WORK [ID…].
2026-12-22: C refuses each shape of 018, 023, 027, 055 and 061; 028a and 028b run as in rustc."""
import sys,subprocess
from pathlib import Path
from twinrattle import kfb,build_c,execute
V={}
V['018a']='''#![dialect(Rust)]
trait Widen { type Wide; }
impl<T> Widen for T { type Wide = u8; }
impl Widen for u8 as Big { type Wide = u16; }
struct S<T: Widen, O = <T as Widen>::Wide>(Option<Box<T>>, [O; 4]);
fn f<T: Widen>() -> u8 { std::mem::size_of::<S<T>>() as u8 }
fn main() -> u8 { f::<Big>() - f::<u8>() }
'''
V['018b']='''#![dialect(Rust)]
trait Widen { type Wide; }
impl<T> Widen for T { type Wide = u8; }
impl Widen for u8 as Big { type Wide = u16; }
struct S<T: Widen, O = <T as Widen>::Wide> { t: Option<T>, o: Option<O> }
fn f<T: Widen>() -> u8 { let s: S<T> = S { t: None, o: None }; std::mem::size_of_val(&s.o) as u8 }
fn main() -> u8 { f::<Big>() }
'''
V['023a']='''use std::cell::UnsafeCell;
struct C(UnsafeCell<[u8; 2]>);
unsafe impl Sync for C {}
static S: C = C(UnsafeCell::new([1, 2]));
const P: *const [u8; 2] = &raw const S as *const [u8; 2];
const V: [u8; 2] = unsafe { *P };
fn main() -> u8 { unsafe { (*S.0.get())[0] = 7; } V[0] }
'''
V['023b']='''use std::sync::atomic::{AtomicU8, Ordering::SeqCst};
static S: [AtomicU8; 2] = [AtomicU8::new(1), AtomicU8::new(2)];
const V: [u8; 2] = unsafe { *(&raw const S as *const [u8; 2]) };
fn main() -> u8 { S[0].store(7, SeqCst); V[0] }
'''
V['027a']='fn main() -> u8 { std::mem::needs_drop::<[String]>() as u8 }\n'
V['027b']='''struct W<T: ?Sized>(std::marker::PhantomData<T>);
impl<T: ?Sized> W<T> { const N: bool = std::mem::needs_drop::<T>(); }
fn main() -> u8 { W::<[String]>::N as u8 }
'''
V['027c']='''fn needs<T: ?Sized>(_: &T) -> bool { std::mem::needs_drop::<T>() }
fn main() -> u8 { needs(&[String::new()][..]) as u8 }
'''
V['028a']='''trait Once<'a>: FnOnce(&'a u8) -> u8 {}
impl<'a, F: FnOnce(&'a u8) -> u8> Once<'a> for F {}
fn twice<F: for<'a> Once<'a> + Copy>(f: F) -> u8 { f(&0); f(&0) }
fn main() -> u8 { let mut n = 0u8; twice(move |_: &u8| { n += 1; n }) }
'''
V['028b']='''trait Once<'a>: FnOnce(&'a u8) -> u8 {}
impl<'a, F: FnOnce(&'a u8) -> u8> Once<'a> for F {}
fn same<F: FnMut(&u8) -> u8 + Copy>(f: F) -> F { f }
fn twice<F: for<'a> Once<'a> + Copy>(f: F) -> u8 { f(&0); f(&0) }
fn main() -> u8 { let mut n = 0u8; twice(same(move |_| { n += 1; n })) }
'''
V['055a']='''struct P;
impl Into<u64> for P { fn into(self) -> u64 { 8 } }
trait Size { fn size(&self) -> u8; }
impl Size for u64 { fn size(&self) -> u8 { 8 } }
impl Size for i32 { fn size(&self) -> u8 { 4 } }
fn f(p: P) -> u8 where P: Into<u64> { let n = 1; let r = n.size(); let _ = p; r }
fn main() -> u8 { f(P) }
'''
V['055b']='''struct P;
trait Take<N> { fn take(&self, n: N) -> u8; }
impl Take<u64> for P { fn take(&self, _: u64) -> u8 { 8 } }
impl Take<i32> for P { fn take(&self, _: i32) -> u8 { 4 } }
fn go<N, T: Take<N>>(t: &T, n: N) -> u8 { t.take(n) }
fn f(p: P) -> u8 where P: Take<u64> { go(&p, 1) }
fn main() -> u8 { f(P) }
'''
V['057a']='''#[allow(unused)]
use std::slice::SliceIndex;
trait Mine { fn index(self, s: &[u8]) -> &u8; }
impl Mine for usize { fn index(self, _: &[u8]) -> &u8 { &7 } }
fn main() -> u8 { let s: &[u8] = &[1, 2, 3]; let r: &u8 = 2usize.index(s); *r }
'''
V['057b']='''fn main() -> u8 { let s: &[u8] = &[1, 2, 3]; let t = &s[..2]; *std::vec::at(t, 2) }
'''
V['061a']='''trait Tr { type A: Copy; }
struct W<T>(T);
impl<T> Tr for W<T> where W<T>: Tr<A = T> { type A = T; }
fn dup<X: Tr>(a: X::A) -> (X::A, X::A) { (a, a) }
fn main() -> u8 { let (a, b) = dup::<W<&mut u8>>(Box::leak(Box::new(1))); *a = 7; *b }
'''
V['061b']='''trait Tr { type A: Copy; }
struct W<T>(T);
impl<T> Tr for W<T> where T: Copy, { type A = T; }
struct V<T>(T);
impl<T> Tr for V<T> where <V<T> as Tr>::A: Copy, V<T>: Tr { type A = T; }
fn dup<X: Tr>(a: X::A) -> (X::A, X::A) { (a, a) }
fn main() -> u8 { let (a, b) = dup::<V<&mut u8>>(Box::leak(Box::new(1))); *a = 7; *b }
'''
w=Path(sys.argv[1]); w.mkdir(exist_ok=True)
for k,s in V.items():
    if len(sys.argv)>2 and not any(k.startswith(x) for x in sys.argv[2:]): continue
    p=w/(k+('.rt' if s.startswith('#![') else '.rs')); p.write_text(s)
    r=build_c.build(p,w/(k+'.c'),crate='kfb')
    c=execute.run_binary(w/(k+'.c'),b'') if r.returncode==0 else r.stderr.splitlines()[0][:170]
    x='-'
    if p.suffix=='.rs':
        t=w/(k+"_twin.rs"); t.write_text(kfb.make_twin(s)); q=subprocess.run(['rustc','-O','--edition','2024','-o',str(w/(k+'.x')),str(t)],capture_output=True,text=True)
        x=execute.run_binary(w/(k+'.x'),b'') if q.returncode==0 else ' '.join(l for l in q.stderr.splitlines() if l.startswith('error'))[:170]
    g=lambda o:(o.get('status'),o.get('signal')) if isinstance(o,dict) else o
    print(k,'C',g(c),'X',g(x))
