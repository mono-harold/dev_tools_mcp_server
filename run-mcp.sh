#!/bin/bash
cd /home/harold/mcd/tools/mcd-mcp-server
exec /home/harold/.local/bin/uv run --no-progress python main.py 2>/tmp/mcp-debug.log
