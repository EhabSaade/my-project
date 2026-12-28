"""SC8: the MCP server, called the way an agent calls it (no AI here)."""
import json

import cache_server
from cache_server import mcp

GOOD = {"l1_size_kb": 32, "l1_ways": 8, "l2_size_kb": 256, "l2_ways": 8,
        "block_bytes": 64, "policy": "LRU", "inclusive": True}


async def call(name, args):
    """Helper (not a test): call one tool on the menu and read its JSON answer."""
    result = await mcp.call_tool(name, args)
    return json.loads(result.content[0].text)


async def test_sc8_one_tool_on_the_menu_and_no_search_tool():
    names = {tool.name for tool in await mcp.list_tools()}
    assert names == {"evaluate_design"}


async def test_sc8_answer_is_the_grounds_number_with_the_limits():
    out = await call("evaluate_design", GOOD)
    expected = cache_server.ground.evaluate(GOOD)
    assert out["amat_mean"] == expected["amat_mean"]
    assert out["per_workload"] == expected["per_workload"]
    assert out["limits"]["capacity_budget_kb"] == cache_server.ground.CAPACITY_BUDGET_KB
    assert out["run_id"] == 1


async def test_sc8_refused_design_comes_back_as_text():
    out = await call("evaluate_design", {**GOOD, "l1_size_kb": 16, "l2_size_kb": 512})
    assert "budget" in out["error"] and "limits" in out


async def test_sc8_every_call_is_in_the_record():
    await call("evaluate_design", GOOD)
    await call("evaluate_design", {**GOOD, "l1_ways": 3})
    lines = [json.loads(line) for line in cache_server.LOG.read_text().splitlines()]
    assert [x["run_id"] for x in lines] == [1, 2]
    assert lines[0]["inputs"] == GOOD and "error" in lines[1]["answer"]
