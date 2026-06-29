/**
 * 潮衣阁店铺 — 前端交互
 * 商品展示 / 搜索筛选 / 详情弹窗 / 客服聊天
 */

// ========== 全局状态 ==========
let allProducts = [];
let currentCategory = "全部";
let chatSessionId = "shop_" + Date.now();

// ========== 页面元素 ==========
const productGrid    = document.getElementById("productGrid");
const searchInput    = document.getElementById("searchInput");
const categoryBtns   = document.querySelectorAll(".cat-btn");
const productCount   = document.getElementById("productCount");
const productModal   = document.getElementById("productModal");
const modalContent   = document.getElementById("modalContent");
const chatFloatBtn   = document.getElementById("chatFloatBtn");
const chatPopup      = document.getElementById("chatPopup");
const chatCloseBtn   = document.getElementById("chatCloseBtn");
const chatPopupBody  = document.getElementById("chatPopupBody");
const popupInput     = document.getElementById("popupInput");
const popupSendBtn   = document.getElementById("popupSendBtn");
const chatBadge      = document.querySelector(".chat-badge");

// ========== 加载商品 ==========
async function loadProducts() {
    try {
        const res = await fetch("/api/products");
        allProducts = await res.json();
        renderProducts(allProducts);
    } catch (e) {
        console.error("加载商品失败:", e);
        productGrid.innerHTML = "<p style='text-align:center;padding:40px;color:#999;'>加载失败，请刷新重试</p>";
    }
}

// ========== 渲染商品网格 ==========
function renderProducts(products) {
    productGrid.innerHTML = "";
    productCount.textContent = products.length;

    if (products.length === 0) {
        productGrid.innerHTML = "<p style='text-align:center;padding:60px;color:#999;grid-column:1/-1;'>😢 没有找到匹配的商品，试试其他关键词吧~</p>";
        return;
    }

    products.forEach(p => {
        const card = document.createElement("div");
        card.className = "product-card";
        card.onclick = () => openDetail(p);

        // 折扣标签
        const discount = Math.round((1 - p.price / p.originalPrice) * 100);
        const tagHtml = discount > 0 ? `<span class="prod-tag">-${discount}%</span>` : "";

        // 星星评分
        const stars = "★".repeat(Math.floor(p.rating)) + (p.rating % 1 >= 0.5 ? "☆" : "");

        // 有真实图片用 img，没有就用渐变色占位
        const imageContent = p.imagePath
            ? `<img src="${p.imagePath}" alt="${p.name}" class="prod-img">`
            : `<span>${p.image}</span>`;

        card.innerHTML = `
            <div class="product-image" style="background: linear-gradient(135deg, ${p.imageColor}, ${p.imageColor}dd);">
                ${tagHtml}
                ${imageContent}
            </div>
            <div class="product-info">
                <h3>${p.name}</h3>
                <div class="product-price-row">
                    <span class="product-price">${p.price}</span>
                    <span class="product-original-price">¥${p.originalPrice}</span>
                </div>
                <div class="product-meta">
                    <span class="product-rating">${stars} ${p.rating}</span>
                    <span>已售 ${p.sales > 1000 ? (p.sales/1000).toFixed(1)+"k" : p.sales}</span>
                </div>
            </div>
        `;
        productGrid.appendChild(card);
    });
}

// ========== 打开商品详情弹窗 ==========
function openDetail(product) {
    const discount = Math.round((1 - product.price / product.originalPrice) * 100);
    const stars = "★".repeat(Math.floor(product.rating)) + (product.rating % 1 >= 0.5 ? "☆" : "");

    let reviewsHtml = "";
    product.reviews.forEach(r => {
        reviewsHtml += `
            <div class="review-item">
                <div class="review-header">
                    <span class="review-user">${r.user}</span>
                    <span class="review-stars">${"★".repeat(r.rating)}${"☆".repeat(5-r.rating)}</span>
                </div>
                <div class="review-content">${r.content}</div>
                <div class="review-meta">${r.size}码 / ${r.color} · ${r.date}</div>
            </div>
        `;
    });

    modalContent.innerHTML = `
        <button class="modal-close-btn" onclick="closeDetail()">✕</button>
        <div class="modal-image" style="background: linear-gradient(135deg, ${product.imageColor}, ${product.imageColor}dd);">
            ${product.imagePath ? `<img src="${product.imagePath}" alt="${product.name}" class="modal-prod-img">` : `<span>${product.image}</span>`}
        </div>
        <div class="modal-info">
            <h2>${product.name} ${discount > 0 ? '<span style="color:#e91e63;font-size:14px;">-' + discount + '%</span>' : ''}</h2>
            <div class="modal-price-row">
                <span class="modal-price">${product.price}</span>
                <span class="modal-original-price">¥${product.originalPrice}</span>
            </div>
            <div class="product-meta" style="margin-bottom:12px;">
                <span class="product-rating">${stars} ${product.rating}</span>
                <span>已售 ${product.sales}</span>
            </div>
            <p class="modal-desc">${product.description}</p>

            <div class="modal-colors">
                <h4>颜色选择</h4>
                <div class="color-options">
                    ${product.colors.map((c,i) => `<span class="color-tag ${i===0?'selected':''}" onclick="selectOption(this,'color-tag')">${c}</span>`).join("")}
                </div>
            </div>

            <div class="modal-sizes">
                <h4>尺码选择</h4>
                <div class="size-options">
                    ${product.sizes.map((s,i) => `<span class="size-tag ${i===1?'selected':''}" onclick="selectOption(this,'size-tag')">${s}</span>`).join("")}
                </div>
            </div>

            <div class="reviews-section">
                <h4>📝 买家评价（${product.reviews.length}条）</h4>
                ${reviewsHtml}
            </div>
        </div>
    `;

    productModal.classList.add("open");
    document.body.style.overflow = "hidden";
}

