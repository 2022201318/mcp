#!/usr/bin/env python3
"""
远程数据库服务器1
连接到PostgreSQL数据库，提供元数据和数据访问API
"""

from flask import Flask, jsonify, request, send_file
import psycopg2
import psycopg2.extras
import uuid
import csv
import os
from datetime import datetime, timedelta
import threading
import time

app = Flask(__name__)

# PostgreSQL配置 - 服务器1
# PostgreSQL配置 - 服务器2
PG_CONFIG = {
    'host': 'localhost',
    'database': 'retail_db2',  # 零售数据库2
    'user': 'postgres',
    'password': 'datalabyyds',  
    'port': 5432
}

# 服务器配置
SERVER_NAME = "零售数据库服务器2"
SERVER_PORT = 5000  
CENTRAL_ANALYZER_URL = "http://121.199.164.193:8000"  # 你的中央服务器地址

# 临时访问令牌存储
access_tokens = {}

def get_db_connection():
    """获取数据库连接"""
    try:
        return psycopg2.connect(**PG_CONFIG)
    except Exception as e:
        print(f"数据库连接失败: {e}")
        raise

def get_table_metadata():
    """获取所有表的元数据"""
    tables = {}
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.DictCursor)
    
    try:
        # 获取所有表名
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public' 
            AND table_type = 'BASE TABLE'
            ORDER BY table_name
        """)
        
        table_names = [row[0] for row in cursor.fetchall()]
        print(f"发现表: {table_names}")
        
        for table_name in table_names:
            # 获取列信息
            cursor.execute("""
                SELECT column_name, data_type, is_nullable
                FROM information_schema.columns 
                WHERE table_schema = 'public' AND table_name = %s
                ORDER BY ordinal_position
            """, (table_name,))
            
            columns = []
            for row in cursor.fetchall():
                columns.append({
                    "name": row[0], 
                    "type": row[1],
                    "nullable": row[2] == 'YES'
                })
            
            # 获取样本数据
            try:
                cursor.execute(f'SELECT * FROM "{table_name}" LIMIT 5')
                sample_rows = cursor.fetchall()
                column_names = [desc[0] for desc in cursor.description]
                
                sample_data = []
                for row in sample_rows:
                    sample_data.append(dict(zip(column_names, row)))
                
                tables[table_name] = {
                    "columns": columns,
                    "column_names": column_names,
                    "sample_data": sample_data
                }
                print(f"表 {table_name}: {len(columns)} 列, {len(sample_data)} 行样本数据")
                
            except Exception as e:
                print(f"获取表 {table_name} 样本数据失败: {e}")
                tables[table_name] = {
                    "columns": columns,
                    "column_names": [col["name"] for col in columns],
                    "sample_data": []
                }
    
    finally:
        conn.close()
    
    return tables

@app.route('/api/register_to_analyzer', methods=['POST'])
def register_to_analyzer():
    """向中央分析器注册"""
    try:
        print(f"正在向分析器注册 ({CENTRAL_ANALYZER_URL})...")
        
        import requests
        response = requests.post(f"{CENTRAL_ANALYZER_URL}/api/register", json={
            "server_name": SERVER_NAME,
            "server_port": SERVER_PORT
        }, timeout=10)
        
        if response.status_code == 200:
            result = response.json()
            print(f"✓ 注册成功: {result['message']}")
            return jsonify({
                "status": "success",
                "message": "注册成功",
                "analyzer_response": result
            })
        else:
            error_msg = f"注册失败: HTTP {response.status_code}"
            print(f"✗ {error_msg}")
            return jsonify({
                "status": "error", 
                "message": error_msg,
                "response_text": response.text
            }), 500
            
    except Exception as e:
        error_msg = f"注册出错: {str(e)}"
        print(f"✗ {error_msg}")
        return jsonify({
            "status": "error",
            "message": error_msg
        }), 500

@app.route('/api/metadata', methods=['GET'])
def get_metadata():
    """获取表元数据"""
    try:
        tables = get_table_metadata()
        return jsonify({
            "server_name": SERVER_NAME,
            "tables": tables,
            "table_count": len(tables)
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/request_token', methods=['POST'])
def request_token():
    """请求数据访问令牌"""
    data = request.json
    table_name = data.get('table_name')
    
    if not table_name:
        return jsonify({"error": "缺少表名"}), 400
    
    try:
        # 生成访问令牌
        token = str(uuid.uuid4())
        expires_at = datetime.now() + timedelta(hours=1)
        
        # 导出表数据到CSV
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(f'SELECT * FROM "{table_name}"')
        
        # 创建临时CSV文件
        csv_file = f"temp_{token}.csv"
        with open(csv_file, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            # 写入列名
            writer.writerow([desc[0] for desc in cursor.description])
            # 写入数据
            writer.writerows(cursor.fetchall())
        
        conn.close()
        
        # 存储令牌信息
        access_tokens[token] = {
            "file_path": csv_file,
            "expires": expires_at,
            "table": table_name
        }
        
        print(f"为表 {table_name} 生成访问令牌: {token}")
        
        return jsonify({
            "access_token": token,
            "expires_at": expires_at.isoformat(),
            "access_url": f"http://localhost:{SERVER_PORT}/api/data/{token}",
            "table": table_name
        })
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/data/<token>', methods=['GET'])
def get_data(token):
    """通过令牌访问数据"""
    if token not in access_tokens:
        return jsonify({"error": "无效的访问令牌"}), 404
    
    token_info = access_tokens[token]
    
    # 检查令牌是否过期
    if datetime.now() > token_info["expires"]:
        # 清理过期文件
        if os.path.exists(token_info["file_path"]):
            os.remove(token_info["file_path"])
        del access_tokens[token]
        return jsonify({"error": "访问令牌已过期"}), 401
    
    print(f"通过令牌 {token} 访问表 {token_info['table']} 的数据")
    return send_file(token_info["file_path"], as_attachment=True, download_name=f"{token_info['table']}.csv")

@app.route('/api/status', methods=['GET'])
def status():
    """查看服务器状态"""
    return jsonify({
        "server_name": SERVER_NAME,
        "server_port": SERVER_PORT,
        "active_tokens": len(access_tokens),
        "analyzer_url": CENTRAL_ANALYZER_URL,
        "database": PG_CONFIG['database']
    })

@app.route('/api/health', methods=['GET'])
def health():
    """健康检查"""
    try:
        conn = get_db_connection()
        conn.close()
        return jsonify({
            "status": "healthy", 
            "server_name": SERVER_NAME,
            "server_port": SERVER_PORT
        })
    except Exception as e:
        return jsonify({"status": "unhealthy", "error": str(e)}), 500

def cleanup_expired_tokens():
    """定期清理过期令牌"""
    while True:
        time.sleep(300)  # 每5分钟检查一次
        now = datetime.now()
        expired_tokens = []
        
        for token, info in access_tokens.items():
            if now > info["expires"]:
                expired_tokens.append(token)
                if os.path.exists(info["file_path"]):
                    os.remove(info["file_path"])
        
        for token in expired_tokens:
            del access_tokens[token]
            
        if expired_tokens:
            print(f"清理了 {len(expired_tokens)} 个过期令牌")

if __name__ == '__main__':
    print(f"=== {SERVER_NAME} ===")
    print(f"端口: {SERVER_PORT}")
    print(f"数据库: {PG_CONFIG['database']}")
    print("API端点:")
    print("  POST /api/register_to_analyzer - 向分析器注册")
    print("  GET  /api/metadata - 获取表元数据")
    print("  POST /api/request_token - 请求数据访问令牌")
    print("  GET  /api/data/{token} - 通过令牌访问数据")
    print("  GET  /api/status - 查看服务器状态")
    print("  GET  /api/health - 健康检查")
    print("\n使用方法:")
    print(f"  curl -X POST http://localhost:{SERVER_PORT}/api/register_to_analyzer")
    
    # 清理启动时的旧临时文件
    import glob
    for f in glob.glob("temp_*.csv"):
        try:
            os.remove(f)
            print(f"清理旧文件: {f}")
        except:
            pass
    
    # 启动清理线程
    cleanup_thread = threading.Thread(target=cleanup_expired_tokens, daemon=True)
    cleanup_thread.start()
    
    # 测试数据库连接
    try:
        conn = get_db_connection()
        conn.close()
        print("✓ 数据库连接测试成功")
    except Exception as e:
        print(f"✗ 数据库连接测试失败: {e}")
        print("请检查PostgreSQL配置和数据库是否存在")
    
    app.run(host='0.0.0.0', port=SERVER_PORT, debug=False)