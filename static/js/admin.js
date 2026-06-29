/**
 * 潮衣阁 — 管理后台交互逻辑
 * 仪表盘 / 知识库CRUD / 商品CRUD / 对话历史
 */

// ========== 全局状态 ==========
let currentTab = 'dashboard';
let allProducts = [];
let allKnowledge = {};
let currentConvId = null;

// ========== 通用 fetch 封装（自动处理未登录） ==========
async function apiFetch(url, options = {}) {
    const res = await fetch(url, options);
    if (res.status === 401) {
        const data = await res.json();
        window.location.href = data.redirect || '/admin/login';
        throw new Error('未登录');
    }
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return res;
}

// ========== 初始化 ==========
document.addEventListener('DOMContentLoaded', () => {
    // 侧边栏导航切换
    document.querySelectorAll('.nav-item').forEach(btn => {
        btn.addEventListener('click', () => switchTab(btn.dataset.tab));
    });

    // 弹窗遮罩点击关闭
    document.getElementById('knowledgeModal').addEventListener('click', function(e) {
        if (e.target === this) closeKnowledgeModal();
    });
    document.getElementById('productModal').addEventListener('click', function(e) {
        if (e.target === this) closeProductModal();
    });

    // 知识库保存按钮
    document.getElementById('btnSaveKnowledge').addEventListener('click', saveKnowledge);
    document.getElementById('btnAddKnowledge').addEventListener('click', () => openKnowledgeModal());

    // 商品保存按钮
    document.getElementById('btnSaveProduct').addEventListener('click', saveProduct);
    document.getElementById('btnAddProduct').addEventListener('click', () => openProductModal());

    // 对话搜索
    document.getElementById('convSearch').addEventListener('input', debounce(loadConversations, 300));

    // 初始加载
    loadStats();
    loadKnowledgeTable();
    loadProductsTable();
    loadConversations();
});

// ========== Tab 切换 ==========
function switchTab(tab) {
    currentTab = tab;
    document.querySelectorAll('.nav-item').forEach(b => b.classList.remove('active'));
    document.querySelector(`[data-tab="${tab}"]`).classList.add('active');
    document.querySelectorAll('.tab-content').forEach(s => s.classList.remove('active'));
    document.getElementById(`tab-${tab}`).classList.add('active');

    // 切换时刷新数据
    if (tab === 'dashboard') loadStats();
    if (tab === 'knowledge') loadKnowledgeTable();
    if (tab === 'products') loadProductsTable();
    if (tab === 'conversations') loadConversations();
}

// ========== 仪表盘 ==========
async function loadStats() {
    try {
        const res = await apiFetch('/api/admin/stats');
        const data = await res.json();
        document.getElementById('statProducts').textContent = data.products;
        document.getElementById('statKnowledge').textContent = data.knowledge;
        document.getElementById('statMessages').textContent = data.messages;
        document.getElementById('statSessions').textContent = data.sessions;
    } catch (e) {
        console.error('加载统计数据失败:', e);
    }

    // 最近对话
    try {
        const res = await apiFetch('/api/admin/conversations');
        const sessions = await res.json();
        const container = document.getElementById('recentConversations');
        if (sessions.length === 0) {
            container.innerHTML = '<p class="empty-text">暂无对话记录</p>';
            return;
        }
        container.innerHTML = sessions.slice(0, 10).map(s => `
            <div style="display:flex;justify-content:space-between;align-items:center;padding:10px 0;border-bottom:1px solid #f5f5f5;">
                <div>
                    <span style="font-family:monospace;font-size:12px;color:#999;">${s.session_id}</span>
                    <span style="margin-left:12px;font-size:13px;color:#666;">${s.msg_count} 条消息</span>
                </div>
                <span style="font-size:12px;color:#aaa;">${s.last_time}</span>
            </div>
        `).join('');
    } catch (e) {
        console.error('加载对话列表失败:', e);
    }
}

