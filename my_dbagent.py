#!/usr/bin/env python3
"""
集成版MCP客户端
直接集成analyzer功能，避免复杂的MCP服务器架构
"""

import asyncio
import json
import logging
import os
import shutil
from contextlib import AsyncExitStack
from typing import Any
import time
import requests

import httpx
from dotenv import load_dotenv
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)

class AnalyzerIntegration:
    """集成的Analyzer功能"""
    
    def __init__(self, analyzer_url: str = "http://localhost:5000"):
        self.analyzer_url = analyzer_url
        self.metadata_cache = None
    
    def get_metadata(self) -> dict:
        """获取元数据"""
        try:
            response = requests.get(f"{self.analyzer_url}/api/metadata", timeout=10)
            if response.status_code == 200:
                self.metadata_cache = response.json()
                return self.metadata_cache
            else:
                logging.error(f"获取元数据失败: HTTP {response.status_code}")
                return {}
        except Exception as e:
            logging.error(f"连接Analyzer失败: {e}")
            return {}
    
    def search_concepts(self, keyword: str) -> dict:
        """搜索概念"""
        if not self.metadata_cache:
            self.get_metadata()
        
        if not self.metadata_cache:
            return {"error": "无法获取元数据"}
        
        complete_mapping = self.metadata_cache.get("complete_column_mapping", {})
        keyword_lower = keyword.lower()
        matching_concepts = {}
        
        for concept_name, concept_spec in complete_mapping.items():
            description = concept_spec.get("description", "")
            if keyword_lower in concept_name.lower() or keyword_lower in description.lower():
                matching_concepts[concept_name] = {
                    "description": description,
                    "source_count": len([k for k in concept_spec.keys() if k != "description"])
                }
        
        return {
            "keyword": keyword,
            "matches_found": len(matching_concepts),
            "matching_concepts": matching_concepts
        }
    
    def query_concept(self, concept_name: str, limit: int = 100) -> dict:
        """查询概念数据"""
        try:
            response = requests.post(
                f"{self.analyzer_url}/api/query_data",
                json={"concept_name": concept_name, "limit": limit},
                timeout=30
            )
            if response.status_code == 200:
                return response.json()
            else:
                return {"error": f"查询失败: HTTP {response.status_code}"}
        except Exception as e:
            return {"error": str(e)}
    
    def get_all_concepts(self) -> dict:
        """获取所有概念"""
        if not self.metadata_cache:
            self.get_metadata()
        
        if not self.metadata_cache:
            return {"error": "无法获取元数据"}
        
        complete_mapping = self.metadata_cache.get("complete_column_mapping", {})
        formatted_concepts = {}
        
        for concept_name, concept_spec in complete_mapping.items():
            description = concept_spec.get("description", "无描述")
            data_sources = {k: v for k, v in concept_spec.items() if k != "description"}
            
            formatted_concepts[concept_name] = {
                "description": description,
                "source_count": len(data_sources),
                "data_sources": data_sources
            }
        
        return {
            "total_concepts": len(complete_mapping),
            "concepts": formatted_concepts
        }

class Configuration:
    """配置管理类"""

    def __init__(self) -> None:
        self.load_env()
        self.api_key = os.getenv("OPENAI_API_KEY")

    @staticmethod
    def load_env() -> None:
        load_dotenv()

    @staticmethod
    def load_config(file_path: str) -> dict[str, Any]:
        with open(file_path, "r") as f:
            return json.load(f)

    @property
    def llm_api_key(self) -> str:
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY not found in environment variables")
        return self.api_key

class Server:
    """MCP服务器连接管理"""

    def __init__(self, name: str, config: dict[str, Any]) -> None:
        self.name: str = name
        self.config: dict[str, Any] = config
        self.session: ClientSession | None = None
        self._cleanup_lock: asyncio.Lock = asyncio.Lock()
        self.exit_stack: AsyncExitStack = AsyncExitStack()

    async def initialize(self) -> None:
        command = (
            shutil.which("npx")
            if self.config["command"] == "npx"
            else self.config["command"]
        )
        if command is None:
            raise ValueError("The command must be a valid string and cannot be None.")

        server_params = StdioServerParameters(
            command=command,
            args=self.config["args"],
            env={**os.environ, **self.config["env"]}
            if self.config.get("env")
            else None,
        )
        try:
            stdio_transport = await self.exit_stack.enter_async_context(
                stdio_client(server_params)
            )
            read, write = stdio_transport
            session = await self.exit_stack.enter_async_context(
                ClientSession(read, write)
            )
            await session.initialize()
            self.session = session
        except Exception as e:
            logging.error(f"Error initializing server {self.name}: {e}")
            await self.cleanup()
            raise

    async def list_tools(self) -> list[Any]:
        if not self.session:
            raise RuntimeError(f"Server {self.name} not initialized")

        tools_response = await self.session.list_tools()
        tools = []

        for item in tools_response:
            if isinstance(item, tuple) and item[0] == "tools":
                tools.extend(
                    Tool(tool.name, tool.description, tool.inputSchema)
                    for tool in item[1]
                )

        return tools

    async def execute_tool(
        self, tool_name: str, arguments: dict[str, Any], retries: int = 2, delay: float = 1.0
    ) -> Any:
        if not self.session:
            raise RuntimeError(f"Server {self.name} not initialized")

        attempt = 0
        while attempt < retries:
            try:
                logging.info(f"Executing {tool_name}...")
                result = await self.session.call_tool(tool_name, arguments)
                return result

            except Exception as e:
                attempt += 1
                logging.warning(f"Error executing tool: {e}. Attempt {attempt} of {retries}.")
                if attempt < retries:
                    logging.info(f"Retrying in {delay} seconds...")
                    await asyncio.sleep(delay)
                else:
                    logging.error("Max retries reached. Failing.")
                    raise

    async def cleanup(self) -> None:
        async with self._cleanup_lock:
            try:
                await self.exit_stack.aclose()
                self.session = None
            except Exception as e:
                logging.error(f"Error during cleanup of server {self.name}: {e}")

