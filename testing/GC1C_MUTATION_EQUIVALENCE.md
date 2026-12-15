# GC-1c mutation equivalence

Scoped `qualifying_weather_sensor` run on base `ba98904e`: 25 selected,
23 killed, two survivors. A focused test killed `__mutmut_7` by showing that
a Mapping interpretation cannot qualify as a wind reading.

`__mutmut_20` replaces `binding.entity_id.partition(".")[0]` with
`rpartition(".")[0]`. A valid HA entity id has the `domain.object_id` shape,
so both return the same domain. An additional dot is outside that entity-id
contract. The mutant is equivalent for every valid bound entity.
