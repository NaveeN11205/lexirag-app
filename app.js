// LexiRAG Workspace Controller (Streamlined View)
const API_BASE = window.location.origin;

// State management
let documents = [];
let selectedDocIds = [];
let conversations = [];
let activeConversationId = null;
let activePreviewDocId = null;

// Category labels helper
const categoryLabels = {
  legal: '⚖ Legal',
  corporate: '🏢 Corporate',
  academic: '🎓 Academic',
  research: '🔬 Research',
  insurance: '📋 Insurance',
  technical: '💻 Technical'
};

// DOM Elements
const documentsContainer = document.getElementById('documents-container');
const activeDocTitle = document.getElementById('active-document-title');
const activeDocMeta = document.getElementById('active-document-meta');
const chatMessagesContainer = document.getElementById('chat-messages-container');
const chatInputField = document.getElementById('chat-input-field');
const sendButton = document.getElementById('send-button');
const suggestedQuestionsPanel = document.getElementById('suggested-questions-panel');
const conversationsContainer = document.getElementById('conversations-container');
const newChatBtn = document.getElementById('new-chat-btn');
const pdfFrame = document.getElementById('pdf-frame');
const pdfPlaceholder = document.getElementById('pdf-placeholder');

// Initialize app
document.addEventListener('DOMContentLoaded', () => {
  initWorkspace();
});

async function initWorkspace() {
  setupEventListeners();
  
  // Parse URL query parameter: ?docs=id1,id2
  const urlParams = new URLSearchParams(window.location.search);
  const docsParam = urlParams.get('docs');
  if (docsParam) {
    selectedDocIds = docsParam.split(',').filter(id => id.trim() !== '');
  }
  
  // Load initial lists
  await refreshDocumentsList();
  await refreshConversationsList();
  
  // Open the first checked document PDF in the viewer automatically
  if (selectedDocIds.length > 0) {
    showPdf(selectedDocIds[0]);
  }
  
  startNewChat();
}

// Setup Event Listeners
function setupEventListeners() {
  // Chat input submit
  sendButton.addEventListener('click', submitQuestion);
  chatInputField.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') {
      submitQuestion();
    }
  });

  // New Chat Click
  newChatBtn.addEventListener('click', startNewChat);
}

// --- API WORKFLOWS ---

// Fetch all documents from server and render checklist
async function refreshDocumentsList() {
  try {
    const response = await fetch(`${API_BASE}/documents`);
    if (!response.ok) throw new Error("Failed to load documents list");
    
    documents = await response.json();
    renderDocumentsList();
  } catch (error) {
    console.error("Load documents error:", error);
    documentsContainer.innerHTML = `<div style="color: #EF4444; font-size:11px; padding:10px;">Failed to load context.</div>`;
  }
}

// Fetch all conversations list
async function refreshConversationsList() {
  try {
    const response = await fetch(`${API_BASE}/conversations`);
    if (!response.ok) throw new Error("Failed to fetch conversations");
    conversations = await response.json();
    renderConversationsList();
  } catch (error) {
    console.error("Load conversations error:", error);
  }
}

// Delete Document
async function deleteDoc(event, docId) {
  event.stopPropagation();
  if (!confirm("Are you sure you want to delete this document from LexiRAG? This removes its metadata and vector indices.")) return;

  try {
    const response = await fetch(`${API_BASE}/document/${docId}`, {
      method: "DELETE"
    });
    if (!response.ok) throw new Error("Delete failed");
    
    // Remove from checked context
    toggleDocumentSelection(docId, false);
    await refreshDocumentsList();
  } catch (err) {
    console.error("Failed to delete document:", err);
    alert("Error deleting document from server.");
  }
}

// --- RENDER SIDEBAR COMPONENTS ---

function renderConversationsList() {
  conversationsContainer.innerHTML = '';
  
  if (conversations.length === 0) {
    conversationsContainer.innerHTML = `
      <div style="text-align: center; color: var(--text-secondary); font-size: 11px; padding: 10px;">
        No recent chat history.
      </div>
    `;
    return;
  }

  conversations.forEach(conv => {
    const isActive = conv.id === activeConversationId;
    const item = document.createElement('div');
    item.className = `chat-history-item ${isActive ? 'active' : ''}`;
    item.innerHTML = `
      <div class="chat-history-title-text" title="${conv.title}">💬 ${conv.title}</div>
      <button class="chat-history-delete-btn" title="Delete session">✕</button>
    `;
    
    // Select click
    item.addEventListener('click', (e) => {
      if (!e.target.classList.contains('chat-history-delete-btn')) {
        selectConversation(conv.id);
      }
    });
    
    // Delete click
    item.querySelector('.chat-history-delete-btn').addEventListener('click', async (e) => {
      e.stopPropagation();
      if (confirm("Delete this conversation session?")) {
        await deleteConversation(conv.id);
      }
    });
    
    conversationsContainer.appendChild(item);
  });
}

