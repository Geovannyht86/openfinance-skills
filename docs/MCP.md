# OpenFinance MCP preview

Local stdio server using the official Python MCP SDK v2. No credentials, remote endpoints or production access. Tools calculate illustrative monthly amortization and total interest without fees or insurance.

From a reviewed checkout, create an isolated Python environment and install mcp_server/requirements.txt. Launch mcp_server/server.py with that environment's Python interpreter. Configure the host to use absolute paths. See https://py.sdk.modelcontextprotocol.io/run/ .

Do not expose this server over a public network. Dependency locking, protocol integration tests and Claude runtime verification are required before release. Existing skills do not automatically connect to this server.
