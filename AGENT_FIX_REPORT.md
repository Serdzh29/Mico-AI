# Mico AI Agent Fix Report

## Changes
- Fixed MCP JSON-schema `number` arguments being interpreted as integers and silently truncated (e.g. 2.75 -> 2). They are now parsed as floating-point values.
- Added finite-number validation, rejecting NaN/Infinity values.
- Updated agent tool descriptions to distinguish integer and fractional numbers.
- Added regression coverage for decimal values and invalid non-finite numbers.

## Verification
- Agent-focused pytest set: **158 passed**.
- `tests/test_winmcp.py`: **23 checks passed**.
- `python -m compileall -q core win ui`: passed.
- Full pytest collection is blocked by 5 unrelated/pre-existing collection failures in this environment (Fernet stub/dependency, build channel expectation, screenshot-components test, updatecheck test). Agent-focused tests still pass.

## Notes
Windows-only live integration with the installed Edge browser and real Windows-MCP cannot be exercised in this Linux sandbox. Please test the included build on your Windows PC with the agents enabled; the automated checks cover the MCP client and agent orchestration logic with mock servers.
