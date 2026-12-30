from fastmcp import FastMCP
from fastmcp.server.providers.openapi import RouteMap, MCPType

from app import app

mcp = FastMCP.from_fastapi(
    app=app,
    name="AI Resume Analyzer",
    route_maps=[
        RouteMap(pattern=r"^/analyze-text$", mcp_type=MCPType.TOOL),
        RouteMap(pattern=r".*", mcp_type=MCPType.EXCLUDE),
    ],
)

if __name__ == "__main__":
    mcp.run()