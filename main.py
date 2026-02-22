import logging
from mcd_mcp_db import mcp
import mcd_mcp_table_create

import sys

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(message)s",
    stream=sys.stderr,
)

def main():
    # Initialize and run the server
    logging.info("Starting MCD MCP DB server...")
    mcp.run(transport="stdio")
    # mcp.run(transport="sse")


if __name__ == "__main__":
    main()