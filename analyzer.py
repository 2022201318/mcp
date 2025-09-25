#!/usr/bin/env python3
"""
重构后的集成分析器
负责：服务器注册、元数据获取、数据下载、LLM分析
提供HTTP API给MCP Server使用
"""

import json
import logging
import os
import uuid
import requests
import pandas as pd
from datetime import datetime
from typing import Dict, List
from flask import Flask, request, jsonify, send_file
from io import StringIO
import threading
import time
import glob

# 设置日志
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

class DataAnalyzer:
    """数据分析器 - 专注数据获取和分析"""
    
    def __init__(self, config_file: str = "analyzer_config.json"):
        self.config = self._load_config(config_file)
        self.registered_servers = {}
        self.cached_data = {}  # 缓存下载的数据
        self.metadata_cache = None
        
    def _load_config(self, config_file: str) -> Dict:
        """加载配置文件"""
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            logger.warning(f"配置文件 {config_file} 不存在，使用默认配置")
            return self._get_default_config()
        except Exception as e:
            logger.error(f"加载配置文件失败: {e}")
            return self._get_default_config()
    
    def _get_default_config(self) -> Dict:
        """获取默认配置"""
        return {
            "llm": {
                "api_url": "https://api.ifopen.ai/v1/chat/completions",
                "api_key": "sk-TSTUy3xibwetm26s7Eoqus7Ufu1HMKy4pTVsRjPZzsu5vZTD",
                "model": "gpt-4.1",
                "temperature": 0.3
            },
            "known_servers": [],
            "output": {
                "file_prefix": "analysis_result_",
                "save_directory": "."
            },
            "analyzer_port": 5000
        }
    
    def register_server(self, server_ip: str, server_name: str, server_port: int) -> Dict:
        """注册服务器"""
        server_key = f"{server_ip}:{server_port}"
        self.registered_servers[server_key] = {
            "ip": server_ip,
            "port": server_port,
            "server_name": server_name,
            "registered_at": datetime.now().isoformat(),
            "status": "registered"
        }
        logger.info(f"✓ 服务器注册成功: {server_name} ({server_key})")
        return {
            "message": f"服务器 {server_name} 注册成功",
            "server_key": server_key,
            "total_registered": len(self.registered_servers)
        }
    
    def get_all_server_metadata(self) -> Dict:
        """获取所有服务器的元数据"""
        all_metadata = {}
        
        for server_key, server_info in self.registered_servers.items():
            try:
                ip = server_info['ip']
                port = server_info['port']
                
                metadata_url = f"http://{ip}:{port}/api/metadata"
                response = requests.get(metadata_url, timeout=10)
                
                if response.status_code == 200:
                    metadata = response.json()
                    all_metadata[ip] = {
                        "server_name": metadata["server_name"],
                        "port": port,
                        "tables": metadata["tables"]
                    }
                    logger.info(f"✓ 获取 {ip} 元数据成功")
                else:
                    logger.error(f"✗ 获取 {ip} 元数据失败: HTTP {response.status_code}")
                    
            except Exception as e:
                logger.error(f"✗ 连接 {server_key} 失败: {e}")
        
        return all_metadata
    
    def run_llm_analysis(self, all_metadata: Dict) -> str:
        """调用LLM分析元数据"""
        prompt = self._build_analysis_prompt(all_metadata)
        
        llm_config = self.config["llm"]
        headers = {
            "Authorization": f"Bearer {llm_config['api_key']}",
            "Content-Type": "application/json"
        }
        
        system_prompt = """你是数据库元数据分析专家。分析不同服务器的所有表和列，生成完整的元数据映射。

返回JSON格式：
{
  "complete_column_mapping": {
    "概念名": {
      "description": "中文描述",
      "server_ip": {"table": "表名", "column": "列名"}
    }
  }
}

分析所有列，能配对的配对，不能配对的单独列出。"""
        
        data = {
            "model": llm_config["model"],
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt}
            ],
            "temperature": llm_config["temperature"]
        }
        
        try:
            response = requests.post(llm_config["api_url"], headers=headers, json=data, timeout=60)
            if response.status_code == 200:
                return response.json()['choices'][0]['message']['content']
            else:
                logger.error(f"LLM API调用失败: {response.status_code}")
                return f"API调用失败: {response.status_code}"
        except Exception as e:
            logger.error(f"LLM API调用异常: {e}")
            return f"调用出错: {str(e)}"
    
    def _build_analysis_prompt(self, all_metadata: Dict) -> str:
        """构建分析提示词"""
        prompt = "分析以下服务器的表结构和数据：\n\n"
        
        for server_ip, server_data in all_metadata.items():
            prompt += f"=== 服务器: {server_ip} ({server_data['server_name']}) ===\n"
            
            for table_name, table_info in server_data["tables"].items():
                columns = table_info.get('columns', [])
                column_names = [col['name'] if isinstance(col, dict) else col for col in columns]
                sample_data = table_info.get('sample_data', [])
                
                prompt += f"表名: {table_name}\n"
                prompt += f"列: {column_names}\n"
                if sample_data:
                    prompt += f"数据样本: {sample_data[:3]}\n"
                prompt += "\n"
        
        return prompt
    
    def save_analysis_result(self, llm_response: str, all_metadata: Dict) -> bool:
        """保存分析结果"""
        try:
            # 解析LLM响应
            if "```json" in llm_response:
                json_start = llm_response.find("```json") + 7
                json_end = llm_response.find("```", json_start)
                json_content = llm_response[json_start:json_end].strip()
            else:
                json_content = llm_response
            
            parsed_result = json.loads(json_content)
            complete_mapping = parsed_result.get("complete_column_mapping", {})
            
            # 构建结果
            analysis_id = str(uuid.uuid4())[:8]
            result = {
                "analysis_id": analysis_id,
                "timestamp": datetime.now().isoformat(),
                "servers_analyzed": list(all_metadata.keys()),
                "complete_column_mapping": complete_mapping
            }
            
            # 保存文件
            filename = f"analysis_result_{analysis_id}.json"
            with open(filename, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            
            # 更新缓存
            self.metadata_cache = result
            
            logger.info(f"✓ 分析结果已保存: {filename}")
            return True
            
        except Exception as e:
            logger.error(f"✗ 保存分析结果失败: {e}")
            return False
    
    def get_latest_metadata(self) -> Dict:
        """获取最新的元数据分析结果"""
        if self.metadata_cache:
            return self.metadata_cache
        
        # 从文件加载
        try:
            analysis_files = glob.glob("analysis_result_*.json")
            if analysis_files:
                latest_file = max(analysis_files, key=os.path.getmtime)
                with open(latest_file, 'r', encoding='utf-8') as f:
                    self.metadata_cache = json.load(f)
                return self.metadata_cache
        except Exception as e:
            logger.error(f"加载元数据文件失败: {e}")
        
        return {}
    
    def fetch_concept_data(self, concept_name: str, server_specs: Dict, limit: int = 100) -> Dict:
        """根据概念名称获取实际数据"""
        logger.info(f"=== 开始获取概念数据 ===")
        logger.info(f"概念名称: {concept_name}")
        logger.info(f"服务器规格: {server_specs}")
        logger.info(f"数据限制: {limit}")
        
        results = {}
        
        # 详细日志已注册服务器
        registered_ips = [info['ip'] for info in self.registered_servers.values()]
        logger.info(f"已注册服务器IP列表: {registered_ips}")
        logger.info(f"注册服务器详情: {self.registered_servers}")
        
        for server_ip, spec in server_specs.items():
            logger.info(f"--- 处理服务器: {server_ip} ---")
            logger.info(f"服务器规格: {spec}")
            
            if server_ip not in registered_ips:
                logger.warning(f"服务器 {server_ip} 未在注册列表中，跳过")
                logger.info(f"注册的IP: {registered_ips}")
                results[server_ip] = {"error": "服务器未注册"}
                continue
                
            try:
                table_name = spec["table"]
                column_name = spec["column"]
                
                logger.info(f"目标表: {table_name}, 目标列: {column_name}")
                
                # 查找服务器端口
                server_port = None
                for server_info in self.registered_servers.values():
                    if server_info['ip'] == server_ip:
                        server_port = server_info['port']
                        logger.info(f"找到服务器端口: {server_port}")
                        break
                
                if not server_port:
                    logger.error(f"无法找到服务器 {server_ip} 的端口信息")
                    results[server_ip] = {"error": "无法找到服务器端口"}
                    continue
                
                # 请求访问令牌
                token_url = f"http://{server_ip}:{server_port}/api/request_token"
                token_payload = {"table_name": table_name}
                
                logger.info(f"请求令牌URL: {token_url}")
                logger.info(f"令牌请求数据: {token_payload}")
                
                token_response = requests.post(token_url, json=token_payload, timeout=30)
                logger.info(f"令牌响应状态: {token_response.status_code}")
                logger.info(f"令牌响应内容: {token_response.text}")
                
                if token_response.status_code == 200:
                    token_data = token_response.json()
                    access_url = token_data["access_url"]
                    
                    logger.info(f"获得访问URL: {access_url}")
                    
                    # 下载数据
                    logger.info(f"开始下载数据...")
                    data_response = requests.get(access_url, timeout=60)
                    logger.info(f"数据响应状态: {data_response.status_code}")
                    logger.info(f"数据大小: {len(data_response.text)} 字符")
                    
                    if data_response.status_code == 200:
                        csv_content = data_response.text
                        df = pd.read_csv(StringIO(csv_content))
                        
                        logger.info(f"CSV数据形状: {df.shape}")
                        logger.info(f"CSV列名: {list(df.columns)}")
                        
                        # 提取指定列数据
                        if column_name in df.columns:
                            if len(df) > limit:
                                df = df.head(limit)
                            
                            column_data = df[column_name].dropna().tolist()
                            logger.info(f"提取列 {column_name} 数据，共 {len(column_data)} 条")
                            logger.info(f"数据样本: {column_data[:5]}")
                            
                            results[server_ip] = {
                                "table": table_name,
                                "column": column_name,
                                "data_count": len(column_data),
                                "sample_data": column_data[:20],
                                "unique_count": len(set(column_data))
                            }
                        else:
                            logger.error(f"列 '{column_name}' 不存在于表中")
                            logger.info(f"可用列: {list(df.columns)}")
                            results[server_ip] = {"error": f"列 '{column_name}' 不存在", "available_columns": list(df.columns)}
                    else:
                        logger.error(f"数据下载失败: HTTP {data_response.status_code}")
                        results[server_ip] = {"error": f"数据下载失败: HTTP {data_response.status_code}"}
                else:
                    logger.error(f"令牌请求失败: HTTP {token_response.status_code}")
                    results[server_ip] = {"error": f"令牌请求失败: HTTP {token_response.status_code}"}
                    
            except Exception as e:
                logger.error(f"处理服务器 {server_ip} 时出错: {e}")
                logger.exception("详细错误:")
                results[server_ip] = {"error": str(e)}
        
        logger.info(f"=== 概念数据获取完成 ===")
        logger.info(f"最终结果: {results}")
        return results

# Flask应用
app = Flask(__name__)
analyzer = DataAnalyzer()

@app.route('/api/register', methods=['POST'])
def register_server():
    """服务器注册接口"""
    data = request.json
    server_ip = request.remote_addr
    server_name = data.get('server_name')
    server_port = data.get('server_port')
    
    if not server_name or not server_port:
        return jsonify({"error": "缺少服务器名称或端口"}), 400
    
    result = analyzer.register_server(server_ip, server_name, server_port)
    return jsonify(result)

@app.route('/api/status', methods=['GET'])
def get_status():
    """获取状态"""
    return jsonify({
        "registered_servers": len(analyzer.registered_servers),
        "servers": list(analyzer.registered_servers.keys()),
        "ready_to_analyze": len(analyzer.registered_servers) >= 1
    })

@app.route('/api/analyze_all', methods=['POST'])
def run_analysis():
    """运行完整分析"""
    try:
        logger.info("开始完整分析...")
        
        # 获取元数据
        all_metadata = analyzer.get_all_server_metadata()
        if not all_metadata:
            return jsonify({"error": "没有获取到任何服务器元数据"}), 400
        
        # LLM分析
        llm_response = analyzer.run_llm_analysis(all_metadata)
        
        # 保存结果
        success = analyzer.save_analysis_result(llm_response, all_metadata)
        
        if success:
            return jsonify({"message": "分析完成", "status": "success"})
        else:
            return jsonify({"message": "分析失败", "status": "error"}), 500
            
    except Exception as e:
        logger.error(f"分析过程出错: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/metadata', methods=['GET'])
def get_metadata():
    """获取统一元数据映射（供MCP Server使用）"""
    metadata = analyzer.get_latest_metadata()
    
    if not metadata:
        return jsonify({"error": "没有可用的元数据，请先运行分析"}), 404
    
    return jsonify(metadata)

@app.route('/api/query_data', methods=['POST'])
def query_data():
    """根据概念查询数据（供MCP Server使用）"""
    data = request.json
    concept_name = data.get('concept_name')
    limit = data.get('limit', 100)
    
    # 添加详细请求日志
    logger.info(f"=== API请求 /api/query_data ===")
    logger.info(f"请求数据: {data}")
    logger.info(f"概念名称: {concept_name}")
    logger.info(f"数据限制: {limit}")
    
    if not concept_name:
        logger.error("错误: 缺少概念名称")
        return jsonify({"error": "缺少概念名称"}), 400
    
    # 获取元数据
    metadata = analyzer.get_latest_metadata()
    if not metadata:
        logger.error("错误: 没有可用的元数据")
        return jsonify({"error": "没有可用的元数据"}), 404
    
    # 详细日志元数据信息
    complete_mapping = metadata.get("complete_column_mapping", {})
    logger.info(f"可用概念列表: {list(complete_mapping.keys())}")
    
    if concept_name not in complete_mapping:
        logger.error(f"错误: 概念 '{concept_name}' 不存在")
        logger.info(f"可选概念: {', '.join(complete_mapping.keys())}")
        return jsonify({
            "error": f"概念 '{concept_name}' 不存在",
            "available_concepts": list(complete_mapping.keys())
        }), 404
    
    concept_spec = complete_mapping[concept_name]
    description = concept_spec.get("description", "")
    
    # 详细日志概念规格
    logger.info(f"概念规格: {concept_spec}")
    
    # 提取服务器规格（排除description）
    server_specs = {k: v for k, v in concept_spec.items() if k != "description"}
    logger.info(f"服务器规格: {server_specs}")
    
    # 获取实际数据
    results = analyzer.fetch_concept_data(concept_name, server_specs, limit)
    logger.info(f"查询结果: {results}")
    
    return jsonify({
        "concept": concept_name,
        "description": description,
        "results": results
    })

@app.route('/api/health', methods=['GET'])
def health_check():
    """健康检查"""
    return jsonify({
        "status": "healthy",
        "analyzer_version": "2.0",
        "registered_servers": len(analyzer.registered_servers)
    })

if __name__ == '__main__':
    logger.info("=== 启动数据分析器 ===")
    logger.info("提供HTTP API接口给MCP Server使用")
    
    config = analyzer.config
    port = config.get("analyzer_port", 5000)
    
    logger.info(f"服务器启动在端口 {port}")
    app.run(host='0.0.0.0', port=port, debug=False)