function renderDocumentsList() {
  documentsContainer.innerHTML = '';
  
  if (documents.length === 0) {
    documentsContainer.innerHTML = `
      <div style="text-align: center; color: var(--text-secondary); font-size: 12px; padding: 20px 0;">
        No documents indexed yet. Go to Library to upload!
      </div>
    `;
    return;
  }

  documents.forEach(doc => {
    const isProcessing = doc.status === 'processing';
    const isChecked = selectedDocIds.includes(doc.doc_id);
    
    const card = document.createElement('div');
    card.className = `doc-card ${isChecked ? 'active' : ''}`;
    card.style.display = 'flex';
    card.style.flexDirection = 'column';
    card.style.gap = '4px';
    card.style.padding = '10px';
    card.setAttribute('data-id', doc.doc_id);
    
    card.innerHTML = `
      <div class="doc-card-checkbox-wrapper">
        ${!isProcessing ? `
          <input type="checkbox" class="doc-checkbox" id="check-${doc.doc_id}" ${isChecked ? 'checked' : ''}>
        ` : `
          <span style="font-size: 12px; animation: pulse 1.5s infinite;">⏳</span>
        `}
        <span class="doc-name" style="cursor: pointer; flex-grow: 1; font-size:12px;" title="${doc.filename}">${doc.filename}</span>
        ${!isProcessing ? `<button class="doc-delete-btn" style="position:static; opacity:1; padding: 2px 6px;">✕</button>` : ''}
      </div>
      <div class="doc-meta" style="padding-left: 26px; font-size: 10px; display: flex; justify-content: space-between;">
        <span>Pages: ${doc.total_pages}</span>
        <span>${categoryLabels[doc.category] || 'Legal'}</span>
      </div>
    `;

    if (!isProcessing) {
      const nameEl = card.querySelector('.doc-name');
      const checkboxEl = card.querySelector('.doc-checkbox');
      
      // Toggle checked state on card text click
      nameEl.addEventListener('click', () => {
        checkboxEl.checked = !checkboxEl.checked;
        toggleDocumentSelection(doc.doc_id, checkboxEl.checked);
      });
      
      checkboxEl.addEventListener('change', () => {
        toggleDocumentSelection(doc.doc_id, checkboxEl.checked);
      });
      
      card.querySelector('.doc-delete-btn').addEventListener('click', (e) => {
        deleteDoc(e, doc.doc_id);
      });
    }
    
    documentsContainer.appendChild(card);
  });
  
  // Keep headers updated
  updateActiveWorkspaceHeader();
  updateInputAreaState();
  renderFaqChips();
}

// --- CONVERSATION & CHECKLIST FLOWS ---

function startNewChat() {
  activeConversationId = null;
  
  chatMessagesContainer.innerHTML = `
    <div class="chat-empty-state" id="empty-state">
      <div class="empty-icon">⚖</div>
      <h2 class="empty-title">Document Intelligence Assistant</h2>
      <p class="empty-subtitle">
        Select one or more active context files in the sidebar and ask questions. The assistant will retrieve answer page numbers.
      </p>
    </div>
  `;
  
  renderConversationsList();
  updateInputAreaState();
  renderFaqChips();
}

async function selectConversation(convId) {
  activeConversationId = convId;
  renderConversationsList();
  
  chatMessagesContainer.innerHTML = `
    <div style="display:flex; justify-content:center; align-items:center; height:100%; color:var(--text-secondary); font-size:13px;">
      Loading conversation messages...
    </div>
  `;
  
  try {
    const response = await fetch(`${API_BASE}/conversation/${convId}/history`);
    if (!response.ok) throw new Error("Failed to load message history");
    
    const history = await response.json();
    chatMessagesContainer.innerHTML = '';
    
    if (history.length === 0) {
      chatMessagesContainer.innerHTML = `<div style="text-align:center; color:var(--text-secondary); padding:20px;">No messages in this chat.</div>`;
      return;
    }
    
    history.forEach(msg => {
      appendMessage(msg.content, msg.role);
      if (msg.role === 'assistant' && msg.sources && msg.sources.length > 0) {
        appendCitations(msg.sources);
      }
    });
    
  } catch (error) {
    console.error("Error loading chat history:", error);
    chatMessagesContainer.innerHTML = `<div style="color:#EF4444; text-align:center; padding:20px;">Failed to load conversation history.</div>`;
  }
}

async function deleteConversation(convId) {
  try {
    const response = await fetch(`${API_BASE}/conversation/${convId}`, {
      method: "DELETE"
    });
    if (!response.ok) throw new Error("Delete failed");
    
    if (activeConversationId === convId) {
      startNewChat();
    } else {
      await refreshConversationsList();
    }
  } catch (error) {
    console.error("Delete conversation error:", error);
  }
}

