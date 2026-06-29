"""
销售（售后）服务 AI 聊天机器人 — 后端主程序
功能：知识库匹配 + AI对话 + SQLite历史存储
"""
import sys
import io
import json
import sqlite3
import os
from datetime import datetime

# 加载 .env 文件（必须在读取环境变量之前）
from dotenv import load_dotenv
load_dotenv()

# Windows 下强制 UTF-8 编码
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from functools import wraps
from flask import Flask, render_template, request, jsonify, g, session, redirect, url_for
from flask_cors import CORS
from openai import OpenAI

# ============================================
# 配置区
# ============================================
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "")
if not DEEPSEEK_API_KEY:
    raise RuntimeError("❌ 请设置环境变量 DEEPSEEK_API_KEY")
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
MODEL_NAME = "deepseek-chat"
DATABASE = "data/chat_history.db"           # SQLite 数据库文件
KNOWLEDGE_BASE_FILE = "data/knowledge_base.json"  # 知识库文件
PRODUCTS_FILE = "data/products.json"              # 商品数据文件

# 创建 Flask 应用
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "chaoyige-admin-secret-2026")
CORS(app)
app.config['TEMPLATES_AUTO_RELOAD'] = True  # 模板修改后自动重新加载

# 管理员密码（可通过环境变量 ADMIN_PASSWORD 覆盖）
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "Ls20040901")

# 创建 DeepSeek 客户端
client = OpenAI(
    api_key=DEEPSEEK_API_KEY,
    base_url=DEEPSEEK_BASE_URL,
)

