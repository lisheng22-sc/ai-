/**
 * 潮衣阁 AI 客服 — 前端交互逻辑（完整版）
 */
const chatBody       = document.getElementById("chatBody");
const userInput      = document.getElementById("userInput");
const sendBtn        = document.getElementById("sendBtn");
const quickQuestions = document.getElementById("quickQuestions");
const newChatBtn     = document.getElementById("newChatBtn");

const API_URL = "/api/chat";
let sessionId = "user_" + Date.now();
let isWaiting = false;  // 是否正在等待AI回复

// ========== 欢迎消息模板 ==========
const WELCOME_HTML = `
    <div class="message bot-message">
        <div class="message-avatar">🤖</div>
        <div class="message-bubble">
            <p>您好！欢迎来到 <b>潮衣阁</b> 🌸</p>
            <p>我是您的专属客服小助手，可以帮您解答：</p>
            <ul>
                <li>👚 产品咨询（款式、面料、尺码）</li>
                <li>📦 订单查询与物流跟踪</li>
                <li>🔄 退换货政策与流程</li>
                <li>💰 优惠活动与会员权益</li>
            </ul>
            <p>请问有什么可以帮您的？</p>
        </div>
    </div>
`;

// ========== 格式化消息 ==========
function formatMessage(text) {
    text = text.replace(/\*\*(.*?)\*\*/g, "<b>$1</b>");
    text = text.replace(/\n/g, "<br>");
    return text;
}

// ========== 获取当前时间 ==========
function getTime() {
    const now = new Date();
    return now.getHours().toString().padStart(2, "0") + ":"
         + now.getMinutes().toString().padStart(2, "0");
}

// ========== 显示消息 ==========
function addMessage(text, type) {
    const messageDiv = document.createElement("div");
    messageDiv.className = `message ${type}-message`;
    const avatar = type === "user" ? "🙋" : "🤖";

    messageDiv.innerHTML = `
        <div class="message-avatar">${avatar}</div>
        <div class="message-content">
            <div class="message-bubble">${formatMessage(text)}</div>
            <div class="message-time">${getTime()}</div>
        </div>
    `;

    chatBody.appendChild(messageDiv);
    scrollToBottom();
}

// ========== 正在输入动画 ==========
function showTyping() {
    hideTyping();
    const typingDiv = document.createElement("div");
    typingDiv.className = "message bot-message";
    typingDiv.id = "typingIndicator";
    typingDiv.innerHTML = `
        <div class="message-avatar">🤖</div>
        <div class="message-bubble typing-dots">
            <span></span><span></span><span></span>
        </div>
    `;
    chatBody.appendChild(typingDiv);
    scrollToBottom();
}

function hideTyping() {
    const typing = document.getElementById("typingIndicator");
    if (typing) typing.remove();
}

// ========== 滚动到底部 ==========
function scrollToBottom() {
    chatBody.scrollTop = chatBody.scrollHeight;
}

// ========== 设置输入状态 ==========
function setWaiting(waiting) {
    isWaiting = waiting;
    sendBtn.disabled = waiting;
    userInput.disabled = waiting;

    if (waiting) {
        sendBtn.textContent = "等待中...";
    } else {
        sendBtn.textContent = "发送";
        userInput.focus();
    }
}

// ========== 发送消息（核心） ==========
async function sendMessage() {
    if (isWaiting) return;  // 正在等回复，不重复发送

    const text = userInput.value.trim();
    if (!text) return;

    addMessage(text, "user");
    userInput.value = "";
    setWaiting(true);
    showTyping();

    try {
        const response = await fetch(API_URL, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: text, session_id: sessionId }),
        });

        const data = await response.json();
        hideTyping();

        if (data.reply) {
            addMessage(data.reply, "bot");
        }
    } catch (error) {
        hideTyping();
        console.error("API 调用失败:", error);
        addMessage("抱歉，网络好像出了点问题 😢<br><br>请您稍后再试，或拨打客服热线 <b>400-888-6666</b>。", "bot");
    } finally {
        setWaiting(false);
    }
}

// ========== 开始新对话 ==========
function newChat() {
    sessionId = "user_" + Date.now();  // 生成新的会话ID
    chatBody.innerHTML = WELCOME_HTML;  // 重置为欢迎消息
    userInput.value = "";
    userInput.focus();
    console.log("🔄 新对话已开始，会话ID:", sessionId);
}

// ========== 事件监听 ==========
sendBtn.addEventListener("click", sendMessage);

userInput.addEventListener("keydown", function(event) {
    if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        sendMessage();
    }
});

quickQuestions.addEventListener("click", function(event) {
    if (event.target.classList.contains("quick-btn")) {
        const question = event.target.getAttribute("data-question");
        userInput.value = question;
        sendMessage();
    }
});

newChatBtn.addEventListener("click", function() {
    if (isWaiting) return;
    newChat();
});

// ========== 页面初始化 ==========
userInput.focus();
console.log("🛍️ 潮衣阁 AI 客服已就绪！");
console.log("  会话ID:", sessionId);
console.log("  功能: 知识库匹配 + DeepSeek AI + SQLite存储");
