# **KinetiFi: Casper MCP Server Reverse-Engineering Walkthrough**

**Purpose:** This document outlines the step-by-step methodology for porting the official C\#-based Casper Model Context Protocol (MCP) Server into a native, high-performance Python implementation for the KinetiFi Agentic Orchestrator.

**Core Directive for AI Agents:** Do NOT attempt to port the entire repository in one prompt. Follow these phases sequentially to ensure architectural integrity, adhering to native Python async patterns and avoiding C\# design anti-patterns (e.g., heavy dependency injection).

## **Phase 1: Reconnaissance & Context Loading (Read-Only)**

Before writing any Python code, the agent must understand the C\# schema and data contracts.

1. **Clone the Source:** Clone the official Casper C\# MCP Server repository to a local directory (e.g., /reference/casper-mcp-csharp).  
2. **Identify Target Files:** Direct the agent to read only the core interface files.  
   * *Target Directories:* Look for Controllers/, Services/, or files containing RpcMethod or Tool attributes.  
   * *Target Schemas:* Locate any schema.json or data transfer object (DTO) models representing the Casper RPC requests.  
3. **Agent Prompt (Phase 1):** \> *"Antigravity: Analyze the Services/ directory in the Casper C\# repo. Map out the JSON-RPC interface and list every tool exposed to the LLM. Do not write implementation code yet. Output a markdown table containing: Tool Name, Input Arguments (with types), and Expected Output."*

## **Phase 2: Blueprinting the Python Schema**

Once the tool signatures are mapped, generate the Python blueprint using the official mcp Python SDK.

1. **Scaffold the Server:** Create the new Python directory structure:  
   /mcp-server-casper  
   ├── server.py         \# Main MCP transport initialization  
   ├── tools/            \# Python implementations of Casper RPC calls  
   │   ├── balance.py  
   │   ├── yield\_scan.py \# KinetiFi custom tool  
   │   └── ...  
   └── utils/            \# Casper SDK Python wrapper utilities

2. **Generate Tool Signatures:** Convert the C\# tool definitions into Python @mcp.tool() decorators. Ensure type hints (pydantic models) exactly match the expected JSON schemas.  
3. **Agent Prompt (Phase 2):***"Antigravity: Using the tool map from Phase 1, generate the empty Python function signatures in server.py. Decorate them with @mcp.tool(). Use pydantic for strict type enforcement on the arguments. Ensure the docstrings are highly descriptive, as the LLM relies on them for tool discovery."*

## **Phase 3: The Native Python Implementation (Translation)**

This is where the actual logic is written. We will swap the C\# Casper SDK calls for Python equivalents.

1. **The SDK Swap:** Use the Casper Python SDK (or raw aiohttp RPC calls if the SDK lacks async support) to query the Casper Testnet.  
2. **Context Optimization (The KinetiFi Rule):** The C\# server likely returns massive, verbose JSON objects from the blockchain. **DO NOT port this behavior.** \* *Modification:* Your Python tools must parse the raw RPC response and return only the **"Delta"** or the specific data requested to save LLM context window tokens.  
3. **Agent Prompt (Phase 3):***"Antigravity: Implement the get\_account\_balance and get\_pool\_state tools. Use aiohttp to asynchronously query the Casper Testnet RPC. Parse the response and return ONLY the numeric balances or yield APY in a clean JSON object. Keep the latency under 500ms."*

## **Phase 4: Integration & Handshake Testing**

With the server scaffolded and tools implemented, test the transport layer.

1. **Setup Stdio Transport:** For standard MCP integration (like Claude Desktop or Cursor), the server should communicate via standard input/output (stdio).  
2. **Run the Handshake:** \* Configure your IDE (or Claude Desktop claude\_desktop\_config.json) to point to your new Python script.  
   * Example config entry:  
     "mcpServers": {  
       "casper-python-mcp": {  
         "command": "python3",  
         "args": \["/path/to/mcp-server-casper/server.py"\]  
       }  
     }

3. **Agent Prompt (Phase 4):***"Antigravity: We are ready to test. Review server.py to ensure the mcp.server.stdio.stdio\_server() transport is correctly initialized. Once verified, I will restart the IDE context to trigger the MCP handshake and verify tool discovery."*

## **Phase 5: KinetiFi Custom "Informant" Tools**

Once the base Casper functionality is ported, inject KinetiFi's specific "Bag of Tricks."

1. **Add yield\_scan:** Create a tool that queries specific Casper DeFi protocols (e.g., testnet DEXs) to return current yield spreads.  
2. **Add portfolio\_fetch:** Create a tool that aggregates the user's balances across both Mantle and Casper, formatting it into a unified "Global State" object for the LLM Reasoner.