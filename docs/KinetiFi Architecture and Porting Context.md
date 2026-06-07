# **KinetiFi Project Reference: Casper Buildathon 2026 Port**

## **1\. Project Overview**

Project Path: "/home/tmalone1250/ToshibaDrive/Dev/DoraHacks/casper_network_buildathon_2026/Kinetifi"

KinetiFi is an Agentic DeFi Orchestrator. It uses a Python-based core (The "Reasoner") to manage cross-chain intent and portfolio optimization. We are porting KinetiFi to the Casper Network to compete in the "Casper Agentic Buildathon 2026."

## **2\. Technical Core: The Controller Pattern**

KinetiFi follows a strict hierarchical division between "Skills" and "Informants":

* **Skills CLI (Internal Engine):** Deterministic, high-speed Python routines for mechanical execution (signing, broadcasting, gas management).  
* **MCP Server (Informant Gateway):** The interface for LLMs to query state, discover tools, and reason about cross-chain strategies.

## **3\. The Porting Objective**

We are reverse-engineering the C\# Casper MCP Server implementation and recreating it as a **native Python MCP Server**.

### **Key Requirements for the Python MCP Server:**

1. **Language:** Native Python (Asyncio/FastAPI style). NO Dockerized C\# containers.  
2. **Protocol:** Strict adherence to the Model Context Protocol (MCP) spec.  
3. **Transport:** Use the mcp Python SDK for JSON-RPC communication.  
4. **Tool Mapping:**  
   * Map Casper C\# RPC methods to Python equivalents using the Casper Rust SDK bindings.  
   * Expose functions as @mcp.tool() decorators.  
5. **Architectural Constraints:** \* Do not use C\#-style dependency injection.  
   * Use clean, Pythonic async/await patterns.  
   * Maintain a separation between state-fetching (Informant) and strategy execution (Executor).

## **4\. Operational Logic**

* **Reasoning Hierarchy:** \* Python (The "Data Analyst") does the heavy number crunching.  
  * LLM (The "Executive") makes the final go/no-go policy decision.  
* **Token Efficiency:** The MCP server must return "Diffs" or "Deltas" of chain state, not full database snapshots, to minimize context window usage.

## **5\. Buildathon Integration (The "Hero" Feature)**

The project must demonstrate:

1. **Chain Abstraction:** Unified intent parsing regardless of underlying chain (Mantle/Casper).  
2. **Intent-Based Settlement:** Integration with solver networks (UniswapX/Casper-native equivalents) rather than manual bridging.  
3. **Transparency:** Every agentic decision must be logged via the existing decision-log architecture for jury auditability.