import re,ast
src=open("/tmp/claude-0/-home-user-Neu/03008641-4ca3-5bdb-9d1c-c6bfbcad7f78/scratchpad/check10/snap/experiments/2026-12-28_ONION-10/run/copies.py").read()
t=ast.parse(src); ns={"re":re}
for n in t.body:
    if isinstance(n,ast.Assign) and "TOKEN" in ast.unparse(n): exec(ast.unparse(n),ns)
    if isinstance(n,ast.FunctionDef) and n.name=="plain": exec(ast.unparse(n),ns)
P=ns["plain"]
for a in ("<app::Error as core::convert::From<std::io::error::Error>>::from","<app::Error as core::convert::From<serde_json::error::Error>>::from","<alloc::string::String as core::cmp::PartialEq<str>>::eq","<alloc::string::String as core::cmp::PartialEq<&str>>::eq","<glam::Vec2 as core::ops::arith::Mul<f32>>::mul","<glam::Vec2 as core::ops::arith::Mul<glam::Vec2>>::mul","<alloc::vec::Vec<u8> as alloc::vec::spec_from_iter::SpecFromIter<u8, I>>::from_iter","<app::Visitor as serde::de::Visitor>::visit_seq::<A>","app::parse::<u8>::{closure#0}","core::ptr::drop_glue::<app::Document>"):
    print(a,"→",P(a))