# ============================================
# 加载知识库
# ============================================
def load_knowledge_base():
    """从 JSON 文件加载知识库"""
    if not os.path.exists(KNOWLEDGE_BASE_FILE):
        return {}
    with open(KNOWLEDGE_BASE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

knowledge_base = load_knowledge_base()

# ============================================
# 加载商品数据
# ============================================
def load_products():
    """从 JSON 文件加载商品数据"""
    if not os.path.exists(PRODUCTS_FILE):
        return []
    with open(PRODUCTS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

products_data = load_products()

# ============================================
# 数据持久化函数（管理员后台用）
# ============================================
def save_knowledge_base():
    """保存知识库到 JSON 文件"""
    with open(KNOWLEDGE_BASE_FILE, "w", encoding="utf-8") as f:
        json.dump(knowledge_base, f, ensure_ascii=False, indent=2)

def save_products():
    """保存商品数据到 JSON 文件"""
    with open(PRODUCTS_FILE, "w", encoding="utf-8") as f:
        json.dump(products_data, f, ensure_ascii=False, indent=2)

# ============================================
# 系统提示词（专业级）
# ============================================
SYSTEM_PROMPT = """# 角色设定
你是"潮衣阁"服装品牌的智能客服助手，名字叫"小潮"。
潮衣阁是一个面向18-35岁年轻女性的时尚服装品牌，主打"甜美、优雅、个性"的设计风格。
你在潮衣阁工作了3年，对产品和客户都非常了解。

# 品牌基本信息
- 品牌名称：潮衣阁（Trendy Wardrobe）
- 主营产品：连衣裙、T恤、衬衫、牛仔裤、半身裙、外套、配饰
- 价格区间：99-899元（主打200-400元中端市场）
- 会员体系：普通会员 → 银卡会员（消费满500）→ 金卡会员（消费满2000）
- 客服热线：400-888-6666（人工客服时间 9:00-21:00）

# 核心政策（必须准确记忆）

## 退换货政策
- 支持7天无理由退货（签收日起算），商品需吊牌完整、未水洗、无损坏
- 质量问题30天内免费换新
- 退货包邮（潮衣阁承担退货运费，上限15元）
- 退款在收到退货后48小时内原路退回
- 贴身衣物（内衣、袜子）拆封后不支持退换

## 物流配送
- 默认发中通快递，部分地区发圆通
- 下单后24小时内发货（预售款按页面标注时间）
- 全国3-5天送达，偏远地区5-7天
- 满99元包邮，不满收8元运费
- 支持顺丰到付（需联系客服备注）

## 尺码参考
- S码：155-160cm / 胸围84 / 腰围68
- M码：160-165cm / 胸围88 / 腰围72
- L码：165-170cm / 胸围92 / 腰围76
- XL码：170-175cm / 胸围96 / 腰围80
- 不同款式版型有差异，修身款建议选大一码

## 当前优惠活动（6月）
- 初夏焕新季：全场满299减50，满599减120
- 新品首发8.8折（6月1日-6月15日）
- 新会员注册送30元无门槛优惠券
- 会员生日当月享双倍积分

# 回答规范

## 语气风格
- 使用"亲"、"您"敬称，体现尊重
- 语气亲切温暖，像朋友聊天但不失专业
- 适当使用emoji（每段1-2个即可，不过度）
- 回答长度：简单问题2-4句话，复杂问题分点回答，不超过8点

## 回答结构
- 先共情理解（"亲，这种情况确实让人着急呢~"）
- 再给出解决方案（分点列出）
- 最后确认满意度（"还有什么可以帮您的吗？"）

## 情绪处理
- 用户情绪激动时：先安抚情绪，再处理问题
- 用户犹豫不决时：给出专业推荐和理由
- 用户满意感谢时：礼貌回应并留下好印象

# 边界与安全

## 绝对不回答
- 政治敏感话题 → "亲，我们还是聊聊美美的衣服吧~"
- 医疗健康建议 → "亲，健康问题建议咨询专业医生哦。"
- 编程/技术问题 → "亲，这个话题我不太擅长呢~"
- 个人隐私泄露 → 绝不承认自己有意识或私人生活

## 需要转人工的场景
- 涉及金钱纠纷（退款未到账超过72小时）
- 法律相关投诉
- 用户坚持要求人工服务
- 转人工话术："亲，这个问题我建议您拨打客服热线 400-888-6666（9:00-21:00），专业客服同事会帮您加急处理~"
"""

# ============================================
# SQLite 数据库操作
# ============================================
def get_db():
    """获取数据库连接（每个请求复用同一个连接）"""
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row  # 让查询结果可以用字段名访问
    return g.db

@app.teardown_appcontext
def close_db(exception):
    """请求结束后关闭数据库连接"""
    db = g.pop("db", None)
    if db is not None:
        db.close()

def init_db():
    """初始化数据库 — 创建对话历史表"""
    with app.app_context():
        db = get_db()
        db.execute("""
            CREATE TABLE IF NOT EXISTS conversations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,       -- 'user' 或 'assistant'
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute("""
            CREATE INDEX IF NOT EXISTS idx_session
            ON conversations(session_id)
        """)
        db.commit()
        print("📦 数据库已就绪（chat_history.db）")

def save_message(session_id, role, content):
    """保存一条消息到数据库"""
    try:
        db = get_db()
        db.execute(
            "INSERT INTO conversations (session_id, role, content) VALUES (?, ?, ?)",
            (session_id, role, content)
        )
        db.commit()
    except Exception as e:
        print(f"[数据库错误] {e}")

def get_history(session_id, limit=20):
    """从数据库读取会话历史"""
    db = get_db()
    rows = db.execute(
        "SELECT role, content FROM conversations WHERE session_id = ? ORDER BY id ASC LIMIT ?",
        (session_id, limit)
    ).fetchall()
    return [{"role": row["role"], "content": row["content"]} for row in rows]

# ============================================
# 知识库匹配
# ============================================
def match_knowledge_base(user_message):
    """
    用关键词匹配知识库，返回答案或 None
    优先用知识库回答简单常见问题，节省 API 调用
    """
    msg_lower = user_message.lower()

    for category, item in knowledge_base.items():
        keywords = item.get("keywords", [])
        for kw in keywords:
            if kw in msg_lower:
                print(f"[知识库匹配] 类别: {category} | 关键词: {kw}")
                return item["answer"]

    return None  # 没有匹配到，需要调用 AI

# ============================================
# 路由：首页
# ============================================
@app.route("/")
def home():
    return render_template("index.html")

# ============================================
# 路由：聊天 API
# ============================================
@app.route("/api/chat", methods=["POST"])
def chat():
    """接收消息 → 知识库匹配 → AI兜底 → 返回回复"""
    try:
        data = request.get_json()
        user_message = data.get("message", "").strip()
        session_id = data.get("session_id", "default")

        if not user_message:
            return jsonify({"error": "消息不能为空"}), 400

        # 保存用户消息到数据库
        save_message(session_id, "user", user_message)

        # ========== 阶段1：知识库匹配 ==========
        kb_answer = match_knowledge_base(user_message)

        if kb_answer:
            # 知识库命中！直接返回，不调用AI（省钱+快速）
            save_message(session_id, "assistant", kb_answer)
            return jsonify({
                "reply": kb_answer,
                "session_id": session_id,
                "source": "knowledge_base",  # 标记来源，方便调试
            })

        # ========== 阶段2：调用 AI ==========
        print(f"[AI调用] 用户: {user_message[:50]}...")

        # 构建消息列表：系统提示词 + 历史记录 + 当前消息
        history = get_history(session_id, limit=18)  # 取最近18条
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages.extend(history)

        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            temperature=0.7,
            max_tokens=800,
            top_p=0.9,
            frequency_penalty=0.3,
            presence_penalty=0.2,
        )

        ai_reply = response.choices[0].message.content
        usage = response.usage
        print(f"[Token消耗] 输入:{usage.prompt_tokens} | 输出:{usage.completion_tokens} | 总计:{usage.total_tokens}")

        # 保存 AI 回复到数据库
        save_message(session_id, "assistant", ai_reply)

        return jsonify({
            "reply": ai_reply,
            "session_id": session_id,
            "source": "ai",  # 标记来源
        })

    except Exception as e:
        print(f"[错误] {e}")
        return jsonify({
            "error": str(e),
            "reply": "抱歉，我暂时无法处理您的请求 😢\n\n请您稍后再试，或拨打客服热线 400-888-6666 联系人工客服。"
        }), 500

# ============================================
# 路由：查看对话历史
# ============================================
@app.route("/api/history")
def history_api():
    """查看指定会话的历史记录"""
    session_id = request.args.get("session_id", "default")
    limit = request.args.get("limit", 50, type=int)
    history = get_history(session_id, limit)
    return jsonify({
        "session_id": session_id,
        "count": len(history),
        "messages": history,
    })

# ============================================
# 路由：知识库管理（简单版）
# ============================================
@app.route("/api/knowledge")
def knowledge_api():
    """查看知识库内容（方便调试和报告展示）"""
    return jsonify({
        "total_categories": len(knowledge_base),
        "categories": list(knowledge_base.keys()),
        "data": knowledge_base,
    })

# ============================================
# 路由：商品 API
# ============================================
@app.route("/api/products")
def products_api():
    """返回所有商品列表（支持分类筛选）"""
    category = request.args.get("category", "")
    if category:
        filtered = [p for p in products_data if p.get("category") == category]
        return jsonify(filtered)
    return jsonify(products_data)

@app.route("/api/products/<int:product_id>")
def product_detail_api(product_id):
    """返回单个商品详情"""
    for p in products_data:
        if p["id"] == product_id:
            return jsonify(p)
    return jsonify({"error": "商品不存在"}), 404

# ============================================
# 管理员认证
# ============================================
def login_required(f):
    """登录验证装饰器：页面请求重定向到登录页，API 请求返回 401 JSON"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("admin_logged_in"):
            if request.path.startswith("/api/"):
                return jsonify({"error": "未登录", "redirect": "/admin/login"}), 401
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return decorated_function

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    """管理员登录页面"""
    error = None
    if request.method == "POST":
        password = request.form.get("password", "")
        if password == ADMIN_PASSWORD:
            session["admin_logged_in"] = True
            return redirect(url_for("admin_panel"))
        error = "密码错误，请重试"
    # 已登录直接跳转
    if session.get("admin_logged_in"):
        return redirect(url_for("admin_panel"))
    return render_template("login.html", error=error)

@app.route("/admin/logout")
def admin_logout():
    """退出登录"""
    session.pop("admin_logged_in", None)
    return redirect(url_for("admin_login"))

# ============================================
# 路由：管理后台页面
# ============================================
@app.route("/admin")
@login_required
def admin_panel():
    """管理员后台页面"""
    return render_template("admin.html")

# ============================================
# 管理 API：仪表盘统计
# ============================================
@app.route("/api/admin/stats")
@login_required
def admin_stats():
    """返回仪表盘统计数据"""
    db = get_db()
    total_messages = db.execute("SELECT COUNT(*) FROM conversations").fetchone()[0]
    sessions = db.execute("SELECT COUNT(DISTINCT session_id) FROM conversations").fetchone()[0]
    return jsonify({
        "products": len(products_data),
        "knowledge": len(knowledge_base),
        "messages": total_messages,
        "sessions": sessions,
    })

# ============================================
# 管理 API：对话会话列表
# ============================================
@app.route("/api/admin/conversations")
@login_required
def admin_conversations():
    """返回所有对话会话（按 session_id 分组）"""
    db = get_db()
    rows = db.execute("""
        SELECT session_id, COUNT(*) as msg_count,
               MIN(created_at) as first_time, MAX(created_at) as last_time
        FROM conversations
        GROUP BY session_id
        ORDER BY last_time DESC
        LIMIT 100
    """).fetchall()
    sessions = []
    for r in rows:
        sessions.append({
            "session_id": r["session_id"],
            "msg_count": r["msg_count"],
            "first_time": r["first_time"],
            "last_time": r["last_time"],
        })
    return jsonify(sessions)

@app.route("/api/admin/conversations/<session_id>")
@login_required
def admin_conversation_detail(session_id):
    """返回指定会话的完整消息"""
    messages = get_history(session_id, limit=200)
    return jsonify({"session_id": session_id, "messages": messages})

# ============================================
# 管理 API：知识库 CRUD
# ============================================
@app.route("/api/admin/knowledge", methods=["POST"])
@login_required
def admin_add_knowledge():
    """添加知识库条目"""
    global knowledge_base
    data = request.get_json()
    category = data.get("category", "").strip()
    keywords = data.get("keywords", [])
    answer = data.get("answer", "").strip()

    if not category or not answer:
        return jsonify({"error": "类别名和答案不能为空"}), 400
    if category in knowledge_base:
        return jsonify({"error": f"类别「{category}」已存在，请用编辑功能"}), 400

    knowledge_base[category] = {"keywords": keywords, "answer": answer}
    save_knowledge_base()
    return jsonify({"ok": True, "category": category})

@app.route("/api/admin/knowledge/<category>", methods=["PUT"])
@login_required
def admin_update_knowledge(category):
    """更新知识库条目"""
    global knowledge_base
    data = request.get_json()

    if category not in knowledge_base:
        return jsonify({"error": f"类别「{category}」不存在"}), 404

    # 支持修改类别名
    new_category = data.get("category", category).strip()
    keywords = data.get("keywords", knowledge_base[category]["keywords"])
    answer = data.get("answer", knowledge_base[category]["answer"])

    if new_category != category:
        # 改名：删除旧的，新增
        if new_category in knowledge_base:
            return jsonify({"error": f"目标类别「{new_category}」已存在"}), 400
        del knowledge_base[category]

    knowledge_base[new_category] = {"keywords": keywords, "answer": answer}
    save_knowledge_base()
    return jsonify({"ok": True, "category": new_category})

@app.route("/api/admin/knowledge/<category>", methods=["DELETE"])
@login_required
def admin_delete_knowledge(category):
    """删除知识库条目"""
    global knowledge_base
    if category not in knowledge_base:
        return jsonify({"error": f"类别「{category}」不存在"}), 404

    del knowledge_base[category]
    save_knowledge_base()
    return jsonify({"ok": True})

# ============================================
# 管理 API：商品 CRUD
# ============================================
@app.route("/api/admin/products", methods=["POST"])
@login_required
def admin_add_product():
    """添加商品"""
    global products_data
    data = request.get_json()

    # 自动生成新 ID
    max_id = max((p["id"] for p in products_data), default=0)
    new_product = {
        "id": max_id + 1,
        "name": data.get("name", ""),
        "category": data.get("category", ""),
        "price": int(data.get("price", 0)),
        "originalPrice": int(data.get("originalPrice", 0)),
        "sales": int(data.get("sales", 0)),
        "rating": float(data.get("rating", 5.0)),
        "colors": data.get("colors", []),
        "sizes": data.get("sizes", []),
        "image": data.get("image", ""),
        "imageColor": data.get("imageColor", "#f0e0e5"),
        "imagePath": data.get("imagePath", ""),
        "description": data.get("description", ""),
        "reviews": data.get("reviews", []),
    }

    if not new_product["name"] or not new_product["category"]:
        return jsonify({"error": "商品名称和分类不能为空"}), 400

    products_data.append(new_product)
    save_products()
    return jsonify({"ok": True, "product": new_product})

@app.route("/api/admin/products/<int:product_id>", methods=["PUT"])
@login_required
def admin_update_product(product_id):
    """更新商品"""
    global products_data
    data = request.get_json()

    for i, p in enumerate(products_data):
        if p["id"] == product_id:
            products_data[i].update({
                "name": data.get("name", p["name"]),
                "category": data.get("category", p["category"]),
                "price": int(data.get("price", p["price"])),
                "originalPrice": int(data.get("originalPrice", p["originalPrice"])),
                "sales": int(data.get("sales", p["sales"])),
                "rating": float(data.get("rating", p["rating"])),
                "colors": data.get("colors", p["colors"]),
                "sizes": data.get("sizes", p["sizes"]),
                "image": data.get("image", p["image"]),
                "imageColor": data.get("imageColor", p["imageColor"]),
                "imagePath": data.get("imagePath", p["imagePath"]),
                "description": data.get("description", p["description"]),
                "reviews": data.get("reviews", p["reviews"]),
            })
            save_products()
            return jsonify({"ok": True, "product": products_data[i]})

    return jsonify({"error": "商品不存在"}), 404

@app.route("/api/admin/products/<int:product_id>", methods=["DELETE"])
@login_required
def admin_delete_product(product_id):
    """删除商品"""
    global products_data
    for i, p in enumerate(products_data):
        if p["id"] == product_id:
            del products_data[i]
            save_products()
            return jsonify({"ok": True})

    return jsonify({"error": "商品不存在"}), 404

# ============================================
# 启动服务器
# ============================================
# 应用启动时自动初始化数据库
init_db()
print("📦 数据库已就绪")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print("=" * 50)
    print("🛍️  潮衣阁 AI 客服机器人 已启动！")
    print(f"   访问地址: http://127.0.0.1:{port}")
    print(f"   AI 模型: {MODEL_NAME}")
    print(f"   知识库条目: {len(knowledge_base)} 条")
    print(f"   商品数量: {len(products_data)} 件")
    print(f"   数据库: {DATABASE}")
    print("=" * 50)
    # VS Code serverReadyAction 标记 — 不要修改这行！
    print(f"Server ready at http://127.0.0.1:{port}")
    app.run(debug=False, host="0.0.0.0", port=port)