// ========== 知识库管理 ==========
async function loadKnowledgeTable() {
    try {
        const res = await fetch('/api/knowledge');
        const data = await res.json();
        allKnowledge = data.data;
        renderKnowledgeTable(allKnowledge);
    } catch (e) {
        console.error('加载知识库失败:', e);
    }
}

function renderKnowledgeTable(kb) {
    const tbody = document.getElementById('knowledgeTableBody');
    const entries = Object.entries(kb);
    if (entries.length === 0) {
        tbody.innerHTML = '<tr><td colspan="4" class="empty-text">暂无知识库条目</td></tr>';
        return;
    }
    tbody.innerHTML = entries.map(([cat, item]) => `
        <tr>
            <td><strong>${escHtml(cat)}</strong></td>
            <td class="td-keywords">${escHtml(item.keywords.join(', '))}</td>
            <td class="td-answer">${escHtml(item.answer)}</td>
            <td class="td-actions">
                <button class="btn-sm btn-edit" onclick="editKnowledge('${escAttr(cat)}')">✏️ 编辑</button>
                <button class="btn-sm btn-danger" onclick="deleteKnowledge('${escAttr(cat)}')">🗑 删除</button>
            </td>
        </tr>
    `).join('');
}

function openKnowledgeModal(category = null) {
    const modal = document.getElementById('knowledgeModal');
    if (category) {
        document.getElementById('knowledgeModalTitle').textContent = '编辑知识库条目';
        document.getElementById('kEditMode').value = 'edit';
        document.getElementById('kOldCategory').value = category;
        document.getElementById('kCategory').value = category;
        document.getElementById('kKeywords').value = (allKnowledge[category]?.keywords || []).join(', ');
        document.getElementById('kAnswer').value = allKnowledge[category]?.answer || '';
    } else {
        document.getElementById('knowledgeModalTitle').textContent = '添加知识库条目';
        document.getElementById('kEditMode').value = 'add';
        document.getElementById('kOldCategory').value = '';
        document.getElementById('kCategory').value = '';
        document.getElementById('kKeywords').value = '';
        document.getElementById('kAnswer').value = '';
    }
    modal.classList.add('open');
}

function editKnowledge(category) {
    openKnowledgeModal(category);
}

function closeKnowledgeModal() {
    document.getElementById('knowledgeModal').classList.remove('open');
}

