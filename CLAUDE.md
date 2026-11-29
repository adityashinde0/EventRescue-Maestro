# Claude Code Guidelines & Build Commands

Refer to [AGENTS.md](AGENTS.md) for full architectural invariants, JSON schema specifications, and safety gate definitions.

## Quick Commands
- Run all tests: `pytest -p no:cacheprovider -q tests`
- Verify contracts: `python3 scripts/verify_phase1_contracts.py`
- Run 12 evaluation scenarios: `python3 scripts/run_event_rescue.py --all`
- Full system audit: `python3 scripts/audit_frontend_and_backend.py`
- Run UiPath Coded Agent: `python3 src/agent_entrypoint.py --scenario E-01 --auto-approve`
- MCP Server tools list: `echo '{"jsonrpc":"2.0","id":1,"method":"tools/list"}' | python3 src/mcp_server.py`