function selectOption(el, cls) {
    el.parentElement.querySelectorAll("." + cls).forEach(t => t.classList.remove("selected"));
    el.classList.add("selected");
}

function closeDetail() {
    productModal.classList.remove("open");
    document.body.style.overflow = "";
}

productModal.addEventListener("click", function(e) {
    if (e.target === productModal) closeDetail();
});

// ========== 搜索 ==========
searchInput.addEventListener("input", function() {
    filterAndRender();
});

// ========== 分类筛选 ==========
categoryBtns.forEach(btn => {
    btn.addEventListener("click", function() {
        categoryBtns.forEach(b => b.classList.remove("active"));
        this.classList.add("active");
        currentCategory = this.dataset.cat;
        filterAndRender();
    });
});

function filterAndRender() {
    const keyword = searchInput.value.toLowerCase().trim();
    let filtered = allProducts;

    if (currentCategory !== "全部") {
        filtered = filtered.filter(p => p.category === currentCategory);
    }

    if (keyword) {
        filtered = filtered.filter(p =>
            p.name.toLowerCase().includes(keyword) ||
            p.category.toLowerCase().includes(keyword) ||
            p.description.toLowerCase().includes(keyword)
        );
    }

    renderProducts(filtered);
}

// ========== 客服聊天弹窗 ==========
chatFloatBtn.addEventListener("click", () => {
    chatPopup.classList.toggle("open");
    chatBadge.classList.remove("show");
    if (chatPopup.classList.contains("open")) {
        popupInput.focus();
    }
});

chatCloseBtn.addEventListener("click", () => {
    chatPopup.classList.remove("open");
});

// 弹窗内发送消息
async function sendPopupMessage() {
    const text = popupInput.value.trim();
    if (!text) return;

    addChatMessage(text, "user");
    popupInput.value = "";

    // 加载动画
    const typingDiv = document.createElement("div");
    typingDiv.className = "message bot-message";
    typingDiv.id = "popupTyping";
    typingDiv.innerHTML = `
        <div class="message-avatar">🤖</div>
        <div class="message-bubble typing-dots"><span></span><span></span><span></span></div>
    `;
    chatPopupBody.appendChild(typingDiv);
    chatPopupBody.scrollTop = chatPopupBody.scrollHeight;

    try {
        const res = await fetch("/api/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: text, session_id: chatSessionId }),
        });
        const data = await res.json();
        const typing = document.getElementById("popupTyping");
        if (typing) typing.remove();
        if (data.reply) addChatMessage(data.reply, "bot");
    } catch (e) {
        const typing = document.getElementById("popupTyping");
        if (typing) typing.remove();
        addChatMessage("抱歉，网络出了点问题。请拨打客服热线 400-888-6666", "bot");
    }
}

function addChatMessage(text, type) {
    const div = document.createElement("div");
    div.className = `message ${type}-message`;
    const avatar = type === "user" ? "🙋" : "🤖";
    text = text.replace(/\*\*(.*?)\*\*/g, "<b>$1</b>").replace(/\n/g, "<br>");
    div.innerHTML = `
        <div class="message-avatar">${avatar}</div>
        <div class="message-bubble">${text}</div>
    `;
    chatPopupBody.appendChild(div);
    chatPopupBody.scrollTop = chatPopupBody.scrollHeight;

    // 弹窗未打开时显示红点
    if (!chatPopup.classList.contains("open") && type === "bot") {
        chatBadge.classList.add("show");
    }
}

popupSendBtn.addEventListener("click", sendPopupMessage);
popupInput.addEventListener("keydown", function(e) {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        sendPopupMessage();
    }
});

// 关闭弹窗的 ESC 键
document.addEventListener("keydown", function(e) {
    if (e.key === "Escape") {
        if (productModal.classList.contains("open")) closeDetail();
        if (chatPopup.classList.contains("open")) chatPopup.classList.remove("open");
    }
});

// ========== 启动 ==========
loadProducts();
console.log("🛍️ 潮衣阁店铺已就绪！");
