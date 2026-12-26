from fastmcp import FastMCP

from app import app

mcp = FastMCP.from_fastapi(
    app=app,
    name="CarPulse",
    route_maps=[RouteMap(pattern=r"^/posters$", mcp_type=MCPType.EXCLUDE)],
)