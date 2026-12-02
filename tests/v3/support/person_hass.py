"""Minimal HA Person registry for snapshot and restart tests."""

from types import SimpleNamespace


def _person_hass(*, items=(), entities=(), data=True, platform="person", users=()):
    class Collection:
        def async_items(self):
            return list(items)

    registry = SimpleNamespace(
        async_get=lambda _hass: SimpleNamespace(
            entities={
                f"person.{unique_id}": SimpleNamespace(
                    domain="person",
                    platform=platform,
                    unique_id=unique_id,
                    entity_id=f"person.{unique_id}",
                )
                for unique_id in entities
            }
        )
    )
    area = SimpleNamespace(async_get=lambda _hass: SimpleNamespace(areas={}))

    async def async_get_users():
        return [SimpleNamespace(id=user_id) for user_id in users]

    hass = SimpleNamespace(
        states=SimpleNamespace(get=lambda _entity_id: None),
        data={"person": (Collection(), Collection(), object())} if data else {},
        auth=SimpleNamespace(async_get_users=async_get_users),
    )
    return hass, lambda name: registry if name.endswith("entity_registry") else area
