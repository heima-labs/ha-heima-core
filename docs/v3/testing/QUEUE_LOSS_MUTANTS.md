# Queue-loss marker mutation review

Final fresh mutmut 3.8 campaign scoped to runtime/queue_loss.py, all tests/v3,
seed 3145, `mutmut run --max-children 4`: 335 generated, 215 killed, 120 reviewed
equivalent generic exception-prose changes. Zero errors/timeouts/skipped/untested/
interrupted. Every final survivor diff and proof follows. Normal config restored
to 33 modules. Earlier campaigns are not counted as final verification.

Initial review found two non-equivalent survivors, both gaps in tests rather than
production bugs: dropping zone_id while copying a zone binding and rejecting a
global opening whose last lost instant equals detection. Added zone-preservation
and ±1 µs/equality opening cases. Also added distinct-room inventory cases; the
whole logical stream identity must participate in its stable reference mapping.
Final fresh run kills both non-equivalent survivors; production behavior unchanged.

14 semantic seeds in tests/v3/mutation_queue_loss.py: 6 record frozen/slots
changes, reserve removed, staging instant made too short, replaced stream losses
ignored, ordinary loss advancing invalidation, invalidation resetting old historical
loss, wrong earliest stream loss, aliases accepted, Location ignored in inventory.
Clean 55-test baseline; all seeds require pytest exit1 and a named behavioral test
failure. Collection errors/no selection do not qualify. Decorators/module constants
are outside mutmut function scope; remaining seeds strengthen meaningful omissions.

## custom_components.heima.v3.runtime.queue_loss.x__stream_projection__mutmut_3

```diff
# custom_components.heima.v3.runtime.queue_loss.x__stream_projection__mutmut_3: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,7 +2,7 @@
     stream_ref: str, first: EvidenceInstant, last: EvidenceInstant
 ) -> PreparedPayload:
     if type(stream_ref) is not str:
-        raise TypeError("Loss stream reference must be a primitive string")
+        raise TypeError(None)
     if not stream_ref:
         raise ValueError("Loss stream reference must be nonempty")
     return freeze_persisted_projection(
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x__stream_projection__mutmut_4

```diff
# custom_components.heima.v3.runtime.queue_loss.x__stream_projection__mutmut_4: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,7 +2,7 @@
     stream_ref: str, first: EvidenceInstant, last: EvidenceInstant
 ) -> PreparedPayload:
     if type(stream_ref) is not str:
-        raise TypeError("Loss stream reference must be a primitive string")
+        raise TypeError("XXLoss stream reference must be a primitive stringXX")
     if not stream_ref:
         raise ValueError("Loss stream reference must be nonempty")
     return freeze_persisted_projection(
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x__stream_projection__mutmut_5

```diff
# custom_components.heima.v3.runtime.queue_loss.x__stream_projection__mutmut_5: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,7 +2,7 @@
     stream_ref: str, first: EvidenceInstant, last: EvidenceInstant
 ) -> PreparedPayload:
     if type(stream_ref) is not str:
-        raise TypeError("Loss stream reference must be a primitive string")
+        raise TypeError("loss stream reference must be a primitive string")
     if not stream_ref:
         raise ValueError("Loss stream reference must be nonempty")
     return freeze_persisted_projection(
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x__stream_projection__mutmut_6

```diff
# custom_components.heima.v3.runtime.queue_loss.x__stream_projection__mutmut_6: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,7 +2,7 @@
     stream_ref: str, first: EvidenceInstant, last: EvidenceInstant
 ) -> PreparedPayload:
     if type(stream_ref) is not str:
-        raise TypeError("Loss stream reference must be a primitive string")
+        raise TypeError("LOSS STREAM REFERENCE MUST BE A PRIMITIVE STRING")
     if not stream_ref:
         raise ValueError("Loss stream reference must be nonempty")
     return freeze_persisted_projection(
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x__stream_projection__mutmut_8

```diff
# custom_components.heima.v3.runtime.queue_loss.x__stream_projection__mutmut_8: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -4,7 +4,7 @@
     if type(stream_ref) is not str:
         raise TypeError("Loss stream reference must be a primitive string")
     if not stream_ref:
-        raise ValueError("Loss stream reference must be nonempty")
+        raise ValueError(None)
     return freeze_persisted_projection(
         {
             "reason": "queue_overflow",
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x__stream_projection__mutmut_9

```diff
# custom_components.heima.v3.runtime.queue_loss.x__stream_projection__mutmut_9: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -4,7 +4,7 @@
     if type(stream_ref) is not str:
         raise TypeError("Loss stream reference must be a primitive string")
     if not stream_ref:
-        raise ValueError("Loss stream reference must be nonempty")
+        raise ValueError("XXLoss stream reference must be nonemptyXX")
     return freeze_persisted_projection(
         {
             "reason": "queue_overflow",
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x__stream_projection__mutmut_10

```diff
# custom_components.heima.v3.runtime.queue_loss.x__stream_projection__mutmut_10: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -4,7 +4,7 @@
     if type(stream_ref) is not str:
         raise TypeError("Loss stream reference must be a primitive string")
     if not stream_ref:
-        raise ValueError("Loss stream reference must be nonempty")
+        raise ValueError("loss stream reference must be nonempty")
     return freeze_persisted_projection(
         {
             "reason": "queue_overflow",
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x__stream_projection__mutmut_11

```diff
# custom_components.heima.v3.runtime.queue_loss.x__stream_projection__mutmut_11: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -4,7 +4,7 @@
     if type(stream_ref) is not str:
         raise TypeError("Loss stream reference must be a primitive string")
     if not stream_ref:
-        raise ValueError("Loss stream reference must be nonempty")
+        raise ValueError("LOSS STREAM REFERENCE MUST BE NONEMPTY")
     return freeze_persisted_projection(
         {
             "reason": "queue_overflow",
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x__loss_range__mutmut_4

```diff
# custom_components.heima.v3.runtime.queue_loss.x__loss_range__mutmut_4: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,4 +2,4 @@
     parse_instant(first)
     parse_instant(last)
     if last < first:
-        raise ValueError("Last lost instant precedes first loss")
+        raise ValueError(None)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x__loss_range__mutmut_5

```diff
# custom_components.heima.v3.runtime.queue_loss.x__loss_range__mutmut_5: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,4 +2,4 @@
     parse_instant(first)
     parse_instant(last)
     if last < first:
-        raise ValueError("Last lost instant precedes first loss")
+        raise ValueError("XXLast lost instant precedes first lossXX")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x__loss_range__mutmut_6

```diff
# custom_components.heima.v3.runtime.queue_loss.x__loss_range__mutmut_6: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,4 +2,4 @@
     parse_instant(first)
     parse_instant(last)
     if last < first:
-        raise ValueError("Last lost instant precedes first loss")
+        raise ValueError("last lost instant precedes first loss")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x__loss_range__mutmut_7

```diff
# custom_components.heima.v3.runtime.queue_loss.x__loss_range__mutmut_7: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,4 +2,4 @@
     parse_instant(first)
     parse_instant(last)
     if last < first:
-        raise ValueError("Last lost instant precedes first loss")
+        raise ValueError("LAST LOST INSTANT PRECEDES FIRST LOSS")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_3

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_3: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -1,6 +1,6 @@
 def __post_init__(self) -> None:
     if type(self.kind) is not str:
-        raise TypeError("Loss binding kind must be a primitive string")
+        raise TypeError(None)
     if self.kind not in ("state", "event"):
         raise ValueError("Loss binding requires state or event kind")
     validate_fact_type(self.fact_type)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_4

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_4: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -1,6 +1,6 @@
 def __post_init__(self) -> None:
     if type(self.kind) is not str:
-        raise TypeError("Loss binding kind must be a primitive string")
+        raise TypeError("XXLoss binding kind must be a primitive stringXX")
     if self.kind not in ("state", "event"):
         raise ValueError("Loss binding requires state or event kind")
     validate_fact_type(self.fact_type)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_5

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_5: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -1,6 +1,6 @@
 def __post_init__(self) -> None:
     if type(self.kind) is not str:
-        raise TypeError("Loss binding kind must be a primitive string")
+        raise TypeError("loss binding kind must be a primitive string")
     if self.kind not in ("state", "event"):
         raise ValueError("Loss binding requires state or event kind")
     validate_fact_type(self.fact_type)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_6

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_6: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -1,6 +1,6 @@
 def __post_init__(self) -> None:
     if type(self.kind) is not str:
-        raise TypeError("Loss binding kind must be a primitive string")
+        raise TypeError("LOSS BINDING KIND MUST BE A PRIMITIVE STRING")
     if self.kind not in ("state", "event"):
         raise ValueError("Loss binding requires state or event kind")
     validate_fact_type(self.fact_type)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_12

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_12: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,7 +2,7 @@
     if type(self.kind) is not str:
         raise TypeError("Loss binding kind must be a primitive string")
     if self.kind not in ("state", "event"):
-        raise ValueError("Loss binding requires state or event kind")
+        raise ValueError(None)
     validate_fact_type(self.fact_type)
     if not isinstance(self.where, Location):
         raise TypeError("Loss binding requires Location")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_13

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_13: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,7 +2,7 @@
     if type(self.kind) is not str:
         raise TypeError("Loss binding kind must be a primitive string")
     if self.kind not in ("state", "event"):
-        raise ValueError("Loss binding requires state or event kind")
+        raise ValueError("XXLoss binding requires state or event kindXX")
     validate_fact_type(self.fact_type)
     if not isinstance(self.where, Location):
         raise TypeError("Loss binding requires Location")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_14

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_14: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,7 +2,7 @@
     if type(self.kind) is not str:
         raise TypeError("Loss binding kind must be a primitive string")
     if self.kind not in ("state", "event"):
-        raise ValueError("Loss binding requires state or event kind")
+        raise ValueError("loss binding requires state or event kind")
     validate_fact_type(self.fact_type)
     if not isinstance(self.where, Location):
         raise TypeError("Loss binding requires Location")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_15

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_15: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,7 +2,7 @@
     if type(self.kind) is not str:
         raise TypeError("Loss binding kind must be a primitive string")
     if self.kind not in ("state", "event"):
-        raise ValueError("Loss binding requires state or event kind")
+        raise ValueError("LOSS BINDING REQUIRES STATE OR EVENT KIND")
     validate_fact_type(self.fact_type)
     if not isinstance(self.where, Location):
         raise TypeError("Loss binding requires Location")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_18

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_18: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -5,7 +5,7 @@
         raise ValueError("Loss binding requires state or event kind")
     validate_fact_type(self.fact_type)
     if not isinstance(self.where, Location):
-        raise TypeError("Loss binding requires Location")
+        raise TypeError(None)
     owned = Location(
         self.where.scope, self.where.room_id, self.where.zone_id, self.where.room_ids
     )
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_19

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_19: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -5,7 +5,7 @@
         raise ValueError("Loss binding requires state or event kind")
     validate_fact_type(self.fact_type)
     if not isinstance(self.where, Location):
-        raise TypeError("Loss binding requires Location")
+        raise TypeError("XXLoss binding requires LocationXX")
     owned = Location(
         self.where.scope, self.where.room_id, self.where.zone_id, self.where.room_ids
     )
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_20

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_20: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -5,7 +5,7 @@
         raise ValueError("Loss binding requires state or event kind")
     validate_fact_type(self.fact_type)
     if not isinstance(self.where, Location):
-        raise TypeError("Loss binding requires Location")
+        raise TypeError("loss binding requires location")
     owned = Location(
         self.where.scope, self.where.room_id, self.where.zone_id, self.where.room_ids
     )
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_21

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁLossStreamBindingǁ__post_init____mutmut_21: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -5,7 +5,7 @@
         raise ValueError("Loss binding requires state or event kind")
     validate_fact_type(self.fact_type)
     if not isinstance(self.where, Location):
-        raise TypeError("Loss binding requires Location")
+        raise TypeError("LOSS BINDING REQUIRES LOCATION")
     owned = Location(
         self.where.scope, self.where.room_id, self.where.zone_id, self.where.room_ids
     )
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_3

```diff
# custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_3: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -1,7 +1,7 @@
 def validate_loss_stream_bindings(bindings: tuple[LossStreamBinding, ...]) -> None:
     """Validate a finite bijection; exact duplicate registrations are harmless."""
     if type(bindings) is not tuple:
-        raise TypeError("Loss bindings require an immutable staged snapshot")
+        raise TypeError(None)
     by_ref: dict[str, tuple[FactEmissionKind, str, Location]] = {}
     by_stream: dict[tuple[FactEmissionKind, str, Location], str] = {}
     for binding in bindings:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_4

```diff
# custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_4: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -1,7 +1,7 @@
 def validate_loss_stream_bindings(bindings: tuple[LossStreamBinding, ...]) -> None:
     """Validate a finite bijection; exact duplicate registrations are harmless."""
     if type(bindings) is not tuple:
-        raise TypeError("Loss bindings require an immutable staged snapshot")
+        raise TypeError("XXLoss bindings require an immutable staged snapshotXX")
     by_ref: dict[str, tuple[FactEmissionKind, str, Location]] = {}
     by_stream: dict[tuple[FactEmissionKind, str, Location], str] = {}
     for binding in bindings:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_5

```diff
# custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_5: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -1,7 +1,7 @@
 def validate_loss_stream_bindings(bindings: tuple[LossStreamBinding, ...]) -> None:
     """Validate a finite bijection; exact duplicate registrations are harmless."""
     if type(bindings) is not tuple:
-        raise TypeError("Loss bindings require an immutable staged snapshot")
+        raise TypeError("loss bindings require an immutable staged snapshot")
     by_ref: dict[str, tuple[FactEmissionKind, str, Location]] = {}
     by_stream: dict[tuple[FactEmissionKind, str, Location], str] = {}
     for binding in bindings:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_6

```diff
# custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_6: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -1,7 +1,7 @@
 def validate_loss_stream_bindings(bindings: tuple[LossStreamBinding, ...]) -> None:
     """Validate a finite bijection; exact duplicate registrations are harmless."""
     if type(bindings) is not tuple:
-        raise TypeError("Loss bindings require an immutable staged snapshot")
+        raise TypeError("LOSS BINDINGS REQUIRE AN IMMUTABLE STAGED SNAPSHOT")
     by_ref: dict[str, tuple[FactEmissionKind, str, Location]] = {}
     by_stream: dict[tuple[FactEmissionKind, str, Location], str] = {}
     for binding in bindings:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_11

```diff
# custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_11: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -6,7 +6,7 @@
     by_stream: dict[tuple[FactEmissionKind, str, Location], str] = {}
     for binding in bindings:
         if type(binding) is not LossStreamBinding:
-            raise TypeError("Loss inventory requires concrete bindings")
+            raise TypeError(None)
         stream = (binding.kind, binding.fact_type, binding.where)
         previous_stream = by_ref.get(binding.stream_ref)
         if previous_stream is not None and previous_stream != stream:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_12

```diff
# custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_12: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -6,7 +6,7 @@
     by_stream: dict[tuple[FactEmissionKind, str, Location], str] = {}
     for binding in bindings:
         if type(binding) is not LossStreamBinding:
-            raise TypeError("Loss inventory requires concrete bindings")
+            raise TypeError("XXLoss inventory requires concrete bindingsXX")
         stream = (binding.kind, binding.fact_type, binding.where)
         previous_stream = by_ref.get(binding.stream_ref)
         if previous_stream is not None and previous_stream != stream:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_13

```diff
# custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_13: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -6,7 +6,7 @@
     by_stream: dict[tuple[FactEmissionKind, str, Location], str] = {}
     for binding in bindings:
         if type(binding) is not LossStreamBinding:
-            raise TypeError("Loss inventory requires concrete bindings")
+            raise TypeError("loss inventory requires concrete bindings")
         stream = (binding.kind, binding.fact_type, binding.where)
         previous_stream = by_ref.get(binding.stream_ref)
         if previous_stream is not None and previous_stream != stream:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_14

```diff
# custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_14: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -6,7 +6,7 @@
     by_stream: dict[tuple[FactEmissionKind, str, Location], str] = {}
     for binding in bindings:
         if type(binding) is not LossStreamBinding:
-            raise TypeError("Loss inventory requires concrete bindings")
+            raise TypeError("LOSS INVENTORY REQUIRES CONCRETE BINDINGS")
         stream = (binding.kind, binding.fact_type, binding.where)
         previous_stream = by_ref.get(binding.stream_ref)
         if previous_stream is not None and previous_stream != stream:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_21

```diff
# custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_21: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -10,7 +10,7 @@
         stream = (binding.kind, binding.fact_type, binding.where)
         previous_stream = by_ref.get(binding.stream_ref)
         if previous_stream is not None and previous_stream != stream:
-            raise ValueError("Loss reference names different streams")
+            raise ValueError(None)
         previous_ref = by_stream.get(stream)
         if previous_ref is not None and previous_ref != binding.stream_ref:
             raise ValueError("One stream has conflicting loss references")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_22

```diff
# custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_22: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -10,7 +10,7 @@
         stream = (binding.kind, binding.fact_type, binding.where)
         previous_stream = by_ref.get(binding.stream_ref)
         if previous_stream is not None and previous_stream != stream:
-            raise ValueError("Loss reference names different streams")
+            raise ValueError("XXLoss reference names different streamsXX")
         previous_ref = by_stream.get(stream)
         if previous_ref is not None and previous_ref != binding.stream_ref:
             raise ValueError("One stream has conflicting loss references")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_23

```diff
# custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_23: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -10,7 +10,7 @@
         stream = (binding.kind, binding.fact_type, binding.where)
         previous_stream = by_ref.get(binding.stream_ref)
         if previous_stream is not None and previous_stream != stream:
-            raise ValueError("Loss reference names different streams")
+            raise ValueError("loss reference names different streams")
         previous_ref = by_stream.get(stream)
         if previous_ref is not None and previous_ref != binding.stream_ref:
             raise ValueError("One stream has conflicting loss references")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_24

```diff
# custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_24: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -10,7 +10,7 @@
         stream = (binding.kind, binding.fact_type, binding.where)
         previous_stream = by_ref.get(binding.stream_ref)
         if previous_stream is not None and previous_stream != stream:
-            raise ValueError("Loss reference names different streams")
+            raise ValueError("LOSS REFERENCE NAMES DIFFERENT STREAMS")
         previous_ref = by_stream.get(stream)
         if previous_ref is not None and previous_ref != binding.stream_ref:
             raise ValueError("One stream has conflicting loss references")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_30

```diff
# custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_30: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -13,6 +13,6 @@
             raise ValueError("Loss reference names different streams")
         previous_ref = by_stream.get(stream)
         if previous_ref is not None and previous_ref != binding.stream_ref:
-            raise ValueError("One stream has conflicting loss references")
+            raise ValueError(None)
         by_ref[binding.stream_ref] = stream
         by_stream[stream] = binding.stream_ref
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_31

```diff
# custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_31: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -13,6 +13,6 @@
             raise ValueError("Loss reference names different streams")
         previous_ref = by_stream.get(stream)
         if previous_ref is not None and previous_ref != binding.stream_ref:
-            raise ValueError("One stream has conflicting loss references")
+            raise ValueError("XXOne stream has conflicting loss referencesXX")
         by_ref[binding.stream_ref] = stream
         by_stream[stream] = binding.stream_ref
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_32

```diff
# custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_32: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -13,6 +13,6 @@
             raise ValueError("Loss reference names different streams")
         previous_ref = by_stream.get(stream)
         if previous_ref is not None and previous_ref != binding.stream_ref:
-            raise ValueError("One stream has conflicting loss references")
+            raise ValueError("one stream has conflicting loss references")
         by_ref[binding.stream_ref] = stream
         by_stream[stream] = binding.stream_ref
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_33

```diff
# custom_components.heima.v3.runtime.queue_loss.x_validate_loss_stream_bindings__mutmut_33: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -13,6 +13,6 @@
             raise ValueError("Loss reference names different streams")
         previous_ref = by_stream.get(stream)
         if previous_ref is not None and previous_ref != binding.stream_ref:
-            raise ValueError("One stream has conflicting loss references")
+            raise ValueError("ONE STREAM HAS CONFLICTING LOSS REFERENCES")
         by_ref[binding.stream_ref] = stream
         by_stream[stream] = binding.stream_ref
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_3

```diff
# custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_3: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -1,7 +1,7 @@
 def fact_queue_loss(binding: LossStreamBinding, item: PreparedPendingFact) -> StreamQueueLoss:
     """Describe one discarded fact using its pre-resolved stream binding."""
     if type(binding) is not LossStreamBinding:
-        raise TypeError("Fact loss requires a staged stream binding")
+        raise TypeError(None)
     if type(item) is not PreparedPendingFact:
         raise TypeError("Fact loss requires a prepared pending fact")
     if item.candidate.kind != binding.kind:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_4

```diff
# custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_4: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -1,7 +1,7 @@
 def fact_queue_loss(binding: LossStreamBinding, item: PreparedPendingFact) -> StreamQueueLoss:
     """Describe one discarded fact using its pre-resolved stream binding."""
     if type(binding) is not LossStreamBinding:
-        raise TypeError("Fact loss requires a staged stream binding")
+        raise TypeError("XXFact loss requires a staged stream bindingXX")
     if type(item) is not PreparedPendingFact:
         raise TypeError("Fact loss requires a prepared pending fact")
     if item.candidate.kind != binding.kind:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_5

```diff
# custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_5: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -1,7 +1,7 @@
 def fact_queue_loss(binding: LossStreamBinding, item: PreparedPendingFact) -> StreamQueueLoss:
     """Describe one discarded fact using its pre-resolved stream binding."""
     if type(binding) is not LossStreamBinding:
-        raise TypeError("Fact loss requires a staged stream binding")
+        raise TypeError("fact loss requires a staged stream binding")
     if type(item) is not PreparedPendingFact:
         raise TypeError("Fact loss requires a prepared pending fact")
     if item.candidate.kind != binding.kind:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_6

```diff
# custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_6: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -1,7 +1,7 @@
 def fact_queue_loss(binding: LossStreamBinding, item: PreparedPendingFact) -> StreamQueueLoss:
     """Describe one discarded fact using its pre-resolved stream binding."""
     if type(binding) is not LossStreamBinding:
-        raise TypeError("Fact loss requires a staged stream binding")
+        raise TypeError("FACT LOSS REQUIRES A STAGED STREAM BINDING")
     if type(item) is not PreparedPendingFact:
         raise TypeError("Fact loss requires a prepared pending fact")
     if item.candidate.kind != binding.kind:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_9

```diff
# custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_9: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -3,7 +3,7 @@
     if type(binding) is not LossStreamBinding:
         raise TypeError("Fact loss requires a staged stream binding")
     if type(item) is not PreparedPendingFact:
-        raise TypeError("Fact loss requires a prepared pending fact")
+        raise TypeError(None)
     if item.candidate.kind != binding.kind:
         raise ValueError("Fact loss kind does not match its stream")
     if (item.fact.fact_type, item.fact.where) != (binding.fact_type, binding.where):
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_10

```diff
# custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_10: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -3,7 +3,7 @@
     if type(binding) is not LossStreamBinding:
         raise TypeError("Fact loss requires a staged stream binding")
     if type(item) is not PreparedPendingFact:
-        raise TypeError("Fact loss requires a prepared pending fact")
+        raise TypeError("XXFact loss requires a prepared pending factXX")
     if item.candidate.kind != binding.kind:
         raise ValueError("Fact loss kind does not match its stream")
     if (item.fact.fact_type, item.fact.where) != (binding.fact_type, binding.where):
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_11

```diff
# custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_11: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -3,7 +3,7 @@
     if type(binding) is not LossStreamBinding:
         raise TypeError("Fact loss requires a staged stream binding")
     if type(item) is not PreparedPendingFact:
-        raise TypeError("Fact loss requires a prepared pending fact")
+        raise TypeError("fact loss requires a prepared pending fact")
     if item.candidate.kind != binding.kind:
         raise ValueError("Fact loss kind does not match its stream")
     if (item.fact.fact_type, item.fact.where) != (binding.fact_type, binding.where):
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_12

```diff
# custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_12: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -3,7 +3,7 @@
     if type(binding) is not LossStreamBinding:
         raise TypeError("Fact loss requires a staged stream binding")
     if type(item) is not PreparedPendingFact:
-        raise TypeError("Fact loss requires a prepared pending fact")
+        raise TypeError("FACT LOSS REQUIRES A PREPARED PENDING FACT")
     if item.candidate.kind != binding.kind:
         raise ValueError("Fact loss kind does not match its stream")
     if (item.fact.fact_type, item.fact.where) != (binding.fact_type, binding.where):
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_14

```diff
# custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_14: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -5,7 +5,7 @@
     if type(item) is not PreparedPendingFact:
         raise TypeError("Fact loss requires a prepared pending fact")
     if item.candidate.kind != binding.kind:
-        raise ValueError("Fact loss kind does not match its stream")
+        raise ValueError(None)
     if (item.fact.fact_type, item.fact.where) != (binding.fact_type, binding.where):
         raise ValueError("Fact loss identity does not match its stream")
     return StreamQueueLoss(binding.stream_ref, item.fact.when, item.fact.when)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_15

```diff
# custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_15: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -5,7 +5,7 @@
     if type(item) is not PreparedPendingFact:
         raise TypeError("Fact loss requires a prepared pending fact")
     if item.candidate.kind != binding.kind:
-        raise ValueError("Fact loss kind does not match its stream")
+        raise ValueError("XXFact loss kind does not match its streamXX")
     if (item.fact.fact_type, item.fact.where) != (binding.fact_type, binding.where):
         raise ValueError("Fact loss identity does not match its stream")
     return StreamQueueLoss(binding.stream_ref, item.fact.when, item.fact.when)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_16

```diff
# custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_16: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -5,7 +5,7 @@
     if type(item) is not PreparedPendingFact:
         raise TypeError("Fact loss requires a prepared pending fact")
     if item.candidate.kind != binding.kind:
-        raise ValueError("Fact loss kind does not match its stream")
+        raise ValueError("fact loss kind does not match its stream")
     if (item.fact.fact_type, item.fact.where) != (binding.fact_type, binding.where):
         raise ValueError("Fact loss identity does not match its stream")
     return StreamQueueLoss(binding.stream_ref, item.fact.when, item.fact.when)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_17

```diff
# custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_17: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -5,7 +5,7 @@
     if type(item) is not PreparedPendingFact:
         raise TypeError("Fact loss requires a prepared pending fact")
     if item.candidate.kind != binding.kind:
-        raise ValueError("Fact loss kind does not match its stream")
+        raise ValueError("FACT LOSS KIND DOES NOT MATCH ITS STREAM")
     if (item.fact.fact_type, item.fact.where) != (binding.fact_type, binding.where):
         raise ValueError("Fact loss identity does not match its stream")
     return StreamQueueLoss(binding.stream_ref, item.fact.when, item.fact.when)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_19

```diff
# custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_19: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -7,5 +7,5 @@
     if item.candidate.kind != binding.kind:
         raise ValueError("Fact loss kind does not match its stream")
     if (item.fact.fact_type, item.fact.where) != (binding.fact_type, binding.where):
-        raise ValueError("Fact loss identity does not match its stream")
+        raise ValueError(None)
     return StreamQueueLoss(binding.stream_ref, item.fact.when, item.fact.when)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_20

```diff
# custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_20: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -7,5 +7,5 @@
     if item.candidate.kind != binding.kind:
         raise ValueError("Fact loss kind does not match its stream")
     if (item.fact.fact_type, item.fact.where) != (binding.fact_type, binding.where):
-        raise ValueError("Fact loss identity does not match its stream")
+        raise ValueError("XXFact loss identity does not match its streamXX")
     return StreamQueueLoss(binding.stream_ref, item.fact.when, item.fact.when)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_21

```diff
# custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_21: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -7,5 +7,5 @@
     if item.candidate.kind != binding.kind:
         raise ValueError("Fact loss kind does not match its stream")
     if (item.fact.fact_type, item.fact.where) != (binding.fact_type, binding.where):
-        raise ValueError("Fact loss identity does not match its stream")
+        raise ValueError("fact loss identity does not match its stream")
     return StreamQueueLoss(binding.stream_ref, item.fact.when, item.fact.when)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_22

```diff
# custom_components.heima.v3.runtime.queue_loss.x_fact_queue_loss__mutmut_22: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -7,5 +7,5 @@
     if item.candidate.kind != binding.kind:
         raise ValueError("Fact loss kind does not match its stream")
     if (item.fact.fact_type, item.fact.where) != (binding.fact_type, binding.where):
-        raise ValueError("Fact loss identity does not match its stream")
+        raise ValueError("FACT LOSS IDENTITY DOES NOT MATCH ITS STREAM")
     return StreamQueueLoss(binding.stream_ref, item.fact.when, item.fact.when)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_3

```diff
# custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_3: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -1,6 +1,6 @@
 def merge_stream_losses(left: StreamQueueLoss, right: StreamQueueLoss) -> StreamQueueLoss:
     if type(left) is not StreamQueueLoss:
-        raise TypeError("Loss merge requires stream markers")
+        raise TypeError(None)
     if type(right) is not StreamQueueLoss:
         raise TypeError("Loss merge requires stream markers")
     if left.stream_ref != right.stream_ref:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_4

```diff
# custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_4: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -1,6 +1,6 @@
 def merge_stream_losses(left: StreamQueueLoss, right: StreamQueueLoss) -> StreamQueueLoss:
     if type(left) is not StreamQueueLoss:
-        raise TypeError("Loss merge requires stream markers")
+        raise TypeError("XXLoss merge requires stream markersXX")
     if type(right) is not StreamQueueLoss:
         raise TypeError("Loss merge requires stream markers")
     if left.stream_ref != right.stream_ref:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_5

```diff
# custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_5: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -1,6 +1,6 @@
 def merge_stream_losses(left: StreamQueueLoss, right: StreamQueueLoss) -> StreamQueueLoss:
     if type(left) is not StreamQueueLoss:
-        raise TypeError("Loss merge requires stream markers")
+        raise TypeError("loss merge requires stream markers")
     if type(right) is not StreamQueueLoss:
         raise TypeError("Loss merge requires stream markers")
     if left.stream_ref != right.stream_ref:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_6

```diff
# custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_6: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -1,6 +1,6 @@
 def merge_stream_losses(left: StreamQueueLoss, right: StreamQueueLoss) -> StreamQueueLoss:
     if type(left) is not StreamQueueLoss:
-        raise TypeError("Loss merge requires stream markers")
+        raise TypeError("LOSS MERGE REQUIRES STREAM MARKERS")
     if type(right) is not StreamQueueLoss:
         raise TypeError("Loss merge requires stream markers")
     if left.stream_ref != right.stream_ref:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_9

```diff
# custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_9: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,7 +2,7 @@
     if type(left) is not StreamQueueLoss:
         raise TypeError("Loss merge requires stream markers")
     if type(right) is not StreamQueueLoss:
-        raise TypeError("Loss merge requires stream markers")
+        raise TypeError(None)
     if left.stream_ref != right.stream_ref:
         raise ValueError("Cannot merge losses from different streams")
     return StreamQueueLoss(
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_10

```diff
# custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_10: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,7 +2,7 @@
     if type(left) is not StreamQueueLoss:
         raise TypeError("Loss merge requires stream markers")
     if type(right) is not StreamQueueLoss:
-        raise TypeError("Loss merge requires stream markers")
+        raise TypeError("XXLoss merge requires stream markersXX")
     if left.stream_ref != right.stream_ref:
         raise ValueError("Cannot merge losses from different streams")
     return StreamQueueLoss(
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_11

```diff
# custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_11: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,7 +2,7 @@
     if type(left) is not StreamQueueLoss:
         raise TypeError("Loss merge requires stream markers")
     if type(right) is not StreamQueueLoss:
-        raise TypeError("Loss merge requires stream markers")
+        raise TypeError("loss merge requires stream markers")
     if left.stream_ref != right.stream_ref:
         raise ValueError("Cannot merge losses from different streams")
     return StreamQueueLoss(
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_12

```diff
# custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_12: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,7 +2,7 @@
     if type(left) is not StreamQueueLoss:
         raise TypeError("Loss merge requires stream markers")
     if type(right) is not StreamQueueLoss:
-        raise TypeError("Loss merge requires stream markers")
+        raise TypeError("LOSS MERGE REQUIRES STREAM MARKERS")
     if left.stream_ref != right.stream_ref:
         raise ValueError("Cannot merge losses from different streams")
     return StreamQueueLoss(
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_14

```diff
# custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_14: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -4,7 +4,7 @@
     if type(right) is not StreamQueueLoss:
         raise TypeError("Loss merge requires stream markers")
     if left.stream_ref != right.stream_ref:
-        raise ValueError("Cannot merge losses from different streams")
+        raise ValueError(None)
     return StreamQueueLoss(
         left.stream_ref,
         min(left.first_lost_at, right.first_lost_at),
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_15

```diff
# custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_15: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -4,7 +4,7 @@
     if type(right) is not StreamQueueLoss:
         raise TypeError("Loss merge requires stream markers")
     if left.stream_ref != right.stream_ref:
-        raise ValueError("Cannot merge losses from different streams")
+        raise ValueError("XXCannot merge losses from different streamsXX")
     return StreamQueueLoss(
         left.stream_ref,
         min(left.first_lost_at, right.first_lost_at),
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_16

```diff
# custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_16: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -4,7 +4,7 @@
     if type(right) is not StreamQueueLoss:
         raise TypeError("Loss merge requires stream markers")
     if left.stream_ref != right.stream_ref:
-        raise ValueError("Cannot merge losses from different streams")
+        raise ValueError("cannot merge losses from different streams")
     return StreamQueueLoss(
         left.stream_ref,
         min(left.first_lost_at, right.first_lost_at),
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_17

```diff
# custom_components.heima.v3.runtime.queue_loss.x_merge_stream_losses__mutmut_17: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -4,7 +4,7 @@
     if type(right) is not StreamQueueLoss:
         raise TypeError("Loss merge requires stream markers")
     if left.stream_ref != right.stream_ref:
-        raise ValueError("Cannot merge losses from different streams")
+        raise ValueError("CANNOT MERGE LOSSES FROM DIFFERENT STREAMS")
     return StreamQueueLoss(
         left.stream_ref,
         min(left.first_lost_at, right.first_lost_at),
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁGlobalQueueLossǁ__post_init____mutmut_7

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁGlobalQueueLossǁ__post_init____mutmut_7: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,7 +2,7 @@
     _loss_range(self.first_lost_at, self.last_lost_at)
     parse_instant(self.invalidated_at)
     if self.first_lost_at > self.invalidated_at:
-        raise ValueError("Global loss cannot start after its invalidation")
+        raise ValueError(None)
     if type(self.invalidation_order) is not AppendOrder:
         raise TypeError("Global invalidation requires AppendOrder")
     AppendOrder.__post_init__(self.invalidation_order)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁGlobalQueueLossǁ__post_init____mutmut_8

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁGlobalQueueLossǁ__post_init____mutmut_8: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,7 +2,7 @@
     _loss_range(self.first_lost_at, self.last_lost_at)
     parse_instant(self.invalidated_at)
     if self.first_lost_at > self.invalidated_at:
-        raise ValueError("Global loss cannot start after its invalidation")
+        raise ValueError("XXGlobal loss cannot start after its invalidationXX")
     if type(self.invalidation_order) is not AppendOrder:
         raise TypeError("Global invalidation requires AppendOrder")
     AppendOrder.__post_init__(self.invalidation_order)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁGlobalQueueLossǁ__post_init____mutmut_9

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁGlobalQueueLossǁ__post_init____mutmut_9: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,7 +2,7 @@
     _loss_range(self.first_lost_at, self.last_lost_at)
     parse_instant(self.invalidated_at)
     if self.first_lost_at > self.invalidated_at:
-        raise ValueError("Global loss cannot start after its invalidation")
+        raise ValueError("global loss cannot start after its invalidation")
     if type(self.invalidation_order) is not AppendOrder:
         raise TypeError("Global invalidation requires AppendOrder")
     AppendOrder.__post_init__(self.invalidation_order)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁGlobalQueueLossǁ__post_init____mutmut_10

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁGlobalQueueLossǁ__post_init____mutmut_10: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -2,7 +2,7 @@
     _loss_range(self.first_lost_at, self.last_lost_at)
     parse_instant(self.invalidated_at)
     if self.first_lost_at > self.invalidated_at:
-        raise ValueError("Global loss cannot start after its invalidation")
+        raise ValueError("GLOBAL LOSS CANNOT START AFTER ITS INVALIDATION")
     if type(self.invalidation_order) is not AppendOrder:
         raise TypeError("Global invalidation requires AppendOrder")
     AppendOrder.__post_init__(self.invalidation_order)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁGlobalQueueLossǁ__post_init____mutmut_13

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁGlobalQueueLossǁ__post_init____mutmut_13: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -4,6 +4,6 @@
     if self.first_lost_at > self.invalidated_at:
         raise ValueError("Global loss cannot start after its invalidation")
     if type(self.invalidation_order) is not AppendOrder:
-        raise TypeError("Global invalidation requires AppendOrder")
+        raise TypeError(None)
     AppendOrder.__post_init__(self.invalidation_order)
     self.projection()
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁGlobalQueueLossǁ__post_init____mutmut_14

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁGlobalQueueLossǁ__post_init____mutmut_14: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -4,6 +4,6 @@
     if self.first_lost_at > self.invalidated_at:
         raise ValueError("Global loss cannot start after its invalidation")
     if type(self.invalidation_order) is not AppendOrder:
-        raise TypeError("Global invalidation requires AppendOrder")
+        raise TypeError("XXGlobal invalidation requires AppendOrderXX")
     AppendOrder.__post_init__(self.invalidation_order)
     self.projection()
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁGlobalQueueLossǁ__post_init____mutmut_15

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁGlobalQueueLossǁ__post_init____mutmut_15: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -4,6 +4,6 @@
     if self.first_lost_at > self.invalidated_at:
         raise ValueError("Global loss cannot start after its invalidation")
     if type(self.invalidation_order) is not AppendOrder:
-        raise TypeError("Global invalidation requires AppendOrder")
+        raise TypeError("global invalidation requires appendorder")
     AppendOrder.__post_init__(self.invalidation_order)
     self.projection()
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.xǁGlobalQueueLossǁ__post_init____mutmut_16

```diff
# custom_components.heima.v3.runtime.queue_loss.xǁGlobalQueueLossǁ__post_init____mutmut_16: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -4,6 +4,6 @@
     if self.first_lost_at > self.invalidated_at:
         raise ValueError("Global loss cannot start after its invalidation")
     if type(self.invalidation_order) is not AppendOrder:
-        raise TypeError("Global invalidation requires AppendOrder")
+        raise TypeError("GLOBAL INVALIDATION REQUIRES APPENDORDER")
     AppendOrder.__post_init__(self.invalidation_order)
     self.projection()
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_7

```diff
# custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_7: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -9,7 +9,7 @@
     """Fold replaced stream markers into the one global historical extent."""
     _loss_range(first, last)
     if type(replaced_losses) is not tuple:
-        raise TypeError("Replaced loss markers require an immutable snapshot")
+        raise TypeError(None)
     for loss in replaced_losses:
         if type(loss) is not StreamQueueLoss:
             raise TypeError("Replaced loss requires a stream marker")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_8

```diff
# custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_8: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -9,7 +9,7 @@
     """Fold replaced stream markers into the one global historical extent."""
     _loss_range(first, last)
     if type(replaced_losses) is not tuple:
-        raise TypeError("Replaced loss markers require an immutable snapshot")
+        raise TypeError("XXReplaced loss markers require an immutable snapshotXX")
     for loss in replaced_losses:
         if type(loss) is not StreamQueueLoss:
             raise TypeError("Replaced loss requires a stream marker")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_9

```diff
# custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_9: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -9,7 +9,7 @@
     """Fold replaced stream markers into the one global historical extent."""
     _loss_range(first, last)
     if type(replaced_losses) is not tuple:
-        raise TypeError("Replaced loss markers require an immutable snapshot")
+        raise TypeError("replaced loss markers require an immutable snapshot")
     for loss in replaced_losses:
         if type(loss) is not StreamQueueLoss:
             raise TypeError("Replaced loss requires a stream marker")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_10

```diff
# custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_10: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -9,7 +9,7 @@
     """Fold replaced stream markers into the one global historical extent."""
     _loss_range(first, last)
     if type(replaced_losses) is not tuple:
-        raise TypeError("Replaced loss markers require an immutable snapshot")
+        raise TypeError("REPLACED LOSS MARKERS REQUIRE AN IMMUTABLE SNAPSHOT")
     for loss in replaced_losses:
         if type(loss) is not StreamQueueLoss:
             raise TypeError("Replaced loss requires a stream marker")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_13

```diff
# custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_13: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -12,7 +12,7 @@
         raise TypeError("Replaced loss markers require an immutable snapshot")
     for loss in replaced_losses:
         if type(loss) is not StreamQueueLoss:
-            raise TypeError("Replaced loss requires a stream marker")
+            raise TypeError(None)
         first = min(first, loss.first_lost_at)
         last = max(last, loss.last_lost_at)
     parse_instant(invalidated_at)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_14

```diff
# custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_14: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -12,7 +12,7 @@
         raise TypeError("Replaced loss markers require an immutable snapshot")
     for loss in replaced_losses:
         if type(loss) is not StreamQueueLoss:
-            raise TypeError("Replaced loss requires a stream marker")
+            raise TypeError("XXReplaced loss requires a stream markerXX")
         first = min(first, loss.first_lost_at)
         last = max(last, loss.last_lost_at)
     parse_instant(invalidated_at)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_15

```diff
# custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_15: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -12,7 +12,7 @@
         raise TypeError("Replaced loss markers require an immutable snapshot")
     for loss in replaced_losses:
         if type(loss) is not StreamQueueLoss:
-            raise TypeError("Replaced loss requires a stream marker")
+            raise TypeError("replaced loss requires a stream marker")
         first = min(first, loss.first_lost_at)
         last = max(last, loss.last_lost_at)
     parse_instant(invalidated_at)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_16

```diff
# custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_16: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -12,7 +12,7 @@
         raise TypeError("Replaced loss markers require an immutable snapshot")
     for loss in replaced_losses:
         if type(loss) is not StreamQueueLoss:
-            raise TypeError("Replaced loss requires a stream marker")
+            raise TypeError("REPLACED LOSS REQUIRES A STREAM MARKER")
         first = min(first, loss.first_lost_at)
         last = max(last, loss.last_lost_at)
     parse_instant(invalidated_at)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_29

```diff
# custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_29: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -17,5 +17,5 @@
         last = max(last, loss.last_lost_at)
     parse_instant(invalidated_at)
     if last > invalidated_at:
-        raise ValueError("Opening cannot declare a loss from a future cycle")
+        raise ValueError(None)
     return GlobalQueueLoss(first, last, invalidated_at, order)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_30

```diff
# custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_30: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -17,5 +17,5 @@
         last = max(last, loss.last_lost_at)
     parse_instant(invalidated_at)
     if last > invalidated_at:
-        raise ValueError("Opening cannot declare a loss from a future cycle")
+        raise ValueError("XXOpening cannot declare a loss from a future cycleXX")
     return GlobalQueueLoss(first, last, invalidated_at, order)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_31

```diff
# custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_31: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -17,5 +17,5 @@
         last = max(last, loss.last_lost_at)
     parse_instant(invalidated_at)
     if last > invalidated_at:
-        raise ValueError("Opening cannot declare a loss from a future cycle")
+        raise ValueError("opening cannot declare a loss from a future cycle")
     return GlobalQueueLoss(first, last, invalidated_at, order)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_32

```diff
# custom_components.heima.v3.runtime.queue_loss.x_open_global_loss__mutmut_32: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -17,5 +17,5 @@
         last = max(last, loss.last_lost_at)
     parse_instant(invalidated_at)
     if last > invalidated_at:
-        raise ValueError("Opening cannot declare a loss from a future cycle")
+        raise ValueError("OPENING CANNOT DECLARE A LOSS FROM A FUTURE CYCLE")
     return GlobalQueueLoss(first, last, invalidated_at, order)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_extend_global_loss__mutmut_3

```diff
# custom_components.heima.v3.runtime.queue_loss.x_extend_global_loss__mutmut_3: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -3,7 +3,7 @@
 ) -> GlobalQueueLoss:
     """Ordinary new losses extend the same open epoch, not its invalidation."""
     if type(marker) is not GlobalQueueLoss:
-        raise TypeError("Global extension requires an open global marker")
+        raise TypeError(None)
     _loss_range(first, last)
     return GlobalQueueLoss(
         min(marker.first_lost_at, first),
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_extend_global_loss__mutmut_4

```diff
# custom_components.heima.v3.runtime.queue_loss.x_extend_global_loss__mutmut_4: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -3,7 +3,7 @@
 ) -> GlobalQueueLoss:
     """Ordinary new losses extend the same open epoch, not its invalidation."""
     if type(marker) is not GlobalQueueLoss:
-        raise TypeError("Global extension requires an open global marker")
+        raise TypeError("XXGlobal extension requires an open global markerXX")
     _loss_range(first, last)
     return GlobalQueueLoss(
         min(marker.first_lost_at, first),
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_extend_global_loss__mutmut_5

```diff
# custom_components.heima.v3.runtime.queue_loss.x_extend_global_loss__mutmut_5: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -3,7 +3,7 @@
 ) -> GlobalQueueLoss:
     """Ordinary new losses extend the same open epoch, not its invalidation."""
     if type(marker) is not GlobalQueueLoss:
-        raise TypeError("Global extension requires an open global marker")
+        raise TypeError("global extension requires an open global marker")
     _loss_range(first, last)
     return GlobalQueueLoss(
         min(marker.first_lost_at, first),
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_extend_global_loss__mutmut_6

```diff
# custom_components.heima.v3.runtime.queue_loss.x_extend_global_loss__mutmut_6: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -3,7 +3,7 @@
 ) -> GlobalQueueLoss:
     """Ordinary new losses extend the same open epoch, not its invalidation."""
     if type(marker) is not GlobalQueueLoss:
-        raise TypeError("Global extension requires an open global marker")
+        raise TypeError("GLOBAL EXTENSION REQUIRES AN OPEN GLOBAL MARKER")
     _loss_range(first, last)
     return GlobalQueueLoss(
         min(marker.first_lost_at, first),
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_3

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_3: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -3,7 +3,7 @@
 ) -> GlobalQueueLoss:
     """Advance only for a further irreducible loss; never acknowledge a baseline."""
     if type(marker) is not GlobalQueueLoss:
-        raise TypeError("Invalidation advancement requires an open global marker")
+        raise TypeError(None)
     parse_instant(when)
     if type(order) is not AppendOrder:
         raise TypeError("Invalidation advancement requires AppendOrder")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_4

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_4: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -3,7 +3,7 @@
 ) -> GlobalQueueLoss:
     """Advance only for a further irreducible loss; never acknowledge a baseline."""
     if type(marker) is not GlobalQueueLoss:
-        raise TypeError("Invalidation advancement requires an open global marker")
+        raise TypeError("XXInvalidation advancement requires an open global markerXX")
     parse_instant(when)
     if type(order) is not AppendOrder:
         raise TypeError("Invalidation advancement requires AppendOrder")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_5

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_5: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -3,7 +3,7 @@
 ) -> GlobalQueueLoss:
     """Advance only for a further irreducible loss; never acknowledge a baseline."""
     if type(marker) is not GlobalQueueLoss:
-        raise TypeError("Invalidation advancement requires an open global marker")
+        raise TypeError("invalidation advancement requires an open global marker")
     parse_instant(when)
     if type(order) is not AppendOrder:
         raise TypeError("Invalidation advancement requires AppendOrder")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_6

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_6: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -3,7 +3,7 @@
 ) -> GlobalQueueLoss:
     """Advance only for a further irreducible loss; never acknowledge a baseline."""
     if type(marker) is not GlobalQueueLoss:
-        raise TypeError("Invalidation advancement requires an open global marker")
+        raise TypeError("INVALIDATION ADVANCEMENT REQUIRES AN OPEN GLOBAL MARKER")
     parse_instant(when)
     if type(order) is not AppendOrder:
         raise TypeError("Invalidation advancement requires AppendOrder")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_10

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_10: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -6,7 +6,7 @@
         raise TypeError("Invalidation advancement requires an open global marker")
     parse_instant(when)
     if type(order) is not AppendOrder:
-        raise TypeError("Invalidation advancement requires AppendOrder")
+        raise TypeError(None)
     AppendOrder.__post_init__(order)
     before = marker.invalidation_order
     position, previous = (order.cycle_id, order.ordinal), (before.cycle_id, before.ordinal)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_11

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_11: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -6,7 +6,7 @@
         raise TypeError("Invalidation advancement requires an open global marker")
     parse_instant(when)
     if type(order) is not AppendOrder:
-        raise TypeError("Invalidation advancement requires AppendOrder")
+        raise TypeError("XXInvalidation advancement requires AppendOrderXX")
     AppendOrder.__post_init__(order)
     before = marker.invalidation_order
     position, previous = (order.cycle_id, order.ordinal), (before.cycle_id, before.ordinal)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_12

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_12: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -6,7 +6,7 @@
         raise TypeError("Invalidation advancement requires an open global marker")
     parse_instant(when)
     if type(order) is not AppendOrder:
-        raise TypeError("Invalidation advancement requires AppendOrder")
+        raise TypeError("invalidation advancement requires appendorder")
     AppendOrder.__post_init__(order)
     before = marker.invalidation_order
     position, previous = (order.cycle_id, order.ordinal), (before.cycle_id, before.ordinal)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_13

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_13: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -6,7 +6,7 @@
         raise TypeError("Invalidation advancement requires an open global marker")
     parse_instant(when)
     if type(order) is not AppendOrder:
-        raise TypeError("Invalidation advancement requires AppendOrder")
+        raise TypeError("INVALIDATION ADVANCEMENT REQUIRES APPENDORDER")
     AppendOrder.__post_init__(order)
     before = marker.invalidation_order
     position, previous = (order.cycle_id, order.ordinal), (before.cycle_id, before.ordinal)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_18

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_18: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -11,7 +11,7 @@
     before = marker.invalidation_order
     position, previous = (order.cycle_id, order.ordinal), (before.cycle_id, before.ordinal)
     if position < previous:
-        raise ValueError("Global invalidation order cannot regress")
+        raise ValueError(None)
     if position == previous:
         if when != marker.invalidated_at:
             raise ValueError("One invalidation boundary must have one instant")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_19

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_19: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -11,7 +11,7 @@
     before = marker.invalidation_order
     position, previous = (order.cycle_id, order.ordinal), (before.cycle_id, before.ordinal)
     if position < previous:
-        raise ValueError("Global invalidation order cannot regress")
+        raise ValueError("XXGlobal invalidation order cannot regressXX")
     if position == previous:
         if when != marker.invalidated_at:
             raise ValueError("One invalidation boundary must have one instant")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_20

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_20: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -11,7 +11,7 @@
     before = marker.invalidation_order
     position, previous = (order.cycle_id, order.ordinal), (before.cycle_id, before.ordinal)
     if position < previous:
-        raise ValueError("Global invalidation order cannot regress")
+        raise ValueError("global invalidation order cannot regress")
     if position == previous:
         if when != marker.invalidated_at:
             raise ValueError("One invalidation boundary must have one instant")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_21

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_21: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -11,7 +11,7 @@
     before = marker.invalidation_order
     position, previous = (order.cycle_id, order.ordinal), (before.cycle_id, before.ordinal)
     if position < previous:
-        raise ValueError("Global invalidation order cannot regress")
+        raise ValueError("GLOBAL INVALIDATION ORDER CANNOT REGRESS")
     if position == previous:
         if when != marker.invalidated_at:
             raise ValueError("One invalidation boundary must have one instant")
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_24

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_24: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -14,7 +14,7 @@
         raise ValueError("Global invalidation order cannot regress")
     if position == previous:
         if when != marker.invalidated_at:
-            raise ValueError("One invalidation boundary must have one instant")
+            raise ValueError(None)
         return marker
     if order.cycle_id == before.cycle_id:
         if when != marker.invalidated_at:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_25

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_25: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -14,7 +14,7 @@
         raise ValueError("Global invalidation order cannot regress")
     if position == previous:
         if when != marker.invalidated_at:
-            raise ValueError("One invalidation boundary must have one instant")
+            raise ValueError("XXOne invalidation boundary must have one instantXX")
         return marker
     if order.cycle_id == before.cycle_id:
         if when != marker.invalidated_at:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_26

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_26: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -14,7 +14,7 @@
         raise ValueError("Global invalidation order cannot regress")
     if position == previous:
         if when != marker.invalidated_at:
-            raise ValueError("One invalidation boundary must have one instant")
+            raise ValueError("one invalidation boundary must have one instant")
         return marker
     if order.cycle_id == before.cycle_id:
         if when != marker.invalidated_at:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_27

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_27: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -14,7 +14,7 @@
         raise ValueError("Global invalidation order cannot regress")
     if position == previous:
         if when != marker.invalidated_at:
-            raise ValueError("One invalidation boundary must have one instant")
+            raise ValueError("ONE INVALIDATION BOUNDARY MUST HAVE ONE INSTANT")
         return marker
     if order.cycle_id == before.cycle_id:
         if when != marker.invalidated_at:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_30

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_30: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -18,7 +18,7 @@
         return marker
     if order.cycle_id == before.cycle_id:
         if when != marker.invalidated_at:
-            raise ValueError("One cycle must have one instant")
+            raise ValueError(None)
     elif when <= marker.invalidated_at:
         raise ValueError("A later invalidation cycle needs a later instant")
     if when < marker.last_lost_at:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_31

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_31: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -18,7 +18,7 @@
         return marker
     if order.cycle_id == before.cycle_id:
         if when != marker.invalidated_at:
-            raise ValueError("One cycle must have one instant")
+            raise ValueError("XXOne cycle must have one instantXX")
     elif when <= marker.invalidated_at:
         raise ValueError("A later invalidation cycle needs a later instant")
     if when < marker.last_lost_at:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_32

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_32: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -18,7 +18,7 @@
         return marker
     if order.cycle_id == before.cycle_id:
         if when != marker.invalidated_at:
-            raise ValueError("One cycle must have one instant")
+            raise ValueError("one cycle must have one instant")
     elif when <= marker.invalidated_at:
         raise ValueError("A later invalidation cycle needs a later instant")
     if when < marker.last_lost_at:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_33

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_33: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -18,7 +18,7 @@
         return marker
     if order.cycle_id == before.cycle_id:
         if when != marker.invalidated_at:
-            raise ValueError("One cycle must have one instant")
+            raise ValueError("ONE CYCLE MUST HAVE ONE INSTANT")
     elif when <= marker.invalidated_at:
         raise ValueError("A later invalidation cycle needs a later instant")
     if when < marker.last_lost_at:
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_35

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_35: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -20,7 +20,7 @@
         if when != marker.invalidated_at:
             raise ValueError("One cycle must have one instant")
     elif when <= marker.invalidated_at:
-        raise ValueError("A later invalidation cycle needs a later instant")
+        raise ValueError(None)
     if when < marker.last_lost_at:
         raise ValueError("Invalidation cannot predate a known lost record")
     return GlobalQueueLoss(marker.first_lost_at, marker.last_lost_at, when, order)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_36

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_36: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -20,7 +20,7 @@
         if when != marker.invalidated_at:
             raise ValueError("One cycle must have one instant")
     elif when <= marker.invalidated_at:
-        raise ValueError("A later invalidation cycle needs a later instant")
+        raise ValueError("XXA later invalidation cycle needs a later instantXX")
     if when < marker.last_lost_at:
         raise ValueError("Invalidation cannot predate a known lost record")
     return GlobalQueueLoss(marker.first_lost_at, marker.last_lost_at, when, order)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_37

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_37: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -20,7 +20,7 @@
         if when != marker.invalidated_at:
             raise ValueError("One cycle must have one instant")
     elif when <= marker.invalidated_at:
-        raise ValueError("A later invalidation cycle needs a later instant")
+        raise ValueError("a later invalidation cycle needs a later instant")
     if when < marker.last_lost_at:
         raise ValueError("Invalidation cannot predate a known lost record")
     return GlobalQueueLoss(marker.first_lost_at, marker.last_lost_at, when, order)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_38

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_38: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -20,7 +20,7 @@
         if when != marker.invalidated_at:
             raise ValueError("One cycle must have one instant")
     elif when <= marker.invalidated_at:
-        raise ValueError("A later invalidation cycle needs a later instant")
+        raise ValueError("A LATER INVALIDATION CYCLE NEEDS A LATER INSTANT")
     if when < marker.last_lost_at:
         raise ValueError("Invalidation cannot predate a known lost record")
     return GlobalQueueLoss(marker.first_lost_at, marker.last_lost_at, when, order)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_40

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_40: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -22,5 +22,5 @@
     elif when <= marker.invalidated_at:
         raise ValueError("A later invalidation cycle needs a later instant")
     if when < marker.last_lost_at:
-        raise ValueError("Invalidation cannot predate a known lost record")
+        raise ValueError(None)
     return GlobalQueueLoss(marker.first_lost_at, marker.last_lost_at, when, order)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_41

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_41: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -22,5 +22,5 @@
     elif when <= marker.invalidated_at:
         raise ValueError("A later invalidation cycle needs a later instant")
     if when < marker.last_lost_at:
-        raise ValueError("Invalidation cannot predate a known lost record")
+        raise ValueError("XXInvalidation cannot predate a known lost recordXX")
     return GlobalQueueLoss(marker.first_lost_at, marker.last_lost_at, when, order)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_42

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_42: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -22,5 +22,5 @@
     elif when <= marker.invalidated_at:
         raise ValueError("A later invalidation cycle needs a later instant")
     if when < marker.last_lost_at:
-        raise ValueError("Invalidation cannot predate a known lost record")
+        raise ValueError("invalidation cannot predate a known lost record")
     return GlobalQueueLoss(marker.first_lost_at, marker.last_lost_at, when, order)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.

## custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_43

```diff
# custom_components.heima.v3.runtime.queue_loss.x_advance_global_invalidation__mutmut_43: survived
--- custom_components/heima/v3/runtime/queue_loss.py
+++ custom_components/heima/v3/runtime/queue_loss.py
@@ -22,5 +22,5 @@
     elif when <= marker.invalidated_at:
         raise ValueError("A later invalidation cycle needs a later instant")
     if when < marker.last_lost_at:
-        raise ValueError("Invalidation cannot predate a known lost record")
+        raise ValueError("INVALIDATION CANNOT PREDATE A KNOWN LOST RECORD")
     return GlobalQueueLoss(marker.first_lost_at, marker.last_lost_at, when, order)
```

Equivalent under the contract: only generic exception prose changes. The exception type, rejection point, marker ranges, invalidation boundary, binding identity and subsequent behavior are unchanged. Exact error wording is not specified.
