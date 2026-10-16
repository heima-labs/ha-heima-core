# Bounded pending facts mutation review

Fresh mutmut 3.8, only runtime/pending_facts.py, all tests/v3, seed 3145,
`mutmut run --max-children 4`: 199 generated, 130 killed, 69 reviewed equivalents
(68 generic error prose, 1 KeyError argument). Zero errors/timeouts/skipped/
untested/interrupted; no surviving non-equivalent mutation. Exact diffs/proofs below.

Thirteen semantic supplements in tests/v3/mutation_pending_facts.py killed with
clean 34-test baseline: 4 frozen/slots decorators; lease equality instead of identity;
ack deleting later items; retry discarding facts; omitted reserve; uncounted
in-flight bytes; retired high-water reset; wrong ack byte total; failed capacity
consuming order; published budget evicting facts. Every kill requires pytest exit1
and a named behavioral test failure. Collection errors/no selection do not count.
Decorators lie outside mutmut's function scope; semantic omissions strengthen the
function mutations. Permanent normal scope restored to 32 modules.

## custom_components.heima.v3.runtime.pending_facts.xǁPreparedPendingFactǁ__init____mutmut_1

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁPreparedPendingFactǁ__init____mutmut_1: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,2 +1,2 @@
 def __init__(self) -> None:
-    raise TypeError("Use prepare_pending_fact with an admitted immutable fact")
+    raise TypeError(None)
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁPreparedPendingFactǁ__init____mutmut_2

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁPreparedPendingFactǁ__init____mutmut_2: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,2 +1,2 @@
 def __init__(self) -> None:
-    raise TypeError("Use prepare_pending_fact with an admitted immutable fact")
+    raise TypeError("XXUse prepare_pending_fact with an admitted immutable factXX")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁPreparedPendingFactǁ__init____mutmut_3

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁPreparedPendingFactǁ__init____mutmut_3: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,2 +1,2 @@
 def __init__(self) -> None:
-    raise TypeError("Use prepare_pending_fact with an admitted immutable fact")
+    raise TypeError("use prepare_pending_fact with an admitted immutable fact")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁPreparedPendingFactǁ__init____mutmut_4

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁPreparedPendingFactǁ__init____mutmut_4: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,2 +1,2 @@
 def __init__(self) -> None:
-    raise TypeError("Use prepare_pending_fact with an admitted immutable fact")
+    raise TypeError("USE PREPARE_PENDING_FACT WITH AN ADMITTED IMMUTABLE FACT")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.x_prepare_pending_fact__mutmut_3

```diff
# custom_components.heima.v3.runtime.pending_facts.x_prepare_pending_fact__mutmut_3: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -7,7 +7,7 @@
     are not deduplicated. No enqueue, receipt, state comparison or I/O occurs.
     """
     if type(kind) is not str:
-        raise TypeError("Pending fact kind must be a primitive string")
+        raise TypeError(None)
     if kind not in ("state", "event"):
         raise ValueError("Pending facts require state or event kind")
     encoded = queued_fact_bytes(fact, order)
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.x_prepare_pending_fact__mutmut_4

```diff
# custom_components.heima.v3.runtime.pending_facts.x_prepare_pending_fact__mutmut_4: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -7,7 +7,7 @@
     are not deduplicated. No enqueue, receipt, state comparison or I/O occurs.
     """
     if type(kind) is not str:
-        raise TypeError("Pending fact kind must be a primitive string")
+        raise TypeError("XXPending fact kind must be a primitive stringXX")
     if kind not in ("state", "event"):
         raise ValueError("Pending facts require state or event kind")
     encoded = queued_fact_bytes(fact, order)
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.x_prepare_pending_fact__mutmut_5

```diff
# custom_components.heima.v3.runtime.pending_facts.x_prepare_pending_fact__mutmut_5: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -7,7 +7,7 @@
     are not deduplicated. No enqueue, receipt, state comparison or I/O occurs.
     """
     if type(kind) is not str:
-        raise TypeError("Pending fact kind must be a primitive string")
+        raise TypeError("pending fact kind must be a primitive string")
     if kind not in ("state", "event"):
         raise ValueError("Pending facts require state or event kind")
     encoded = queued_fact_bytes(fact, order)
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.x_prepare_pending_fact__mutmut_6

```diff
# custom_components.heima.v3.runtime.pending_facts.x_prepare_pending_fact__mutmut_6: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -7,7 +7,7 @@
     are not deduplicated. No enqueue, receipt, state comparison or I/O occurs.
     """
     if type(kind) is not str:
-        raise TypeError("Pending fact kind must be a primitive string")
+        raise TypeError("PENDING FACT KIND MUST BE A PRIMITIVE STRING")
     if kind not in ("state", "event"):
         raise ValueError("Pending facts require state or event kind")
     encoded = queued_fact_bytes(fact, order)
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.x_prepare_pending_fact__mutmut_12

```diff
# custom_components.heima.v3.runtime.pending_facts.x_prepare_pending_fact__mutmut_12: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -9,7 +9,7 @@
     if type(kind) is not str:
         raise TypeError("Pending fact kind must be a primitive string")
     if kind not in ("state", "event"):
-        raise ValueError("Pending facts require state or event kind")
+        raise ValueError(None)
     encoded = queued_fact_bytes(fact, order)
     candidate = RetryEvictionCandidate(
         order, kind, fact_identity_key(fact) if kind == "state" else None
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.x_prepare_pending_fact__mutmut_13

```diff
# custom_components.heima.v3.runtime.pending_facts.x_prepare_pending_fact__mutmut_13: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -9,7 +9,7 @@
     if type(kind) is not str:
         raise TypeError("Pending fact kind must be a primitive string")
     if kind not in ("state", "event"):
-        raise ValueError("Pending facts require state or event kind")
+        raise ValueError("XXPending facts require state or event kindXX")
     encoded = queued_fact_bytes(fact, order)
     candidate = RetryEvictionCandidate(
         order, kind, fact_identity_key(fact) if kind == "state" else None
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.x_prepare_pending_fact__mutmut_14

```diff
# custom_components.heima.v3.runtime.pending_facts.x_prepare_pending_fact__mutmut_14: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -9,7 +9,7 @@
     if type(kind) is not str:
         raise TypeError("Pending fact kind must be a primitive string")
     if kind not in ("state", "event"):
-        raise ValueError("Pending facts require state or event kind")
+        raise ValueError("pending facts require state or event kind")
     encoded = queued_fact_bytes(fact, order)
     candidate = RetryEvictionCandidate(
         order, kind, fact_identity_key(fact) if kind == "state" else None
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.x_prepare_pending_fact__mutmut_15

```diff
# custom_components.heima.v3.runtime.pending_facts.x_prepare_pending_fact__mutmut_15: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -9,7 +9,7 @@
     if type(kind) is not str:
         raise TypeError("Pending fact kind must be a primitive string")
     if kind not in ("state", "event"):
-        raise ValueError("Pending facts require state or event kind")
+        raise ValueError("PENDING FACTS REQUIRE STATE OR EVENT KIND")
     encoded = queued_fact_bytes(fact, order)
     candidate = RetryEvictionCandidate(
         order, kind, fact_identity_key(fact) if kind == "state" else None
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁPendingFactLeaseǁ__init____mutmut_1

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁPendingFactLeaseǁ__init____mutmut_1: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,2 +1,2 @@
 def __init__(self) -> None:
-    raise TypeError("Lease a pending prefix through its owning container")
+    raise TypeError(None)
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁPendingFactLeaseǁ__init____mutmut_2

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁPendingFactLeaseǁ__init____mutmut_2: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,2 +1,2 @@
 def __init__(self) -> None:
-    raise TypeError("Lease a pending prefix through its owning container")
+    raise TypeError("XXLease a pending prefix through its owning containerXX")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁPendingFactLeaseǁ__init____mutmut_3

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁPendingFactLeaseǁ__init____mutmut_3: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,2 +1,2 @@
 def __init__(self) -> None:
-    raise TypeError("Lease a pending prefix through its owning container")
+    raise TypeError("lease a pending prefix through its owning container")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁPendingFactLeaseǁ__init____mutmut_4

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁPendingFactLeaseǁ__init____mutmut_4: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,2 +1,2 @@
 def __init__(self) -> None:
-    raise TypeError("Lease a pending prefix through its owning container")
+    raise TypeError("LEASE A PENDING PREFIX THROUGH ITS OWNING CONTAINER")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.x__positive_capacity__mutmut_3

```diff
# custom_components.heima.v3.runtime.pending_facts.x__positive_capacity__mutmut_3: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,5 +1,5 @@
 def _positive_capacity(capacity_bytes: int) -> None:
     if type(capacity_bytes) is not int:
-        raise TypeError("Pending capacity requires integer bytes")
+        raise TypeError(None)
     if capacity_bytes <= 0:
         raise ValueError("Pending capacity must be positive")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.x__positive_capacity__mutmut_4

```diff
# custom_components.heima.v3.runtime.pending_facts.x__positive_capacity__mutmut_4: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,5 +1,5 @@
 def _positive_capacity(capacity_bytes: int) -> None:
     if type(capacity_bytes) is not int:
-        raise TypeError("Pending capacity requires integer bytes")
+        raise TypeError("XXPending capacity requires integer bytesXX")
     if capacity_bytes <= 0:
         raise ValueError("Pending capacity must be positive")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.x__positive_capacity__mutmut_5

```diff
# custom_components.heima.v3.runtime.pending_facts.x__positive_capacity__mutmut_5: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,5 +1,5 @@
 def _positive_capacity(capacity_bytes: int) -> None:
     if type(capacity_bytes) is not int:
-        raise TypeError("Pending capacity requires integer bytes")
+        raise TypeError("pending capacity requires integer bytes")
     if capacity_bytes <= 0:
         raise ValueError("Pending capacity must be positive")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.x__positive_capacity__mutmut_6

```diff
# custom_components.heima.v3.runtime.pending_facts.x__positive_capacity__mutmut_6: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,5 +1,5 @@
 def _positive_capacity(capacity_bytes: int) -> None:
     if type(capacity_bytes) is not int:
-        raise TypeError("Pending capacity requires integer bytes")
+        raise TypeError("PENDING CAPACITY REQUIRES INTEGER BYTES")
     if capacity_bytes <= 0:
         raise ValueError("Pending capacity must be positive")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.x__positive_capacity__mutmut_9

```diff
# custom_components.heima.v3.runtime.pending_facts.x__positive_capacity__mutmut_9: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -2,4 +2,4 @@
     if type(capacity_bytes) is not int:
         raise TypeError("Pending capacity requires integer bytes")
     if capacity_bytes <= 0:
-        raise ValueError("Pending capacity must be positive")
+        raise ValueError(None)
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.x__positive_capacity__mutmut_10

```diff
# custom_components.heima.v3.runtime.pending_facts.x__positive_capacity__mutmut_10: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -2,4 +2,4 @@
     if type(capacity_bytes) is not int:
         raise TypeError("Pending capacity requires integer bytes")
     if capacity_bytes <= 0:
-        raise ValueError("Pending capacity must be positive")
+        raise ValueError("XXPending capacity must be positiveXX")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.x__positive_capacity__mutmut_11

```diff
# custom_components.heima.v3.runtime.pending_facts.x__positive_capacity__mutmut_11: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -2,4 +2,4 @@
     if type(capacity_bytes) is not int:
         raise TypeError("Pending capacity requires integer bytes")
     if capacity_bytes <= 0:
-        raise ValueError("Pending capacity must be positive")
+        raise ValueError("pending capacity must be positive")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.x__positive_capacity__mutmut_12

```diff
# custom_components.heima.v3.runtime.pending_facts.x__positive_capacity__mutmut_12: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -2,4 +2,4 @@
     if type(capacity_bytes) is not int:
         raise TypeError("Pending capacity requires integer bytes")
     if capacity_bytes <= 0:
-        raise ValueError("Pending capacity must be positive")
+        raise ValueError("PENDING CAPACITY MUST BE POSITIVE")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_4

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_4: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,7 +1,7 @@
 def __init__(self, *, capacity_bytes: int, reserved_bytes: int) -> None:
     _positive_capacity(capacity_bytes)
     if type(reserved_bytes) is not int:
-        raise TypeError("Metadata reserve requires integer bytes")
+        raise TypeError(None)
     if reserved_bytes < 0:
         raise ValueError("Metadata reserve cannot be negative")
     if reserved_bytes > capacity_bytes:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_5

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_5: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,7 +1,7 @@
 def __init__(self, *, capacity_bytes: int, reserved_bytes: int) -> None:
     _positive_capacity(capacity_bytes)
     if type(reserved_bytes) is not int:
-        raise TypeError("Metadata reserve requires integer bytes")
+        raise TypeError("XXMetadata reserve requires integer bytesXX")
     if reserved_bytes < 0:
         raise ValueError("Metadata reserve cannot be negative")
     if reserved_bytes > capacity_bytes:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_6

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_6: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,7 +1,7 @@
 def __init__(self, *, capacity_bytes: int, reserved_bytes: int) -> None:
     _positive_capacity(capacity_bytes)
     if type(reserved_bytes) is not int:
-        raise TypeError("Metadata reserve requires integer bytes")
+        raise TypeError("metadata reserve requires integer bytes")
     if reserved_bytes < 0:
         raise ValueError("Metadata reserve cannot be negative")
     if reserved_bytes > capacity_bytes:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_7

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_7: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,7 +1,7 @@
 def __init__(self, *, capacity_bytes: int, reserved_bytes: int) -> None:
     _positive_capacity(capacity_bytes)
     if type(reserved_bytes) is not int:
-        raise TypeError("Metadata reserve requires integer bytes")
+        raise TypeError("METADATA RESERVE REQUIRES INTEGER BYTES")
     if reserved_bytes < 0:
         raise ValueError("Metadata reserve cannot be negative")
     if reserved_bytes > capacity_bytes:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_10

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_10: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -3,7 +3,7 @@
     if type(reserved_bytes) is not int:
         raise TypeError("Metadata reserve requires integer bytes")
     if reserved_bytes < 0:
-        raise ValueError("Metadata reserve cannot be negative")
+        raise ValueError(None)
     if reserved_bytes > capacity_bytes:
         raise ValueError("Initial metadata reserve exceeds capacity")
     self._capacity = capacity_bytes
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_11

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_11: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -3,7 +3,7 @@
     if type(reserved_bytes) is not int:
         raise TypeError("Metadata reserve requires integer bytes")
     if reserved_bytes < 0:
-        raise ValueError("Metadata reserve cannot be negative")
+        raise ValueError("XXMetadata reserve cannot be negativeXX")
     if reserved_bytes > capacity_bytes:
         raise ValueError("Initial metadata reserve exceeds capacity")
     self._capacity = capacity_bytes
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_12

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_12: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -3,7 +3,7 @@
     if type(reserved_bytes) is not int:
         raise TypeError("Metadata reserve requires integer bytes")
     if reserved_bytes < 0:
-        raise ValueError("Metadata reserve cannot be negative")
+        raise ValueError("metadata reserve cannot be negative")
     if reserved_bytes > capacity_bytes:
         raise ValueError("Initial metadata reserve exceeds capacity")
     self._capacity = capacity_bytes
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_13

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_13: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -3,7 +3,7 @@
     if type(reserved_bytes) is not int:
         raise TypeError("Metadata reserve requires integer bytes")
     if reserved_bytes < 0:
-        raise ValueError("Metadata reserve cannot be negative")
+        raise ValueError("METADATA RESERVE CANNOT BE NEGATIVE")
     if reserved_bytes > capacity_bytes:
         raise ValueError("Initial metadata reserve exceeds capacity")
     self._capacity = capacity_bytes
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_15

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_15: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -5,7 +5,7 @@
     if reserved_bytes < 0:
         raise ValueError("Metadata reserve cannot be negative")
     if reserved_bytes > capacity_bytes:
-        raise ValueError("Initial metadata reserve exceeds capacity")
+        raise ValueError(None)
     self._capacity = capacity_bytes
     self._reserve = reserved_bytes
     self._items: dict[AppendOrder, PreparedPendingFact] = {}
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_16

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_16: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -5,7 +5,7 @@
     if reserved_bytes < 0:
         raise ValueError("Metadata reserve cannot be negative")
     if reserved_bytes > capacity_bytes:
-        raise ValueError("Initial metadata reserve exceeds capacity")
+        raise ValueError("XXInitial metadata reserve exceeds capacityXX")
     self._capacity = capacity_bytes
     self._reserve = reserved_bytes
     self._items: dict[AppendOrder, PreparedPendingFact] = {}
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_17

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_17: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -5,7 +5,7 @@
     if reserved_bytes < 0:
         raise ValueError("Metadata reserve cannot be negative")
     if reserved_bytes > capacity_bytes:
-        raise ValueError("Initial metadata reserve exceeds capacity")
+        raise ValueError("initial metadata reserve exceeds capacity")
     self._capacity = capacity_bytes
     self._reserve = reserved_bytes
     self._items: dict[AppendOrder, PreparedPendingFact] = {}
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_18

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ__init____mutmut_18: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -5,7 +5,7 @@
     if reserved_bytes < 0:
         raise ValueError("Metadata reserve cannot be negative")
     if reserved_bytes > capacity_bytes:
-        raise ValueError("Initial metadata reserve exceeds capacity")
+        raise ValueError("INITIAL METADATA RESERVE EXCEEDS CAPACITY")
     self._capacity = capacity_bytes
     self._reserve = reserved_bytes
     self._items: dict[AppendOrder, PreparedPendingFact] = {}
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_3

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_3: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -5,7 +5,7 @@
         future queue controller, which must account losses and global invalidation.
         """
     if type(item) is not PreparedPendingFact:
-        raise TypeError("Pending storage requires a prepared fact")
+        raise TypeError(None)
     order = item.candidate.order
     position = (order.cycle_id, order.ordinal)
     if self._last is not None:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_4

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_4: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -5,7 +5,7 @@
         future queue controller, which must account losses and global invalidation.
         """
     if type(item) is not PreparedPendingFact:
-        raise TypeError("Pending storage requires a prepared fact")
+        raise TypeError("XXPending storage requires a prepared factXX")
     order = item.candidate.order
     position = (order.cycle_id, order.ordinal)
     if self._last is not None:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_5

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_5: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -5,7 +5,7 @@
         future queue controller, which must account losses and global invalidation.
         """
     if type(item) is not PreparedPendingFact:
-        raise TypeError("Pending storage requires a prepared fact")
+        raise TypeError("pending storage requires a prepared fact")
     order = item.candidate.order
     position = (order.cycle_id, order.ordinal)
     if self._last is not None:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_6

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_6: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -5,7 +5,7 @@
         future queue controller, which must account losses and global invalidation.
         """
     if type(item) is not PreparedPendingFact:
-        raise TypeError("Pending storage requires a prepared fact")
+        raise TypeError("PENDING STORAGE REQUIRES A PREPARED FACT")
     order = item.candidate.order
     position = (order.cycle_id, order.ordinal)
     if self._last is not None:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_12

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_12: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -11,7 +11,7 @@
     if self._last is not None:
         before, previous_when = self._last
         if position <= (before.cycle_id, before.ordinal):
-            raise ValueError("Pending append positions must increase strictly")
+            raise ValueError(None)
         if order.cycle_id == before.cycle_id:
             if item.fact.when != previous_when:
                 raise ValueError("One cycle must have one instant")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_13

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_13: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -11,7 +11,7 @@
     if self._last is not None:
         before, previous_when = self._last
         if position <= (before.cycle_id, before.ordinal):
-            raise ValueError("Pending append positions must increase strictly")
+            raise ValueError("XXPending append positions must increase strictlyXX")
         if order.cycle_id == before.cycle_id:
             if item.fact.when != previous_when:
                 raise ValueError("One cycle must have one instant")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_14

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_14: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -11,7 +11,7 @@
     if self._last is not None:
         before, previous_when = self._last
         if position <= (before.cycle_id, before.ordinal):
-            raise ValueError("Pending append positions must increase strictly")
+            raise ValueError("pending append positions must increase strictly")
         if order.cycle_id == before.cycle_id:
             if item.fact.when != previous_when:
                 raise ValueError("One cycle must have one instant")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_15

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_15: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -11,7 +11,7 @@
     if self._last is not None:
         before, previous_when = self._last
         if position <= (before.cycle_id, before.ordinal):
-            raise ValueError("Pending append positions must increase strictly")
+            raise ValueError("PENDING APPEND POSITIONS MUST INCREASE STRICTLY")
         if order.cycle_id == before.cycle_id:
             if item.fact.when != previous_when:
                 raise ValueError("One cycle must have one instant")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_18

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_18: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -14,7 +14,7 @@
             raise ValueError("Pending append positions must increase strictly")
         if order.cycle_id == before.cycle_id:
             if item.fact.when != previous_when:
-                raise ValueError("One cycle must have one instant")
+                raise ValueError(None)
         elif item.fact.when <= previous_when:
             raise ValueError("A later cycle must have a later instant")
     if self._bytes + self._reserve + item.byte_size > self._capacity:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_19

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_19: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -14,7 +14,7 @@
             raise ValueError("Pending append positions must increase strictly")
         if order.cycle_id == before.cycle_id:
             if item.fact.when != previous_when:
-                raise ValueError("One cycle must have one instant")
+                raise ValueError("XXOne cycle must have one instantXX")
         elif item.fact.when <= previous_when:
             raise ValueError("A later cycle must have a later instant")
     if self._bytes + self._reserve + item.byte_size > self._capacity:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_20

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_20: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -14,7 +14,7 @@
             raise ValueError("Pending append positions must increase strictly")
         if order.cycle_id == before.cycle_id:
             if item.fact.when != previous_when:
-                raise ValueError("One cycle must have one instant")
+                raise ValueError("one cycle must have one instant")
         elif item.fact.when <= previous_when:
             raise ValueError("A later cycle must have a later instant")
     if self._bytes + self._reserve + item.byte_size > self._capacity:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_21

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_21: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -14,7 +14,7 @@
             raise ValueError("Pending append positions must increase strictly")
         if order.cycle_id == before.cycle_id:
             if item.fact.when != previous_when:
-                raise ValueError("One cycle must have one instant")
+                raise ValueError("ONE CYCLE MUST HAVE ONE INSTANT")
         elif item.fact.when <= previous_when:
             raise ValueError("A later cycle must have a later instant")
     if self._bytes + self._reserve + item.byte_size > self._capacity:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_23

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_23: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -16,7 +16,7 @@
             if item.fact.when != previous_when:
                 raise ValueError("One cycle must have one instant")
         elif item.fact.when <= previous_when:
-            raise ValueError("A later cycle must have a later instant")
+            raise ValueError(None)
     if self._bytes + self._reserve + item.byte_size > self._capacity:
         return False
     self._items[order] = item
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_24

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_24: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -16,7 +16,7 @@
             if item.fact.when != previous_when:
                 raise ValueError("One cycle must have one instant")
         elif item.fact.when <= previous_when:
-            raise ValueError("A later cycle must have a later instant")
+            raise ValueError("XXA later cycle must have a later instantXX")
     if self._bytes + self._reserve + item.byte_size > self._capacity:
         return False
     self._items[order] = item
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_25

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_25: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -16,7 +16,7 @@
             if item.fact.when != previous_when:
                 raise ValueError("One cycle must have one instant")
         elif item.fact.when <= previous_when:
-            raise ValueError("A later cycle must have a later instant")
+            raise ValueError("a later cycle must have a later instant")
     if self._bytes + self._reserve + item.byte_size > self._capacity:
         return False
     self._items[order] = item
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_26

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁtry_append__mutmut_26: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -16,7 +16,7 @@
             if item.fact.when != previous_when:
                 raise ValueError("One cycle must have one instant")
         elif item.fact.when <= previous_when:
-            raise ValueError("A later cycle must have a later instant")
+            raise ValueError("A LATER CYCLE MUST HAVE A LATER INSTANT")
     if self._bytes + self._reserve + item.byte_size > self._capacity:
         return False
     self._items[order] = item
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁlease_through__mutmut_2

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁlease_through__mutmut_2: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -5,7 +5,7 @@
         not group cycles or create/acknowledge a CycleCommitMarker.
         """
     if self._active is not None:
-        raise RuntimeError("A pending prefix is already in flight")
+        raise RuntimeError(None)
     if type(end) is not AppendOrder:
         raise TypeError("Pending prefix end requires AppendOrder")
     if end not in self._items:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁlease_through__mutmut_3

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁlease_through__mutmut_3: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -5,7 +5,7 @@
         not group cycles or create/acknowledge a CycleCommitMarker.
         """
     if self._active is not None:
-        raise RuntimeError("A pending prefix is already in flight")
+        raise RuntimeError("XXA pending prefix is already in flightXX")
     if type(end) is not AppendOrder:
         raise TypeError("Pending prefix end requires AppendOrder")
     if end not in self._items:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁlease_through__mutmut_4

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁlease_through__mutmut_4: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -5,7 +5,7 @@
         not group cycles or create/acknowledge a CycleCommitMarker.
         """
     if self._active is not None:
-        raise RuntimeError("A pending prefix is already in flight")
+        raise RuntimeError("a pending prefix is already in flight")
     if type(end) is not AppendOrder:
         raise TypeError("Pending prefix end requires AppendOrder")
     if end not in self._items:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁlease_through__mutmut_5

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁlease_through__mutmut_5: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -5,7 +5,7 @@
         not group cycles or create/acknowledge a CycleCommitMarker.
         """
     if self._active is not None:
-        raise RuntimeError("A pending prefix is already in flight")
+        raise RuntimeError("A PENDING PREFIX IS ALREADY IN FLIGHT")
     if type(end) is not AppendOrder:
         raise TypeError("Pending prefix end requires AppendOrder")
     if end not in self._items:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁlease_through__mutmut_8

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁlease_through__mutmut_8: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -7,7 +7,7 @@
     if self._active is not None:
         raise RuntimeError("A pending prefix is already in flight")
     if type(end) is not AppendOrder:
-        raise TypeError("Pending prefix end requires AppendOrder")
+        raise TypeError(None)
     if end not in self._items:
         raise KeyError(end)
     selected: list[PreparedPendingFact] = []
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁlease_through__mutmut_9

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁlease_through__mutmut_9: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -7,7 +7,7 @@
     if self._active is not None:
         raise RuntimeError("A pending prefix is already in flight")
     if type(end) is not AppendOrder:
-        raise TypeError("Pending prefix end requires AppendOrder")
+        raise TypeError("XXPending prefix end requires AppendOrderXX")
     if end not in self._items:
         raise KeyError(end)
     selected: list[PreparedPendingFact] = []
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁlease_through__mutmut_10

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁlease_through__mutmut_10: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -7,7 +7,7 @@
     if self._active is not None:
         raise RuntimeError("A pending prefix is already in flight")
     if type(end) is not AppendOrder:
-        raise TypeError("Pending prefix end requires AppendOrder")
+        raise TypeError("pending prefix end requires appendorder")
     if end not in self._items:
         raise KeyError(end)
     selected: list[PreparedPendingFact] = []
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁlease_through__mutmut_11

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁlease_through__mutmut_11: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -7,7 +7,7 @@
     if self._active is not None:
         raise RuntimeError("A pending prefix is already in flight")
     if type(end) is not AppendOrder:
-        raise TypeError("Pending prefix end requires AppendOrder")
+        raise TypeError("PENDING PREFIX END REQUIRES APPENDORDER")
     if end not in self._items:
         raise KeyError(end)
     selected: list[PreparedPendingFact] = []
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁlease_through__mutmut_13

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁlease_through__mutmut_13: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -9,7 +9,7 @@
     if type(end) is not AppendOrder:
         raise TypeError("Pending prefix end requires AppendOrder")
     if end not in self._items:
-        raise KeyError(end)
+        raise KeyError(None)
     selected: list[PreparedPendingFact] = []
     size = 0
     for order, item in self._items.items():
```

Equivalent under the contract: a missing prefix end still raises KeyError before opening a lease or mutating pending storage. Only the exception argument changes from the requested order to None. Exact error args are not specified and are not an acknowledgement or queue state.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ_require_lease__mutmut_3

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ_require_lease__mutmut_3: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,5 +1,5 @@
 def _require_lease(self, lease: PendingFactLease) -> None:
     if type(lease) is not PendingFactLease:
-        raise TypeError("Pending completion requires a prefix lease")
+        raise TypeError(None)
     if lease is not self._active:
         raise RuntimeError("Pending prefix lease is not current")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ_require_lease__mutmut_4

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ_require_lease__mutmut_4: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,5 +1,5 @@
 def _require_lease(self, lease: PendingFactLease) -> None:
     if type(lease) is not PendingFactLease:
-        raise TypeError("Pending completion requires a prefix lease")
+        raise TypeError("XXPending completion requires a prefix leaseXX")
     if lease is not self._active:
         raise RuntimeError("Pending prefix lease is not current")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ_require_lease__mutmut_5

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ_require_lease__mutmut_5: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,5 +1,5 @@
 def _require_lease(self, lease: PendingFactLease) -> None:
     if type(lease) is not PendingFactLease:
-        raise TypeError("Pending completion requires a prefix lease")
+        raise TypeError("pending completion requires a prefix lease")
     if lease is not self._active:
         raise RuntimeError("Pending prefix lease is not current")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ_require_lease__mutmut_6

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ_require_lease__mutmut_6: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -1,5 +1,5 @@
 def _require_lease(self, lease: PendingFactLease) -> None:
     if type(lease) is not PendingFactLease:
-        raise TypeError("Pending completion requires a prefix lease")
+        raise TypeError("PENDING COMPLETION REQUIRES A PREFIX LEASE")
     if lease is not self._active:
         raise RuntimeError("Pending prefix lease is not current")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ_require_lease__mutmut_8

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ_require_lease__mutmut_8: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -2,4 +2,4 @@
     if type(lease) is not PendingFactLease:
         raise TypeError("Pending completion requires a prefix lease")
     if lease is not self._active:
-        raise RuntimeError("Pending prefix lease is not current")
+        raise RuntimeError(None)
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ_require_lease__mutmut_9

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ_require_lease__mutmut_9: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -2,4 +2,4 @@
     if type(lease) is not PendingFactLease:
         raise TypeError("Pending completion requires a prefix lease")
     if lease is not self._active:
-        raise RuntimeError("Pending prefix lease is not current")
+        raise RuntimeError("XXPending prefix lease is not currentXX")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ_require_lease__mutmut_10

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ_require_lease__mutmut_10: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -2,4 +2,4 @@
     if type(lease) is not PendingFactLease:
         raise TypeError("Pending completion requires a prefix lease")
     if lease is not self._active:
-        raise RuntimeError("Pending prefix lease is not current")
+        raise RuntimeError("pending prefix lease is not current")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ_require_lease__mutmut_11

```diff
# custom_components.heima.v3.runtime.pending_facts.xǁBoundedPendingFactsǁ_require_lease__mutmut_11: survived
--- custom_components/heima/v3/runtime/pending_facts.py
+++ custom_components/heima/v3/runtime/pending_facts.py
@@ -2,4 +2,4 @@
     if type(lease) is not PendingFactLease:
         raise TypeError("Pending completion requires a prefix lease")
     if lease is not self._active:
-        raise RuntimeError("Pending prefix lease is not current")
+        raise RuntimeError("PENDING PREFIX LEASE IS NOT CURRENT")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, pending facts/bytes, active lease identity and subsequent behavior are unchanged. Exact message text is not specified.
