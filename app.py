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

# Windows 下强制 UTF-8 编码
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

from flask import Flask, render_template, request, jsonify, g
from flask_cors import CORS
from openai import OpenAI

# ============================================
# 配置区
# ============================================
DEEPSEEK_API_KEY = os.environ.get("DEEPSEEK_API_KEY", "sk-a81287eb10da4297b399638205af66ef")
DEEPSEEK_BASE_URL = "https://api.deepseek.com"
MODEL_NAME = "deepseek-chat"
DATABASE = "chat_history.db"           # SQLite 数据库文件
KNOWLEDGE_BASE_FILE = "knowledge_base.json"  # 知识库文件

# 创建 Flask 应用
app = Flask(__name__)
CORS(app)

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
# 启动服务器
# ============================================
if __name__ == "__main__":
    init_db()
    # 云端部署时从环境变量读取端口，本地默认 5000
    port = int(os.environ.get("PORT", 5000))
    print("=" * 50)
    print("🛍️  潮衣阁 AI 客服机器人 已启动！")
    print(f"   访问地址: http://127.0.0.1:{port}")
    print(f"   AI 模型: {MODEL_NAME}")
    print(f"   知识库条目: {len(knowledge_base)} 条")
    print(f"   数据库: {DATABASE}")
    print("=" * 50)
    app.run(debug=False, host="0.0.0.0", port=port)
