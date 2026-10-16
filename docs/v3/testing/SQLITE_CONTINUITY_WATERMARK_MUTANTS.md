# Continuity watermark mutation review — 2026-10-16

Pinned mutmut/Python3.14.5 in an isolated temporary copy. Temporary only_mutate:
`custom_components/heima/v3/storage/sqlite_continuity_watermark.py`. Selected test
file: test_sqlite_continuity_watermark.py, seed3145. Command: `mutmut run --max-children 4`.
Restored permanent full scope plus the new module afterward.

First source campaign: 62 / 46 killed / 16 equivalent survivors. Independent review
then found the new-slice barrier re-read defect. Regression failed before the copy
fix; see SQLITE_CONTINUITY_WATERMARK.md. Final fresh source campaign:
**72 mutants, 52 killed, 20 survived**, zero timeout/error/skipped/untested. All
final survivors examined; no production source changed after this campaign.

Equivalent survivors:

- 16 alter only generic exception arguments (None/prefix/case), preserving class,
  branch, mutation and outputs. No consumer depends on error prose.
- 2 alter only letter case of SQL keywords/identifiers. SQLite's unquoted names and
  keywords are case-insensitive; parameters/result shape/table are unchanged.
- 2 alter the key of a temporary validation projection. That projection is not
  returned or persisted; the prior canonical instant check bounds its sole value
  to a fixed-width string and both key spellings are far below 8 KiB. The persisted
  column/row, observation and validation result remain identical.

Exact final survivor diffs:

# custom_components.heima.v3.storage.sqlite_continuity_watermark.x__transaction__mutmut_2: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -1,3 +1,3 @@
 def _transaction(connection: Connection) -> None:
     if not connection.in_transaction:
-        raise RuntimeError("Continuity watermark SQL requires an explicit transaction")
+        raise RuntimeError(None)

# custom_components.heima.v3.storage.sqlite_continuity_watermark.x__transaction__mutmut_3: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -1,3 +1,3 @@
 def _transaction(connection: Connection) -> None:
     if not connection.in_transaction:
-        raise RuntimeError("Continuity watermark SQL requires an explicit transaction")
+        raise RuntimeError("XXContinuity watermark SQL requires an explicit transactionXX")

# custom_components.heima.v3.storage.sqlite_continuity_watermark.x__transaction__mutmut_4: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -1,3 +1,3 @@
 def _transaction(connection: Connection) -> None:
     if not connection.in_transaction:
-        raise RuntimeError("Continuity watermark SQL requires an explicit transaction")
+        raise RuntimeError("continuity watermark sql requires an explicit transaction")

# custom_components.heima.v3.storage.sqlite_continuity_watermark.x__transaction__mutmut_5: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -1,3 +1,3 @@
 def _transaction(connection: Connection) -> None:
     if not connection.in_transaction:
-        raise RuntimeError("Continuity watermark SQL requires an explicit transaction")
+        raise RuntimeError("CONTINUITY WATERMARK SQL REQUIRES AN EXPLICIT TRANSACTION")

# custom_components.heima.v3.storage.sqlite_continuity_watermark.x__observed_at__mutmut_3: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -1,3 +1,3 @@
 def _observed_at(when: EvidenceInstant) -> None:
     parse_instant(when)
-    freeze_persisted_projection({"observed_at": when})
+    freeze_persisted_projection({"XXobserved_atXX": when})

# custom_components.heima.v3.storage.sqlite_continuity_watermark.x__observed_at__mutmut_4: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -1,3 +1,3 @@
 def _observed_at(when: EvidenceInstant) -> None:
     parse_instant(when)
-    freeze_persisted_projection({"observed_at": when})
+    freeze_persisted_projection({"OBSERVED_AT": when})

# custom_components.heima.v3.storage.sqlite_continuity_watermark.xǁContinuityWatermarkResultǁ__post_init____mutmut_4: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -1,4 +1,4 @@
 def __post_init__(self) -> None:
     _observed_at(self.observed_at)
     if type(self.advanced) is not bool:
-        raise TypeError("Watermark advance result requires a boolean")
+        raise TypeError(None)

# custom_components.heima.v3.storage.sqlite_continuity_watermark.xǁContinuityWatermarkResultǁ__post_init____mutmut_5: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -1,4 +1,4 @@
 def __post_init__(self) -> None:
     _observed_at(self.observed_at)
     if type(self.advanced) is not bool:
-        raise TypeError("Watermark advance result requires a boolean")
+        raise TypeError("XXWatermark advance result requires a booleanXX")

# custom_components.heima.v3.storage.sqlite_continuity_watermark.xǁContinuityWatermarkResultǁ__post_init____mutmut_6: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -1,4 +1,4 @@
 def __post_init__(self) -> None:
     _observed_at(self.observed_at)
     if type(self.advanced) is not bool:
-        raise TypeError("Watermark advance result requires a boolean")
+        raise TypeError("watermark advance result requires a boolean")

# custom_components.heima.v3.storage.sqlite_continuity_watermark.xǁContinuityWatermarkResultǁ__post_init____mutmut_7: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -1,4 +1,4 @@
 def __post_init__(self) -> None:
     _observed_at(self.observed_at)
     if type(self.advanced) is not bool:
-        raise TypeError("Watermark advance result requires a boolean")
+        raise TypeError("WATERMARK ADVANCE RESULT REQUIRES A BOOLEAN")

# custom_components.heima.v3.storage.sqlite_continuity_watermark.xǁContinuityWatermarkWriteǁ__call____mutmut_5: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -2,7 +2,7 @@
     self.__post_init__()
     _transaction(connection)
     cursor = connection.execute(
-        "SELECT observed_at FROM continuity_watermark_v1 WHERE slot = 1"
+        "select observed_at from continuity_watermark_v1 where slot = 1"
     )
     try:
         row = cursor.fetchone()

# custom_components.heima.v3.storage.sqlite_continuity_watermark.xǁContinuityWatermarkWriteǁ__call____mutmut_6: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -2,7 +2,7 @@
     self.__post_init__()
     _transaction(connection)
     cursor = connection.execute(
-        "SELECT observed_at FROM continuity_watermark_v1 WHERE slot = 1"
+        "SELECT OBSERVED_AT FROM CONTINUITY_WATERMARK_V1 WHERE SLOT = 1"
     )
     try:
         row = cursor.fetchone()

# custom_components.heima.v3.storage.sqlite_continuity_watermark.xǁContinuityWatermarkWriteǁ__call____mutmut_13: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -14,7 +14,7 @@
         stored = row[0]
         _observed_at(stored)
         if self.observed_at < stored:
-            raise ValueError("Continuity watermark cannot regress")
+            raise ValueError(None)
         if self.observed_at == stored:
             return ContinuityWatermarkResult(self.observed_at, False)
     connection.execute(

# custom_components.heima.v3.storage.sqlite_continuity_watermark.xǁContinuityWatermarkWriteǁ__call____mutmut_14: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -14,7 +14,7 @@
         stored = row[0]
         _observed_at(stored)
         if self.observed_at < stored:
-            raise ValueError("Continuity watermark cannot regress")
+            raise ValueError("XXContinuity watermark cannot regressXX")
         if self.observed_at == stored:
             return ContinuityWatermarkResult(self.observed_at, False)
     connection.execute(

# custom_components.heima.v3.storage.sqlite_continuity_watermark.xǁContinuityWatermarkWriteǁ__call____mutmut_15: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -14,7 +14,7 @@
         stored = row[0]
         _observed_at(stored)
         if self.observed_at < stored:
-            raise ValueError("Continuity watermark cannot regress")
+            raise ValueError("continuity watermark cannot regress")
         if self.observed_at == stored:
             return ContinuityWatermarkResult(self.observed_at, False)
     connection.execute(

# custom_components.heima.v3.storage.sqlite_continuity_watermark.xǁContinuityWatermarkWriteǁ__call____mutmut_16: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -14,7 +14,7 @@
         stored = row[0]
         _observed_at(stored)
         if self.observed_at < stored:
-            raise ValueError("Continuity watermark cannot regress")
+            raise ValueError("CONTINUITY WATERMARK CANNOT REGRESS")
         if self.observed_at == stored:
             return ContinuityWatermarkResult(self.observed_at, False)
     connection.execute(

# custom_components.heima.v3.storage.sqlite_continuity_watermark.x_compose_accounted_watermark__mutmut_2: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -14,7 +14,7 @@
     A watermark cannot heal a declared gap, validate a baseline, or close an epoch.
     """
     if not isinstance(barrier, ContinuityAccountingBarrier):
-        raise TypeError("Watermark composition requires an accounting barrier")
+        raise TypeError(None)
     # Own one observation for both checking and construction, matching the
     # accounting gate's defensive handling of reconstructed/subclass inputs.
     barrier = ContinuityAccountingBarrier(barrier.through_sequence, barrier.observed_at)

# custom_components.heima.v3.storage.sqlite_continuity_watermark.x_compose_accounted_watermark__mutmut_3: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -14,7 +14,7 @@
     A watermark cannot heal a declared gap, validate a baseline, or close an epoch.
     """
     if not isinstance(barrier, ContinuityAccountingBarrier):
-        raise TypeError("Watermark composition requires an accounting barrier")
+        raise TypeError("XXWatermark composition requires an accounting barrierXX")
     # Own one observation for both checking and construction, matching the
     # accounting gate's defensive handling of reconstructed/subclass inputs.
     barrier = ContinuityAccountingBarrier(barrier.through_sequence, barrier.observed_at)

# custom_components.heima.v3.storage.sqlite_continuity_watermark.x_compose_accounted_watermark__mutmut_4: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -14,7 +14,7 @@
     A watermark cannot heal a declared gap, validate a baseline, or close an epoch.
     """
     if not isinstance(barrier, ContinuityAccountingBarrier):
-        raise TypeError("Watermark composition requires an accounting barrier")
+        raise TypeError("watermark composition requires an accounting barrier")
     # Own one observation for both checking and construction, matching the
     # accounting gate's defensive handling of reconstructed/subclass inputs.
     barrier = ContinuityAccountingBarrier(barrier.through_sequence, barrier.observed_at)

# custom_components.heima.v3.storage.sqlite_continuity_watermark.x_compose_accounted_watermark__mutmut_5: survived
--- custom_components/heima/v3/storage/sqlite_continuity_watermark.py
+++ custom_components/heima/v3/storage/sqlite_continuity_watermark.py
@@ -14,7 +14,7 @@
     A watermark cannot heal a declared gap, validate a baseline, or close an epoch.
     """
     if not isinstance(barrier, ContinuityAccountingBarrier):
-        raise TypeError("Watermark composition requires an accounting barrier")
+        raise TypeError("WATERMARK COMPOSITION REQUIRES AN ACCOUNTING BARRIER")
     # Own one observation for both checking and construction, matching the
     # accounting gate's defensive handling of reconstructed/subclass inputs.
     barrier = ContinuityAccountingBarrier(barrier.through_sequence, barrier.observed_at)

## Supplementary campaign

`python tests/v3/mutation_continuity_watermark.py`: clean final test baseline,
**9/9 killed** by named behavioral tests (no collection-error kills): result frozen,
result slots, operation frozen, operation slots, bypass accounting, omit the owned
barrier copy, report exact replay as a mutation, admit a second watermark slot,
and allow a null stored time. Decorators and static DDL need this explicit scope
because mutmut function mutation does not cover their full contract.

The three schema boundary instances and their two supplements were added after the
final source freeze; the final complete suite includes them. No unreviewed
non-equivalent survivors remain. This does not certify live host/receipt authority.