class Tool:
    """工具类"""

    def __init__(self, name: str, description: str, input_schema: dict[str, Any]) -> None:
        self.name: str = name
        self.description: str = description
        self.input_schema: dict[str, Any] = input_schema

    def format_for_llm(self) -> str:
        args_desc = []
        if "properties" in self.input_schema:
            for param_name, param_info in self.input_schema["properties"].items():
                arg_desc = f"- {param_name}: {param_info.get('description', 'No description')}"
                if param_name in self.input_schema.get("required", []):
                    arg_desc += " (required)"
                args_desc.append(arg_desc)

        return f"""
Tool: {self.name}
Description: {self.description}
Arguments:
{chr(10).join(args_desc)}
"""

class LLMClient:
    """LLM客户端"""

    def __init__(self, api_key: str) -> None:
        self.api_key: str = api_key

    def get_response(self, messages: list[dict[str, str]]) -> str:
        url = os.getenv("OPENAI_BASE_URL")

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        payload = {
            "messages": messages,
            "model": os.getenv("OPENAI_MODEL"),
            "temperature": 0.7,
            "max_tokens": 4096,
            "top_p": 1,
            "stream": False,
            "stop": None,
        }

        try:
            with httpx.Client() as client:
                start = time.time()
                response = client.post(url, headers=headers, json=payload, timeout=100)
                response.raise_for_status()
                data = response.json()
                end = time.time()
                logging.info(f"time of getting response: {end - start}")
                return data["choices"][0]["message"]["content"]

        except httpx.RequestError as e:
            error_message = f"Error getting LLM response: {str(e)}"
            logging.error(error_message)
            return f"I encountered an error: {error_message}. Please try again or rephrase your request."

