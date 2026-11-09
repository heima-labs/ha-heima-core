"""Field-level Layer-8 preview differences."""


def object_diff(
    owner_layer: str,
    object_kind: str,
    object_id: str,
    operation: str,
    before: object,
    after: object,
) -> dict[str, object]:
    """Compare canonical definitions at leaf paths, including array indices."""
    fields: list[dict[str, object]] = []
    missing = object()

    def visit(old: object, new: object, path: str) -> None:
        if old is not missing and new is not missing and old == new:
            return
        if isinstance(old, dict) and new is not missing and not isinstance(new, dict):
            fields.append({"field_path": path, "old": old, "new": new})
            return
        if isinstance(new, dict) and old is not missing and not isinstance(old, dict):
            fields.append({"field_path": path, "old": old, "new": new})
            return
        if isinstance(old, dict) or isinstance(new, dict):
            old_map = old if isinstance(old, dict) else {}
            new_map = new if isinstance(new, dict) else {}
            for key in sorted(old_map.keys() | new_map.keys()):
                escaped = str(key).replace("~", "~0").replace("/", "~1")
                visit(old_map.get(key, missing), new_map.get(key, missing), f"{path}/{escaped}")
            return
        if (
            isinstance(old, (list, tuple))
            and new is not missing
            and not isinstance(new, (list, tuple))
        ):
            fields.append({"field_path": path, "old": old, "new": new})
            return
        if (
            isinstance(new, (list, tuple))
            and old is not missing
            and not isinstance(old, (list, tuple))
        ):
            fields.append({"field_path": path, "old": old, "new": new})
            return
        if isinstance(old, (list, tuple)) or isinstance(new, (list, tuple)):
            old_array = old if isinstance(old, (list, tuple)) else ()
            new_array = new if isinstance(new, (list, tuple)) else ()
            for index in range(max(len(old_array), len(new_array))):
                visit(
                    old_array[index] if index < len(old_array) else missing,
                    new_array[index] if index < len(new_array) else missing,
                    f"{path}/{index}",
                )
            return
        fields.append(
            {
                "field_path": path,
                "old": None if old is missing else old,
                "new": None if new is missing else new,
            }
        )

    visit(
        missing if operation == "add" else before, missing if operation == "remove" else after, ""
    )
    return {
        "owner_layer": owner_layer,
        "object_kind": object_kind,
        "object_id": object_id,
        "operation": operation,
        "fields": fields,
    }