function toggleDocumentSelection(docId, isChecked) {
  if (isChecked) {
    if (!selectedDocIds.includes(docId)) {
      selectedDocIds.push(docId);
    }
    showPdf(docId);
  } else {
    selectedDocIds = selectedDocIds.filter(id => id !== docId);
    if (activePreviewDocId === docId) {
      if (selectedDocIds.length > 0) {
        showPdf(selectedDocIds[selectedDocIds.length - 1]);
      } else {
        hidePdf();
      }
    }
  }
  
  // Highlight card items in DOM
  document.querySelectorAll('.doc-card').forEach(card => {
    const id = card.getAttribute('data-id');
    const checkbox = card.querySelector('.doc-checkbox');
    if (selectedDocIds.includes(id)) {
      card.classList.add('active');
      if (checkbox) checkbox.checked = true;
    } else {
      card.classList.remove('active');
      if (checkbox) checkbox.checked = false;
    }
  });
  
  updateActiveWorkspaceHeader();
  updateInputAreaState();
  renderFaqChips();
}

function updateActiveWorkspaceHeader() {
  if (selectedDocIds.length === 0) {
    activeDocTitle.textContent = "No Document Context";
    activeDocMeta.textContent = "Selected: 0 files";
  } else if (selectedDocIds.length === 1) {
    const doc = documents.find(d => d.doc_id === selectedDocIds[0]);
    activeDocTitle.textContent = doc ? doc.filename : "1 Document Selected";
    activeDocMeta.textContent = doc ? `Pages: ${doc.total_pages}` : "Selected: 1 file";
  } else {
    activeDocTitle.textContent = "Multi-Document Context";
    activeDocMeta.textContent = `Selected: ${selectedDocIds.length} files`;
  }
}

function updateInputAreaState() {
  if (selectedDocIds.length > 0) {
    chatInputField.removeAttribute('disabled');
    sendButton.removeAttribute('disabled');
    chatInputField.placeholder = "Ask anything about selected documents...";
  } else {
    chatInputField.setAttribute('disabled', 'true');
    sendButton.setAttribute('disabled', 'true');
    chatInputField.placeholder = "Select one or more active context files to start chatting...";
  }
}

// --- RENDER FAQ CHIPS ---

function renderFaqChips() {
  suggestedQuestionsPanel.innerHTML = '';
  
  if (selectedDocIds.length === 0) {
    suggestedQuestionsPanel.style.display = 'none';
    return;
  }
  
  let allFaqs = [];
  selectedDocIds.forEach(id => {
    const doc = documents.find(d => d.doc_id === id);
    if (doc && doc.faqs_json) {
      try {
        const faqs = JSON.parse(doc.faqs_json);
        if (Array.isArray(faqs)) allFaqs = allFaqs.concat(faqs);
      } catch (e) {
        console.warn("Parse FAQs error:", e);
      }
    }
  });
  
  if (allFaqs.length === 0) {
    const firstDoc = documents.find(d => d.doc_id === selectedDocIds[0]);
    const category = firstDoc ? firstDoc.category : 'legal';
    const templates = {
      legal: ["Summarize key obligations", "What is the term limits?", "Explain liability sections"],
      corporate: ["Notice period parameters", "casual leaves allowances", "reimbursement caps"],
      academic: ["credits limit details", "placement rules", "attendance minimums"],
      research: ["Explain dataset proposed", "summary findings article", "limitations list"],
      insurance: ["surgical coverage details", "general exclusions list", "how to file claims"],
      technical: ["how to configure project", "required API arguments", "authentication pathways"]
    };
    allFaqs = templates[category] || templates['legal'];
  }
  
  const uniqueFaqs = [...new Set(allFaqs)].slice(0, 3);
  
  if (uniqueFaqs.length > 0) {
    suggestedQuestionsPanel.innerHTML = uniqueFaqs.map(q => 
      `<button class="suggested-chip" onclick="fillInput('${q.replace(/'/g, "\\'")}')">${q}</button>`
    ).join('');
    suggestedQuestionsPanel.style.display = 'flex';
  } else {
    suggestedQuestionsPanel.style.display = 'none';
  }
}

function fillInput(text) {
  chatInputField.value = text;
  chatInputField.focus();
}

// --- PDF PREVIEW ACTIONS ---

function showPdf(docId, pageNum = 1) {
  activePreviewDocId = docId;
  pdfFrame.src = `${API_BASE}/document/${docId}/pdf#page=${pageNum}`;
  pdfPlaceholder.style.display = 'none';
  pdfFrame.style.display = 'block';
}

