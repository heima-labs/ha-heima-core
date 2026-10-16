# Retry queue policy mutation review

Fresh mutmut 3.8 run scoped to runtime/retry_queue_policy.py, all tests/v3,
seed 3145, `mutmut run --max-children 4`: 141 generated, 93 killed, 48 equivalent
survivors (all generic exception prose), zero errors/timeouts/skipped/untested/
interrupted. No non-equivalent survivor remains. Every survivor diff/proof below.

Fourteen semantic supplements in tests/v3/mutation_retry_queue_policy.py:
6 frozen/slots record decorators, floor removed, memory share doubled, scan oldest
instead of latest, forget latest key, reverse superseded FIFO, treat boundaries as
events, collapse repeated events, encode only fact value. Clean 44-test baseline;
every seed requires pytest exit 1 and its named behavioral test failure. Collection
errors and empty selection do not qualify. Decorators/module constants are outside
mutmut's function mutation scope; omission/semantic changes strengthen it.
Normal mutation config restored to 31 modules. No coverage percentage or arbitrary
mutation score is treated as a completion gate; equivalent proofs follow.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_queue_budget__mutmut_10

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_queue_budget__mutmut_10: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -8,7 +8,7 @@
     if enforceable_memory_limit_bytes is None:
         return RetryQueueBudget(_QUEUE_FLOOR_BYTES, "floor")
     if type(enforceable_memory_limit_bytes) is not int:
-        raise TypeError("Enforceable memory limit must be integer bytes or None")
+        raise TypeError(None)
     if enforceable_memory_limit_bytes <= 0:
         raise ValueError("Enforceable memory limit must be positive")
     if enforceable_memory_limit_bytes <= _QUEUE_FLOOR_BYTES * _MEMORY_SHARE_DENOMINATOR:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_queue_budget__mutmut_11

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_queue_budget__mutmut_11: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -8,7 +8,7 @@
     if enforceable_memory_limit_bytes is None:
         return RetryQueueBudget(_QUEUE_FLOOR_BYTES, "floor")
     if type(enforceable_memory_limit_bytes) is not int:
-        raise TypeError("Enforceable memory limit must be integer bytes or None")
+        raise TypeError("XXEnforceable memory limit must be integer bytes or NoneXX")
     if enforceable_memory_limit_bytes <= 0:
         raise ValueError("Enforceable memory limit must be positive")
     if enforceable_memory_limit_bytes <= _QUEUE_FLOOR_BYTES * _MEMORY_SHARE_DENOMINATOR:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_queue_budget__mutmut_12

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_queue_budget__mutmut_12: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -8,7 +8,7 @@
     if enforceable_memory_limit_bytes is None:
         return RetryQueueBudget(_QUEUE_FLOOR_BYTES, "floor")
     if type(enforceable_memory_limit_bytes) is not int:
-        raise TypeError("Enforceable memory limit must be integer bytes or None")
+        raise TypeError("enforceable memory limit must be integer bytes or none")
     if enforceable_memory_limit_bytes <= 0:
         raise ValueError("Enforceable memory limit must be positive")
     if enforceable_memory_limit_bytes <= _QUEUE_FLOOR_BYTES * _MEMORY_SHARE_DENOMINATOR:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_queue_budget__mutmut_13

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_queue_budget__mutmut_13: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -8,7 +8,7 @@
     if enforceable_memory_limit_bytes is None:
         return RetryQueueBudget(_QUEUE_FLOOR_BYTES, "floor")
     if type(enforceable_memory_limit_bytes) is not int:
-        raise TypeError("Enforceable memory limit must be integer bytes or None")
+        raise TypeError("ENFORCEABLE MEMORY LIMIT MUST BE INTEGER BYTES OR NONE")
     if enforceable_memory_limit_bytes <= 0:
         raise ValueError("Enforceable memory limit must be positive")
     if enforceable_memory_limit_bytes <= _QUEUE_FLOOR_BYTES * _MEMORY_SHARE_DENOMINATOR:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_queue_budget__mutmut_16

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_queue_budget__mutmut_16: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -10,7 +10,7 @@
     if type(enforceable_memory_limit_bytes) is not int:
         raise TypeError("Enforceable memory limit must be integer bytes or None")
     if enforceable_memory_limit_bytes <= 0:
-        raise ValueError("Enforceable memory limit must be positive")
+        raise ValueError(None)
     if enforceable_memory_limit_bytes <= _QUEUE_FLOOR_BYTES * _MEMORY_SHARE_DENOMINATOR:
         return RetryQueueBudget(_QUEUE_FLOOR_BYTES, "floor")
     return RetryQueueBudget(
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_queue_budget__mutmut_17

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_queue_budget__mutmut_17: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -10,7 +10,7 @@
     if type(enforceable_memory_limit_bytes) is not int:
         raise TypeError("Enforceable memory limit must be integer bytes or None")
     if enforceable_memory_limit_bytes <= 0:
-        raise ValueError("Enforceable memory limit must be positive")
+        raise ValueError("XXEnforceable memory limit must be positiveXX")
     if enforceable_memory_limit_bytes <= _QUEUE_FLOOR_BYTES * _MEMORY_SHARE_DENOMINATOR:
         return RetryQueueBudget(_QUEUE_FLOOR_BYTES, "floor")
     return RetryQueueBudget(
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_queue_budget__mutmut_18

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_queue_budget__mutmut_18: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -10,7 +10,7 @@
     if type(enforceable_memory_limit_bytes) is not int:
         raise TypeError("Enforceable memory limit must be integer bytes or None")
     if enforceable_memory_limit_bytes <= 0:
-        raise ValueError("Enforceable memory limit must be positive")
+        raise ValueError("enforceable memory limit must be positive")
     if enforceable_memory_limit_bytes <= _QUEUE_FLOOR_BYTES * _MEMORY_SHARE_DENOMINATOR:
         return RetryQueueBudget(_QUEUE_FLOOR_BYTES, "floor")
     return RetryQueueBudget(
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_queue_budget__mutmut_19

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_queue_budget__mutmut_19: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -10,7 +10,7 @@
     if type(enforceable_memory_limit_bytes) is not int:
         raise TypeError("Enforceable memory limit must be integer bytes or None")
     if enforceable_memory_limit_bytes <= 0:
-        raise ValueError("Enforceable memory limit must be positive")
+        raise ValueError("ENFORCEABLE MEMORY LIMIT MUST BE POSITIVE")
     if enforceable_memory_limit_bytes <= _QUEUE_FLOOR_BYTES * _MEMORY_SHARE_DENOMINATOR:
         return RetryQueueBudget(_QUEUE_FLOOR_BYTES, "floor")
     return RetryQueueBudget(
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_queued_fact_bytes__mutmut_3

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_queued_fact_bytes__mutmut_3: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -6,7 +6,7 @@
     separately. Returning bytes does not enqueue, acknowledge, or permit replay.
     """
     if type(fact) is not HouseFact:
-        raise TypeError("Queue accounting requires a concrete HouseFact")
+        raise TypeError(None)
     if type(order) is not AppendOrder:
         raise TypeError("Queue accounting requires a concrete AppendOrder")
     AppendOrder.__post_init__(order)
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_queued_fact_bytes__mutmut_4

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_queued_fact_bytes__mutmut_4: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -6,7 +6,7 @@
     separately. Returning bytes does not enqueue, acknowledge, or permit replay.
     """
     if type(fact) is not HouseFact:
-        raise TypeError("Queue accounting requires a concrete HouseFact")
+        raise TypeError("XXQueue accounting requires a concrete HouseFactXX")
     if type(order) is not AppendOrder:
         raise TypeError("Queue accounting requires a concrete AppendOrder")
     AppendOrder.__post_init__(order)
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_queued_fact_bytes__mutmut_5

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_queued_fact_bytes__mutmut_5: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -6,7 +6,7 @@
     separately. Returning bytes does not enqueue, acknowledge, or permit replay.
     """
     if type(fact) is not HouseFact:
-        raise TypeError("Queue accounting requires a concrete HouseFact")
+        raise TypeError("queue accounting requires a concrete housefact")
     if type(order) is not AppendOrder:
         raise TypeError("Queue accounting requires a concrete AppendOrder")
     AppendOrder.__post_init__(order)
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_queued_fact_bytes__mutmut_6

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_queued_fact_bytes__mutmut_6: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -6,7 +6,7 @@
     separately. Returning bytes does not enqueue, acknowledge, or permit replay.
     """
     if type(fact) is not HouseFact:
-        raise TypeError("Queue accounting requires a concrete HouseFact")
+        raise TypeError("QUEUE ACCOUNTING REQUIRES A CONCRETE HOUSEFACT")
     if type(order) is not AppendOrder:
         raise TypeError("Queue accounting requires a concrete AppendOrder")
     AppendOrder.__post_init__(order)
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_queued_fact_bytes__mutmut_9

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_queued_fact_bytes__mutmut_9: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -8,6 +8,6 @@
     if type(fact) is not HouseFact:
         raise TypeError("Queue accounting requires a concrete HouseFact")
     if type(order) is not AppendOrder:
-        raise TypeError("Queue accounting requires a concrete AppendOrder")
+        raise TypeError(None)
     AppendOrder.__post_init__(order)
     return canonical_json_bytes({"fact": fact, "order": order})
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_queued_fact_bytes__mutmut_10

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_queued_fact_bytes__mutmut_10: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -8,6 +8,6 @@
     if type(fact) is not HouseFact:
         raise TypeError("Queue accounting requires a concrete HouseFact")
     if type(order) is not AppendOrder:
-        raise TypeError("Queue accounting requires a concrete AppendOrder")
+        raise TypeError("XXQueue accounting requires a concrete AppendOrderXX")
     AppendOrder.__post_init__(order)
     return canonical_json_bytes({"fact": fact, "order": order})
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_queued_fact_bytes__mutmut_11

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_queued_fact_bytes__mutmut_11: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -8,6 +8,6 @@
     if type(fact) is not HouseFact:
         raise TypeError("Queue accounting requires a concrete HouseFact")
     if type(order) is not AppendOrder:
-        raise TypeError("Queue accounting requires a concrete AppendOrder")
+        raise TypeError("queue accounting requires a concrete appendorder")
     AppendOrder.__post_init__(order)
     return canonical_json_bytes({"fact": fact, "order": order})
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_queued_fact_bytes__mutmut_12

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_queued_fact_bytes__mutmut_12: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -8,6 +8,6 @@
     if type(fact) is not HouseFact:
         raise TypeError("Queue accounting requires a concrete HouseFact")
     if type(order) is not AppendOrder:
-        raise TypeError("Queue accounting requires a concrete AppendOrder")
+        raise TypeError("QUEUE ACCOUNTING REQUIRES A CONCRETE APPENDORDER")
     AppendOrder.__post_init__(order)
     return canonical_json_bytes({"fact": fact, "order": order})
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_3

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_3: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -1,6 +1,6 @@
 def __post_init__(self) -> None:
     if type(self.order) is not AppendOrder:
-        raise TypeError("Eviction candidate requires AppendOrder")
+        raise TypeError(None)
     AppendOrder.__post_init__(self.order)
     if type(self.kind) is not str:
         raise TypeError("Queue item kind must be a primitive string")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_4

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_4: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -1,6 +1,6 @@
 def __post_init__(self) -> None:
     if type(self.order) is not AppendOrder:
-        raise TypeError("Eviction candidate requires AppendOrder")
+        raise TypeError("XXEviction candidate requires AppendOrderXX")
     AppendOrder.__post_init__(self.order)
     if type(self.kind) is not str:
         raise TypeError("Queue item kind must be a primitive string")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_5

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_5: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -1,6 +1,6 @@
 def __post_init__(self) -> None:
     if type(self.order) is not AppendOrder:
-        raise TypeError("Eviction candidate requires AppendOrder")
+        raise TypeError("eviction candidate requires appendorder")
     AppendOrder.__post_init__(self.order)
     if type(self.kind) is not str:
         raise TypeError("Queue item kind must be a primitive string")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_6

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_6: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -1,6 +1,6 @@
 def __post_init__(self) -> None:
     if type(self.order) is not AppendOrder:
-        raise TypeError("Eviction candidate requires AppendOrder")
+        raise TypeError("EVICTION CANDIDATE REQUIRES APPENDORDER")
     AppendOrder.__post_init__(self.order)
     if type(self.kind) is not str:
         raise TypeError("Queue item kind must be a primitive string")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_10

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_10: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -3,7 +3,7 @@
         raise TypeError("Eviction candidate requires AppendOrder")
     AppendOrder.__post_init__(self.order)
     if type(self.kind) is not str:
-        raise TypeError("Queue item kind must be a primitive string")
+        raise TypeError(None)
     if self.kind not in ("state", "event", "boundary"):
         raise ValueError("Unknown queue item kind")
     if self.kind == "state":
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_11

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_11: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -3,7 +3,7 @@
         raise TypeError("Eviction candidate requires AppendOrder")
     AppendOrder.__post_init__(self.order)
     if type(self.kind) is not str:
-        raise TypeError("Queue item kind must be a primitive string")
+        raise TypeError("XXQueue item kind must be a primitive stringXX")
     if self.kind not in ("state", "event", "boundary"):
         raise ValueError("Unknown queue item kind")
     if self.kind == "state":
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_12

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_12: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -3,7 +3,7 @@
         raise TypeError("Eviction candidate requires AppendOrder")
     AppendOrder.__post_init__(self.order)
     if type(self.kind) is not str:
-        raise TypeError("Queue item kind must be a primitive string")
+        raise TypeError("queue item kind must be a primitive string")
     if self.kind not in ("state", "event", "boundary"):
         raise ValueError("Unknown queue item kind")
     if self.kind == "state":
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_13

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_13: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -3,7 +3,7 @@
         raise TypeError("Eviction candidate requires AppendOrder")
     AppendOrder.__post_init__(self.order)
     if type(self.kind) is not str:
-        raise TypeError("Queue item kind must be a primitive string")
+        raise TypeError("QUEUE ITEM KIND MUST BE A PRIMITIVE STRING")
     if self.kind not in ("state", "event", "boundary"):
         raise ValueError("Unknown queue item kind")
     if self.kind == "state":
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_21

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_21: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -5,7 +5,7 @@
     if type(self.kind) is not str:
         raise TypeError("Queue item kind must be a primitive string")
     if self.kind not in ("state", "event", "boundary"):
-        raise ValueError("Unknown queue item kind")
+        raise ValueError(None)
     if self.kind == "state":
         if type(self.state_key) is not FactIdentityKey:
             raise TypeError("A state candidate requires its state identity key")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_22

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_22: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -5,7 +5,7 @@
     if type(self.kind) is not str:
         raise TypeError("Queue item kind must be a primitive string")
     if self.kind not in ("state", "event", "boundary"):
-        raise ValueError("Unknown queue item kind")
+        raise ValueError("XXUnknown queue item kindXX")
     if self.kind == "state":
         if type(self.state_key) is not FactIdentityKey:
             raise TypeError("A state candidate requires its state identity key")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_23

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_23: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -5,7 +5,7 @@
     if type(self.kind) is not str:
         raise TypeError("Queue item kind must be a primitive string")
     if self.kind not in ("state", "event", "boundary"):
-        raise ValueError("Unknown queue item kind")
+        raise ValueError("unknown queue item kind")
     if self.kind == "state":
         if type(self.state_key) is not FactIdentityKey:
             raise TypeError("A state candidate requires its state identity key")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_24

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_24: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -5,7 +5,7 @@
     if type(self.kind) is not str:
         raise TypeError("Queue item kind must be a primitive string")
     if self.kind not in ("state", "event", "boundary"):
-        raise ValueError("Unknown queue item kind")
+        raise ValueError("UNKNOWN QUEUE ITEM KIND")
     if self.kind == "state":
         if type(self.state_key) is not FactIdentityKey:
             raise TypeError("A state candidate requires its state identity key")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_30

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_30: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -8,6 +8,6 @@
         raise ValueError("Unknown queue item kind")
     if self.kind == "state":
         if type(self.state_key) is not FactIdentityKey:
-            raise TypeError("A state candidate requires its state identity key")
+            raise TypeError(None)
     elif self.state_key is not None:
         raise ValueError("Non-state items cannot carry a state identity key")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_31

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_31: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -8,6 +8,6 @@
         raise ValueError("Unknown queue item kind")
     if self.kind == "state":
         if type(self.state_key) is not FactIdentityKey:
-            raise TypeError("A state candidate requires its state identity key")
+            raise TypeError("XXA state candidate requires its state identity keyXX")
     elif self.state_key is not None:
         raise ValueError("Non-state items cannot carry a state identity key")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_32

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_32: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -8,6 +8,6 @@
         raise ValueError("Unknown queue item kind")
     if self.kind == "state":
         if type(self.state_key) is not FactIdentityKey:
-            raise TypeError("A state candidate requires its state identity key")
+            raise TypeError("a state candidate requires its state identity key")
     elif self.state_key is not None:
         raise ValueError("Non-state items cannot carry a state identity key")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_33

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_33: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -8,6 +8,6 @@
         raise ValueError("Unknown queue item kind")
     if self.kind == "state":
         if type(self.state_key) is not FactIdentityKey:
-            raise TypeError("A state candidate requires its state identity key")
+            raise TypeError("A STATE CANDIDATE REQUIRES ITS STATE IDENTITY KEY")
     elif self.state_key is not None:
         raise ValueError("Non-state items cannot carry a state identity key")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_35

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_35: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -10,4 +10,4 @@
         if type(self.state_key) is not FactIdentityKey:
             raise TypeError("A state candidate requires its state identity key")
     elif self.state_key is not None:
-        raise ValueError("Non-state items cannot carry a state identity key")
+        raise ValueError(None)
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_36

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_36: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -10,4 +10,4 @@
         if type(self.state_key) is not FactIdentityKey:
             raise TypeError("A state candidate requires its state identity key")
     elif self.state_key is not None:
-        raise ValueError("Non-state items cannot carry a state identity key")
+        raise ValueError("XXNon-state items cannot carry a state identity keyXX")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_37

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_37: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -10,4 +10,4 @@
         if type(self.state_key) is not FactIdentityKey:
             raise TypeError("A state candidate requires its state identity key")
     elif self.state_key is not None:
-        raise ValueError("Non-state items cannot carry a state identity key")
+        raise ValueError("non-state items cannot carry a state identity key")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_38

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.xǁRetryEvictionCandidateǁ__post_init____mutmut_38: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -10,4 +10,4 @@
         if type(self.state_key) is not FactIdentityKey:
             raise TypeError("A state candidate requires its state identity key")
     elif self.state_key is not None:
-        raise ValueError("Non-state items cannot carry a state identity key")
+        raise ValueError("NON-STATE ITEMS CANNOT CARRY A STATE IDENTITY KEY")
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_3

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_3: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -9,7 +9,7 @@
     incoming item is handled immediately by that owner, not by this partition.
     """
     if type(candidates) is not tuple:
-        raise TypeError("Eviction selection requires an immutable candidate snapshot")
+        raise TypeError(None)
     previous: tuple[int, int] | None = None
     for candidate in candidates:
         if type(candidate) is not RetryEvictionCandidate:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_4

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_4: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -9,7 +9,7 @@
     incoming item is handled immediately by that owner, not by this partition.
     """
     if type(candidates) is not tuple:
-        raise TypeError("Eviction selection requires an immutable candidate snapshot")
+        raise TypeError("XXEviction selection requires an immutable candidate snapshotXX")
     previous: tuple[int, int] | None = None
     for candidate in candidates:
         if type(candidate) is not RetryEvictionCandidate:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_5

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_5: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -9,7 +9,7 @@
     incoming item is handled immediately by that owner, not by this partition.
     """
     if type(candidates) is not tuple:
-        raise TypeError("Eviction selection requires an immutable candidate snapshot")
+        raise TypeError("eviction selection requires an immutable candidate snapshot")
     previous: tuple[int, int] | None = None
     for candidate in candidates:
         if type(candidate) is not RetryEvictionCandidate:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_6

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_6: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -9,7 +9,7 @@
     incoming item is handled immediately by that owner, not by this partition.
     """
     if type(candidates) is not tuple:
-        raise TypeError("Eviction selection requires an immutable candidate snapshot")
+        raise TypeError("EVICTION SELECTION REQUIRES AN IMMUTABLE CANDIDATE SNAPSHOT")
     previous: tuple[int, int] | None = None
     for candidate in candidates:
         if type(candidate) is not RetryEvictionCandidate:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_10

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_10: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -13,7 +13,7 @@
     previous: tuple[int, int] | None = None
     for candidate in candidates:
         if type(candidate) is not RetryEvictionCandidate:
-            raise TypeError("Eviction selection requires concrete candidates")
+            raise TypeError(None)
         position = (candidate.order.cycle_id, candidate.order.ordinal)
         if previous is not None:
             if position <= previous:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_11

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_11: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -13,7 +13,7 @@
     previous: tuple[int, int] | None = None
     for candidate in candidates:
         if type(candidate) is not RetryEvictionCandidate:
-            raise TypeError("Eviction selection requires concrete candidates")
+            raise TypeError("XXEviction selection requires concrete candidatesXX")
         position = (candidate.order.cycle_id, candidate.order.ordinal)
         if previous is not None:
             if position <= previous:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_12

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_12: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -13,7 +13,7 @@
     previous: tuple[int, int] | None = None
     for candidate in candidates:
         if type(candidate) is not RetryEvictionCandidate:
-            raise TypeError("Eviction selection requires concrete candidates")
+            raise TypeError("eviction selection requires concrete candidates")
         position = (candidate.order.cycle_id, candidate.order.ordinal)
         if previous is not None:
             if position <= previous:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_13

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_13: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -13,7 +13,7 @@
     previous: tuple[int, int] | None = None
     for candidate in candidates:
         if type(candidate) is not RetryEvictionCandidate:
-            raise TypeError("Eviction selection requires concrete candidates")
+            raise TypeError("EVICTION SELECTION REQUIRES CONCRETE CANDIDATES")
         position = (candidate.order.cycle_id, candidate.order.ordinal)
         if previous is not None:
             if position <= previous:
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_17

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_17: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -17,7 +17,7 @@
         position = (candidate.order.cycle_id, candidate.order.ordinal)
         if previous is not None:
             if position <= previous:
-                raise ValueError("Queue append positions must increase strictly")
+                raise ValueError(None)
         previous = position
     seen: set[FactIdentityKey] = set()
     superseded: list[AppendOrder] = []
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_18

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_18: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -17,7 +17,7 @@
         position = (candidate.order.cycle_id, candidate.order.ordinal)
         if previous is not None:
             if position <= previous:
-                raise ValueError("Queue append positions must increase strictly")
+                raise ValueError("XXQueue append positions must increase strictlyXX")
         previous = position
     seen: set[FactIdentityKey] = set()
     superseded: list[AppendOrder] = []
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_19

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_19: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -17,7 +17,7 @@
         position = (candidate.order.cycle_id, candidate.order.ordinal)
         if previous is not None:
             if position <= previous:
-                raise ValueError("Queue append positions must increase strictly")
+                raise ValueError("queue append positions must increase strictly")
         previous = position
     seen: set[FactIdentityKey] = set()
     superseded: list[AppendOrder] = []
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.

## custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_20

```diff
# custom_components.heima.v3.runtime.retry_queue_policy.x_retry_eviction_priority__mutmut_20: survived
--- custom_components/heima/v3/runtime/retry_queue_policy.py
+++ custom_components/heima/v3/runtime/retry_queue_policy.py
@@ -17,7 +17,7 @@
         position = (candidate.order.cycle_id, candidate.order.ordinal)
         if previous is not None:
             if position <= previous:
-                raise ValueError("Queue append positions must increase strictly")
+                raise ValueError("QUEUE APPEND POSITIONS MUST INCREASE STRICTLY")
         previous = position
     seen: set[FactIdentityKey] = set()
     superseded: list[AppendOrder] = []
```

Equivalent under the contract: only generic exception prose changes. Exception type, rejection point, returned priority/budget/bytes and side effects are unchanged. Exact message text is not specified.
