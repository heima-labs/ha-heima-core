"""I6a public panel and CA4-178 first-start acceptance in the isolated lab."""

from tests.v3.live_ha import lab_session

SCENARIO = r"""
async def scenario(args, session, connect):
    admin = await connect(args["admin"])
    resident = await connect(args["resident"])
    panels_admin = await admin.cmd("get_panels")
    panels_resident = await resident.cmd("get_panels")
    assert "heima" in panels_admin and "heima" in panels_resident
    assert not panels_admin["heima"].get("require_admin", False)
    admin_result = await admin.cmd("heima/v3/session")
    resident_result = await resident.cmd("heima/v3/session")
    assert admin_result["roles"] == ["administrator"]
    assert resident_result["roles"] == []
    assert admin_result["composed_generation_id"] is None
    assert resident_result["composed_generation_id"] is None
    async with session.get("http://127.0.0.1:8123/heima_static/heima-panel-v3.js") as response:
        assert response.status == 200, response.status
        body = await response.read()
        assert b"heima-v3-panel" in body
    return {"panels": "both", "bundle": 200, "session": "admin and non-admin first start"}
"""

if __name__ == "__main__":
    with lab_session.lab_session(prefix="heima-i6a") as lab:
        result = lab.in_container("I6a panel acceptance", SCENARIO, lab.tokens())
        print("I6a acceptance:", result, flush=True)