async function saveKnowledge() {
    const mode = document.getElementById('kEditMode').value;
    const oldCat = document.getElementById('kOldCategory').value;
    const category = document.getElementById('kCategory').value.trim();
    const keywordsStr = document.getElementById('kKeywords').value.trim();
    const answer = document.getElementById('kAnswer').value.trim();

    if (!category || !answer) return alert('请填写类别名和回复内容');

    const keywords = keywordsStr ? keywordsStr.split(/[,，]/).map(k => k.trim()).filter(Boolean) : [];
    const body = { category, keywords, answer };

    try {
        let res;
        if (mode === 'edit') {
            res = await apiFetch(`/api/admin/knowledge/${encodeURIComponent(oldCat)}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(body),
            });
        } else {
            res = await apiFetch('/api/admin/knowledge', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(body),
            });
        }
        const data = await res.json();
        if (data.error) { alert(data.error); return; }
        closeKnowledgeModal();
        loadKnowledgeTable();
        loadStats();
    } catch (e) {
        alert('保存失败: ' + e.message);
    }
}

async function deleteKnowledge(category) {
    if (!confirm(`确定要删除知识库条目「${category}」吗？此操作不可恢复。`)) return;
    try {
        await apiFetch(`/api/admin/knowledge/${encodeURIComponent(category)}`, { method: 'DELETE' });
        loadKnowledgeTable();
        loadStats();
    } catch (e) {
        alert('删除失败: ' + e.message);
    }
}

// ========== 商品管理 ==========
async function loadProductsTable() {
    try {
        const res = await fetch('/api/products');
        allProducts = await res.json();
        renderProductsTable(allProducts);
    } catch (e) {
        console.error('加载商品失败:', e);
    }
}

function renderProductsTable(products) {
    const tbody = document.getElementById('productsTableBody');
    if (products.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" class="empty-text">暂无商品</td></tr>';
        return;
    }
    tbody.innerHTML = products.map(p => `
        <tr>
            <td>${p.id}</td>
            <td><strong>${escHtml(p.name)}</strong></td>
            <td><span style="background:#fff0f5;color:#c2185b;padding:2px 8px;border-radius:10px;font-size:12px;">${escHtml(p.category)}</span></td>
            <td style="color:#e91e63;font-weight:600;">¥${p.price}</td>
            <td>${p.sales > 1000 ? (p.sales/1000).toFixed(1)+'k' : p.sales}</td>
            <td>⭐ ${p.rating}</td>
            <td class="td-actions">
                <button class="btn-sm btn-edit" onclick="editProduct(${p.id})">✏️ 编辑</button>
                <button class="btn-sm btn-danger" onclick="deleteProduct(${p.id})">🗑 删除</button>
            </td>
        </tr>
    `).join('');
}

function openProductModal(product = null) {
    const modal = document.getElementById('productModal');
    if (product) {
        document.getElementById('productModalTitle').textContent = '编辑商品';
        document.getElementById('pEditMode').value = 'edit';
        document.getElementById('pOldId').value = product.id;
        document.getElementById('pName').value = product.name || '';
        document.getElementById('pCategory').value = product.category || '连衣裙';
        document.getElementById('pPrice').value = product.price || 0;
        document.getElementById('pOriginalPrice').value = product.originalPrice || 0;
        document.getElementById('pSales').value = product.sales || 0;
        document.getElementById('pRating').value = product.rating || 5.0;
        document.getElementById('pColors').value = (product.colors || []).join(', ');
        document.getElementById('pSizes').value = (product.sizes || []).join(', ');
        document.getElementById('pImagePath').value = product.imagePath || '';
        document.getElementById('pImageColor').value = product.imageColor || '#fce4ec';
        document.getElementById('pDescription').value = product.description || '';
    } else {
        document.getElementById('productModalTitle').textContent = '添加商品';
        document.getElementById('pEditMode').value = 'add';
        document.getElementById('pOldId').value = '';
        document.getElementById('pName').value = '';
        document.getElementById('pCategory').value = '连衣裙';
        document.getElementById('pPrice').value = '';
        document.getElementById('pOriginalPrice').value = '';
        document.getElementById('pSales').value = 0;
        document.getElementById('pRating').value = 5.0;
        document.getElementById('pColors').value = '';
        document.getElementById('pSizes').value = 'S,M,L';
        document.getElementById('pImagePath').value = '';
        document.getElementById('pImageColor').value = '#fce4ec';
        document.getElementById('pDescription').value = '';
    }
    modal.classList.add('open');
}

function editProduct(id) {
    const product = allProducts.find(p => p.id === id);
    if (product) openProductModal(product);
}

function closeProductModal() {
    document.getElementById('productModal').classList.remove('open');
}

async function saveProduct() {
    const mode = document.getElementById('pEditMode').value;
    const oldId = parseInt(document.getElementById('pOldId').value) || 0;

    const body = {
        name: document.getElementById('pName').value.trim(),
        category: document.getElementById('pCategory').value,
        price: parseInt(document.getElementById('pPrice').value) || 0,
        originalPrice: parseInt(document.getElementById('pOriginalPrice').value) || 0,
        sales: parseInt(document.getElementById('pSales').value) || 0,
        rating: parseFloat(document.getElementById('pRating').value) || 5.0,
        colors: document.getElementById('pColors').value.split(/[,，]/).map(s => s.trim()).filter(Boolean),
        sizes: document.getElementById('pSizes').value.split(/[,，]/).map(s => s.trim()).filter(Boolean),
        imagePath: document.getElementById('pImagePath').value.trim(),
        imageColor: document.getElementById('pImageColor').value.trim() || '#fce4ec',
        description: document.getElementById('pDescription').value.trim(),
    };

    if (!body.name || !body.category) return alert('请填写商品名称和分类');

    try {
        let res;
        if (mode === 'edit') {
            res = await apiFetch(`/api/admin/products/${oldId}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(body),
            });
        } else {
            res = await apiFetch('/api/admin/products', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(body),
            });
        }
        const data = await res.json();
        if (data.error) { alert(data.error); return; }
        closeProductModal();
        loadProductsTable();
        loadStats();
    } catch (e) {
        alert('保存失败: ' + e.message);
    }
}