function hidePdf() {
  activePreviewDocId = null;
  pdfFrame.src = "";
  pdfFrame.style.display = 'none';
  pdfPlaceholder.style.display = 'flex';
}

function jumpToCitation(docId, pageNum) {
  showPdf(docId, pageNum);
}

// --- SUBMIT QUESTION WORKFLOW ---

async function submitQuestion() {
  const question = chatInputField.value.trim();
  if (!question || selectedDocIds.length === 0) return;

  chatInputField.value = '';
  
  const emptyState = document.getElementById('empty-state');
  if (emptyState) emptyState.style.display = 'none';
  suggestedQuestionsPanel.style.display = 'none';

  appendMessage(question, 'user');
  const loadingId = appendLoadingBubble();
  
  try {
    const response = await fetch(`${API_BASE}/query`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ 
        document_ids: selectedDocIds, 
        question: question,
        conversation_id: activeConversationId
      })
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.detail || "Query failed");
    }

    const data = await response.json();
    removeBubble(loadingId);
    
    const isNewSession = !activeConversationId;
    activeConversationId = data.conversation_id;
    
    const confidenceData = {
      score: data.confidence_score,
      label: data.confidence_label
    };
    appendMessage(data.answer, 'assistant', confidenceData);
    
    if (data.sources && data.sources.length > 0) {
      appendCitations(data.sources);
    }
    
    if (isNewSession) {
      await refreshConversationsList();
    }
  } catch (error) {
    console.error("Query error:", error);
    removeBubble(loadingId);
    appendMessage(`Error answering: ${error.message}. Please try again.`, 'assistant');
  }
}

// --- MESSAGE RENDERERS ---

function appendMessage(text, sender, confidenceData = null) {
  const bubble = document.createElement('div');
  bubble.className = `message-bubble message-${sender}`;
  let formattedText = text.replace(/\n/g, '<br>');
  
  if (sender === 'assistant') {
    let confidenceHtml = '';
    if (confidenceData) {
      const badgeClass = confidenceData.score >= 75 ? 'confidence-high' : (confidenceData.score >= 50 ? 'confidence-medium' : 'confidence-low');
      confidenceHtml = `
        <div class="confidence-indicator ${badgeClass}">
          🛡️ ${confidenceData.label} (${confidenceData.score}%)
        </div>
      `;
    }
    bubble.innerHTML = `${confidenceHtml}<div>${formattedText}</div>`;
  } else {
    bubble.innerHTML = formattedText;
  }
  
  chatMessagesContainer.appendChild(bubble);
  scrollToBottom();
}

function appendLoadingBubble() {
  const id = 'loading_' + Date.now();
  const loadingBubble = document.createElement('div');
  loadingBubble.className = 'loading-bubble';
  loadingBubble.id = id;
  loadingBubble.innerHTML = `
    <div class="dot"></div>
    <div class="dot"></div>
    <div class="dot"></div>
  `;
  
  chatMessagesContainer.appendChild(loadingBubble);
  scrollToBottom();
  return id;
}

function removeBubble(id) {
  const el = document.getElementById(id);
  if (el) el.remove();
}

function appendCitations(sources) {
  const container = document.createElement('div');
  container.className = 'citation-container';
  
  const header = document.createElement('div');
  header.style.fontSize = '11px';
  header.style.textTransform = 'uppercase';
  header.style.letterSpacing = '0.05em';
  header.style.color = 'var(--color-gold)';
  header.style.fontWeight = '700';
  header.style.marginBottom = '4px';
  header.textContent = '📄 Citations (Click page to preview):';
  container.appendChild(header);

  const groups = {};
  sources.forEach(src => {
    const key = `${src.document_name}::${src.page}::${src.document_id}`;
    if (!groups[key]) groups[key] = [];
    groups[key].push(src);
  });

  Object.keys(groups).forEach(key => {
    const [docName, page, docId] = key.split('::');
    const card = document.createElement('div');
    card.className = 'citation-card';
    
    const excerptsHtml = groups[key].map(s => {
      const cleanSnippet = s.excerpt.replace(/\s+/g, ' ').trim();
      return `<div class="citation-text">"...${cleanSnippet}..."</div>`;
    }).join('<div style="margin: 8px 0; border-top: 1px solid rgba(255,255,255,0.04);"></div>');
    
    card.innerHTML = `
      <div class="citation-header">
        <span class="citation-link" onclick="jumpToCitation('${docId}', ${page})">
          ${docName} — Page ${page}
        </span>
      </div>
      ${excerptsHtml}
    `;
    container.appendChild(card);
  });

  chatMessagesContainer.appendChild(container);
  scrollToBottom();
}

function scrollToBottom() {
  chatMessagesContainer.scrollTop = chatMessagesContainer.scrollHeight;
}
