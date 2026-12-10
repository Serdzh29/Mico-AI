"""Запускает заглушку MCP как uvx/npx: сначала пишет строки «скачивания» в stderr. Для tests/test_agent_progress.py."""
import os
import runpy
import sys

sys.stderr.write("Downloading windows-mcp==0.9.0\n")
sys.stderr.flush()
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fake_mcp_server.py"), run_name="__main__")
