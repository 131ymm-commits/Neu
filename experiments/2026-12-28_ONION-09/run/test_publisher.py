"""Сверка с издателем на выдуманных правках: python3 -B run/test_publisher.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from publisher import blocks, hunks, verdict
patch = """diff --git a/x.rs b/x.rs
index 1..2 100644
--- a/x.rs
+++ b/x.rs
@@ -1,6 +1,7 @@
 use a;
-    .icon(b)
+    .app(I::new(b))
 mid
+    credit: None,
 end
@@ -20,3 +21,2 @@ fn f() {
 keep
-gone
 tail
diff --git a/y.rs b/y.rs
--- a/y.rs
+++ b/y.rs
@@ -1 +1 @@
-one
+two
"""
b = blocks(patch)
assert b == [("x.rs", ["    .icon(b)"], ["    .app(I::new(b))"], "use a;"), ("x.rs", [], ["    credit: None,"], "mid"), ("x.rs", ["gone"], [], "keep"), ("y.rs", ["one"], ["two"], "")], b
assert verdict(["a b"], ["c d"], "x\nc  d\ny") == "дословно" and verdict(["a b"], ["c d"], "x\na b\n") == "не правил" and verdict(["a b"], ["c d"], "x\nz\n") == "иначе" and verdict(["a"], ["b"], None) == "файла нет"
assert verdict([], ["n"], "n\n") == "дословно" and verdict([], ["n"], "m\n") == "иначе" and verdict(["g"], [], "m\n") == "дословно" and verdict(["g"], [], "g\n") == "не правил"
assert verdict(["a"], ["a", "b"], "a\nb\n") == "дословно" and verdict(["a"], ["a", "b"], "a\n") == "иначе"      # строка, одинаковая до и после правки, ничего не решает
diff = "diff --git a/x.rs b/x.rs\n@@ -1,2 +1,2 @@\n use a;\n-    .icon(b)\n+    .app(J::new(b))\n@@ -9,1 +9,1 @@\n-far\n+away\n"
assert len(hunks(diff, ["    .icon(b)"], "")) == 1 and "J::new" in hunks(diff, ["    .icon(b)"], "")[0] and len(hunks(diff, [], "use a;")) == 1 and hunks(diff, ["нет такой"], "") == []
print("верно")