async function deleteProduct(id) {
    if (!confirm('确定要删除该商品吗？此操作不可恢复。')) return;
    try {
        await apiFetch(`/api/admin/products/${id}`, { method: 'DELETE' });
        loadProductsTable();
        loadStats();
    } catch (e) {
        alert('删除失败: ' + e.message);
    }
}

// ========== 对话历史 ==========
async function loadConversations() {
    const keyword = document.getElementById('convSearch').value.trim().toLowerCase();
    const container = document.getElementById('convList');

    try {
        const res = await apiFetch('/api/admin/conversations');
        let sessions = await res.json();

        if (keyword) {
            // 对包含关键词的会话做客户端过滤（简单方案）
            sessions = sessions.filter(s => s.session_id.toLowerCase().includes(keyword));
        }

        if (sessions.length === 0) {
            container.innerHTML = '<p class="empty-text">暂无对话记录</p>';
            return;
        }

        container.innerHTML = sessions.map(s => `
            <div class="conv-item ${s.session_id === currentConvId ? 'active' : ''}"
                 onclick="viewConversation('${escAttr(s.session_id)}')">
                <div class="conv-id">${escHtml(s.session_id)}</div>
                <div class="conv-meta">💬 ${s.msg_count} 条消息 · ${s.last_time}</div>
            </div>
        `).join('');
    } catch (e) {
        console.error('加载对话列表失败:', e);
    }
}

async function viewConversation(sessionId) {
    currentConvId = sessionId;
    const detail = document.getElementById('convDetail');

    // 高亮选中项
    document.querySelectorAll('.conv-item').forEach(el => el.classList.remove('active'));
    const items = document.querySelectorAll('.conv-item');
    items.forEach(el => {
        if (el.querySelector('.conv-id')?.textContent === sessionId) {
            el.classList.add('active');
        }
    });

    try {
        const res = await apiFetch(`/api/admin/conversations/${encodeURIComponent(sessionId)}`);
        const data = await res.json();
        const messages = data.messages || [];

        if (messages.length === 0) {
            detail.innerHTML = '<div class="conv-placeholder">该会话暂无消息</div>';
            return;
        }

        detail.innerHTML = messages.map(m => `
            <div class="conv-message ${m.role === 'assistant' ? 'assistant' : 'user'}">
                <div class="conv-avatar">${m.role === 'assistant' ? '🤖' : '🙋'}</div>
                <div class="conv-bubble">${escHtml(m.content).replace(/\n/g, '<br>')}</div>
            </div>
        `).join('');
        detail.scrollTop = detail.scrollHeight;
    } catch (e) {
        detail.innerHTML = '<div class="conv-placeholder">加载失败</div>';
    }
}

// ========== 工具函数 ==========
function escHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

function escAttr(str) {
    return str.replace(/'/g, "\\'").replace(/"/g, '&quot;').replace(/</g, '&lt;');
}

function debounce(fn, delay) {
    let timer;
    return function(...args) {
        clearTimeout(timer);
        timer = setTimeout(() => fn.apply(this, args), delay);
    };
}