class ChatSession:
    """聊天会话管理"""

    def __init__(self, servers: list[Server], llm_client: LLMClient, analyzer: AnalyzerIntegration) -> None:
        self.servers: list[Server] = servers
        self.llm_client: LLMClient = llm_client
        self.analyzer: AnalyzerIntegration = analyzer

    async def cleanup_servers(self) -> None:
        cleanup_tasks = [asyncio.create_task(server.cleanup()) for server in self.servers]
        if cleanup_tasks:
            try:
                await asyncio.gather(*cleanup_tasks, return_exceptions=True)
            except Exception as e:
                logging.warning(f"Warning during final cleanup: {e}")

    async def process_llm_response(self, llm_response: str) -> str:
        """处理LLM响应，支持内置analyzer工具"""
        try:
            tool_call = json.loads(llm_response)
            if "tool" in tool_call and "arguments" in tool_call:
                tool_name = tool_call["tool"]
                arguments = tool_call["arguments"]
                
                logging.info(f"Executing tool: {tool_name}")
                logging.info(f"With arguments: {arguments}")

                # 处理Analyzer相关工具
                if tool_name == "load_metadata":
                    result = self.analyzer.get_metadata()
                    if result:
                        return f"Tool execution result: {{'success': True, 'message': '元数据加载成功', 'concepts_count': {len(result.get('complete_column_mapping', {}))}}}"
                    else:
                        return "Tool execution result: {'success': False, 'error': '无法加载元数据，请检查Analyzer是否运行'}"
                
                elif tool_name == "show_concepts":
                    result = self.analyzer.get_all_concepts()
                    return f"Tool execution result: {result}"
                
                elif tool_name == "search_concepts":
                    keyword = arguments.get("keyword", "")
                    result = self.analyzer.search_concepts(keyword)
                    return f"Tool execution result: {result}"
                
                elif tool_name == "query_concept":
                    concept_name = arguments.get("concept_name", "")
                    limit = arguments.get("limit", 100)
                    result = self.analyzer.query_concept(concept_name, limit)
                    return f"Tool execution result: {result}"

                # 处理其他MCP工具
                for server in self.servers:
                    tools = await server.list_tools()
                    if any(tool.name == tool_name for tool in tools):
                        try:
                            start = time.time()
                            result = await server.execute_tool(tool_name, arguments)
                            end = time.time()
                            logging.info(f"time of executing tool: {end - start}")
                            return f"Tool execution result: {result}"
                        except Exception as e:
                            error_msg = f"Error executing tool: {str(e)}"
                            logging.error(error_msg)
                            return error_msg

                return f"No server found with tool: {tool_name}"
            return llm_response
        except json.JSONDecodeError:
            return llm_response

    async def start(self) -> None:
        """启动聊天会话"""
        try:
            # 初始化MCP服务器（如果有配置）
            for server in self.servers:
                try:
                    await server.initialize()
                except Exception as e:
                    logging.error(f"Failed to initialize server: {e}")
                    # 继续运行，即使MCP服务器初始化失败

            # 获取所有工具
            all_tools = []
            
            # 添加内置analyzer工具
            analyzer_tools = [
                Tool("load_metadata", "加载分布式数据库的元数据映射", {"type": "object", "properties": {}}),
                Tool("show_concepts", "显示所有数据概念", {"type": "object", "properties": {}}),
                Tool("search_concepts", "搜索数据概念", {
                    "type": "object", 
                    "properties": {"keyword": {"type": "string", "description": "搜索关键词"}},
                    "required": ["keyword"]
                }),
                Tool("query_concept", "查询概念数据", {
                    "type": "object",
                    "properties": {
                        "concept_name": {"type": "string", "description": "概念名称"},
                        "limit": {"type": "integer", "description": "数据限制", "default": 100}
                    },
                    "required": ["concept_name"]
                })
            ]
            all_tools.extend(analyzer_tools)

            # 添加MCP服务器工具
            for server in self.servers:
                try:
                    tools = await server.list_tools()
                    all_tools.extend(tools)
                except Exception as e:
                    logging.warning(f"无法获取服务器 {server.name} 的工具: {e}")

            tools_description = "\n".join([tool.format_for_llm() for tool in all_tools])

            system_message = (
                "You are a helpful database analysis assistant with access to both distributed databases and traditional MCP tools:\n\n"
                f"{tools_description}\n"
                "Choose the appropriate tool based on the user's question. "
                "If no tool is needed, reply directly.\n\n"
                "IMPORTANT: When you need to use a tool, you must ONLY respond with "
                "the exact JSON object format below, nothing else:\n"
                "{\n"
                '    "tool": "tool-name",\n'
                '    "arguments": {\n'
                '        "argument-name": "value"\n'
                "    }\n"
                "}\n\n"
                "For distributed database queries:\n"
                "1. Use 'load_metadata' to load the unified metadata first\n"
                "2. Use 'show_concepts' to see all available data concepts\n"
                "3. Use 'search_concepts' to find specific concepts by keyword\n"
                "4. Use 'query_concept' to get actual data from concepts\n\n"
                "Transform tool results into natural, conversational responses.\n"
                "Focus on the most relevant information and avoid repeating raw data."
            )

            messages = [{"role": "system", "content": system_message}]

            logging.info("=== 集成版MCP客户端启动成功 ===")
            logging.info(f"可用工具数量: {len(all_tools)}")
            logging.info("包含分布式数据库查询功能")

            while True:
                try:
                    user_input = input("You: ").strip()
                    if user_input.lower() in ["quit", "exit", "\\q"]:
                        logging.info("\nExiting...")
                        break

                    messages.append({"role": "user", "content": user_input})

                    while True:
                        llm_response = self.llm_client.get_response(messages)
                        logging.info("\nAssistant: %s", llm_response)

                        result = await self.process_llm_response(llm_response)

                        if result != llm_response:
                            messages.append({"role": "assistant", "content": llm_response})
                            messages.append({"role": "system", "content": result})
                        else:
                            messages.append({"role": "assistant", "content": llm_response})
                            break

                except KeyboardInterrupt:
                    logging.info("\nExiting...")
                    break

        finally:
            await self.cleanup_servers()

async def main() -> None:
    """主函数"""
    config = Configuration()
    
    # 初始化Analyzer集成
    analyzer = AnalyzerIntegration()
    
    # 测试Analyzer连接
    try:
        status = requests.get("http://localhost:5000/api/status", timeout=5)
        if status.status_code == 200:
            logging.info("✓ Analyzer连接成功")
        else:
            logging.warning("⚠ Analyzer连接失败，分布式查询功能不可用")
    except Exception as e:
        logging.warning(f"⚠ 无法连接Analyzer: {e}")

    # 加载MCP服务器配置（如果存在）
    servers = []
    try:
        server_config = config.load_config("servers_config.json")
        servers = [
            Server(name, srv_config)
            for name, srv_config in server_config["mcpServers"].items()
        ]
    except Exception as e:
        logging.info("没有找到MCP服务器配置，只使用分布式查询功能")

    llm_client = LLMClient(config.llm_api_key)
    chat_session = ChatSession(servers, llm_client, analyzer)
    await chat_session.start()

if __name__ == "__main__":
    asyncio.run(main())