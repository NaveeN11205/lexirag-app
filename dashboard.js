// LexiRAG Dashboard Controller
const API_BASE = window.location.origin;

let documents = [];
let selectedDocIds = [];
let activeInspectionDocId = null;

// Category labels map
const categoryLabels = {
  legal: '⚖ Legal',
  corporate: '🏢 Corporate',
  academic: '🎓 Academic',
  research: '🔬 Research',
  insurance: '📋 Insurance',
  technical: '💻 Technical'
};

// DOM Elements
const dropZone = document.getElementById('drop-zone');
const fileInput = document.getElementById('file-input');
const libraryGridContainer = document.getElementById('library-grid-container');
const summaryInspectorCard = document.getElementById('summary-inspector-card');
const launchWorkspaceBtn = document.getElementById('launch-workspace-btn');
const selectionSummaryText = document.getElementById('selection-summary-text');

document.addEventListener('DOMContentLoaded', () => {
  initDashboard();
});

async function initDashboard() {
  setupUploadHandlers();
  await loadDocuments();
  
  // Launch Workspace redirection handler
  launchWorkspaceBtn.addEventListener('click', () => {
    if (selectedDocIds.length === 0) {
      alert("Please check at least one document checkbox in the library list to launch the workspace.");
      return;
    }
    // Redirect to chat app with selected document IDs as query parameter
    const idsParam = selectedDocIds.join(',');
    window.location.href = `app.html?docs=${idsParam}`;
  });
}

// Setup file upload event bindings
function setupUploadHandlers() {
  dropZone.addEventListener('click', () => fileInput.click());
  
  fileInput.addEventListener('change', (e) => {
    if (e.target.files.length > 0) {
      handleFileUpload(e.target.files[0]);
    }
  });

  ['dragenter', 'dragover'].forEach(eventName => {
    dropZone.addEventListener(eventName, (e) => {
      e.preventDefault();
      dropZone.classList.add('dragover');
    }, false);
  });

  ['dragleave', 'drop'].forEach(eventName => {
    dropZone.addEventListener(eventName, (e) => {
      e.preventDefault();
      dropZone.classList.remove('dragover');
    }, false);
  });

  dropZone.addEventListener('drop', (e) => {
    const dt = e.dataTransfer;
    const files = dt.files;
    if (files.length > 0) {
      handleFileUpload(files[0]);
    }
  });
}

// Fetch all documents from server
async function loadDocuments() {
  try {
    const response = await fetch(`${API_BASE}/documents`);
    if (!response.ok) throw new Error("Failed to load documents list.");
    documents = await response.json();
    renderLibraryGrid();
  } catch (error) {
    console.error("Load documents error:", error);
    libraryGridContainer.innerHTML = `
      <div style="grid-column: span 2; color: #EF4444; text-align: center; padding: 20px;">
        Failed to load library items. Please check server connection.
      </div>
    `;
  }
}

// Upload file
async function handleFileUpload(file) {
  if (file.type !== 'application/pdf') {
    alert("Only PDF documents are supported.");
    return;
  }

  const categorySelect = document.getElementById('doc-category-select');
  const selectedCategory = categorySelect ? categorySelect.value : 'legal';

  // Create temporary loading card
  const tempId = 'temp_' + Date.now();
  const tempDoc = {
    doc_id: tempId,
    filename: file.name,
    total_pages: '--',
    category: selectedCategory,
    status: 'processing',
    file_type: 'Unknown'
  };

  documents.unshift(tempDoc);
  renderLibraryGrid();

  const formData = new FormData();
  formData.append("file", file);

  try {
    const response = await fetch(`${API_BASE}/upload?category=${selectedCategory}`, {
      method: "POST",
      body: formData
    });

    if (!response.ok) {
      const errorData = await response.json();
      throw new Error(errorData.detail || "Upload failed");
    }

    const data = await response.json();
    
    // Replace temp item with indexed data
    const index = documents.findIndex(d => d.doc_id === tempId);
    if (index !== -1) {
      documents[index] = {
        doc_id: data.doc_id,
        filename: data.filename,
        total_pages: data.total_pages,
        category: data.category,
        status: 'indexed',
        file_type: data.file_type,
        summary_overview: data.summary_overview,
        summary_clauses: data.summary_clauses,
        summary_findings: data.summary_findings,
        faqs_json: data.faqs_json
      };
    }
    
    // Automatically check and load summaries
    await loadDocuments(); // Reload to fetch summaries generated in SQLite
    toggleSelection(data.doc_id, true);
    inspectDocument(data.doc_id);

  } catch (error) {
    console.error("Upload error:", error);
    alert(`Failed to ingest "${file.name}": ${error.message}`);
    documents = documents.filter(d => d.doc_id !== tempId);
    renderLibraryGrid();
  }
}

// Delete document
async function deleteDocument(event, docId) {
  event.stopPropagation();
  if (!confirm("Are you sure you want to delete this document from LexiRAG? This removes its metadata and vector indices.")) return;

  try {
    const response = await fetch(`${API_BASE}/document/${docId}`, {
      method: "DELETE"
    });
    if (!response.ok) throw new Error("Delete failed");
    
    // Remove from checks
    selectedDocIds = selectedDocIds.filter(id => id !== docId);
    updateSelectionUI();
    
    if (activeInspectionDocId === docId) {
      activeInspectionDocId = null;
      resetInspectorPanel();
    }
    
    await loadDocuments();
  } catch (error) {
    console.error("Delete document error:", error);
    alert("Error deleting document from server.");
  }
}

// Render grid layout
function renderLibraryGrid() {
  libraryGridContainer.innerHTML = '';
  
  if (documents.length === 0) {
    libraryGridContainer.innerHTML = `
      <div style="grid-column: span 2; text-align: center; color: var(--text-secondary); padding: 40px;">
        Your document library is empty. Drag a PDF into the box above to get started!
      </div>
    `;
    return;
  }

  documents.forEach(doc => {
    const isProcessing = doc.status === 'processing';
    const isChecked = selectedDocIds.includes(doc.doc_id);
    const catLabel = categoryLabels[doc.category] || 'Legal';
    
    const card = document.createElement('div');
    card.className = `lib-doc-card ${isChecked ? 'active' : ''}`;
    card.setAttribute('data-id', doc.doc_id);

    card.innerHTML = `
      <div class="lib-doc-header">
        <div class="lib-doc-title-row">
          ${!isProcessing ? `
            <input type="checkbox" class="lib-doc-checkbox" id="check-${doc.doc_id}" ${isChecked ? 'checked' : ''}>
          ` : `
            <span style="font-size: 13px; animation: pulse 1.5s infinite; margin-right: 4px;">⏳</span>
          `}
          <h4 style="cursor: pointer;" title="${doc.filename}">${doc.filename}</h4>
        </div>
        ${!isProcessing ? `
          <button class="doc-delete-btn" style="position:static; opacity:1; padding: 2px 6px;">✕</button>
        ` : ''}
      </div>
      
      <div class="lib-doc-meta">
        <span>Pages: ${doc.total_pages}</span>
        <span style="display: flex; gap: 4px; align-items: center;">
          <span style="background: rgba(201, 168, 76, 0.08); color: var(--color-gold); padding: 1px 6px; border-radius: 4px; font-weight: 700;">${catLabel}</span>
          <span class="status-badge ${doc.status}">${isProcessing ? 'Indexing...' : doc.file_type || 'Text PDF'}</span>
        </span>
      </div>

      ${!isProcessing ? `
        <button class="lib-doc-btn review-summary-btn">
          Review Summary & FAQs
        </button>
      ` : ''}
    `;

    if (!isProcessing) {
      const checkbox = card.querySelector('.lib-doc-checkbox');
      const title = card.querySelector('h4');
      const deleteBtn = card.querySelector('.doc-delete-btn');
      const reviewBtn = card.querySelector('.review-summary-btn');

      // Click title or checkbox to toggle checked selection
      const toggleAction = () => {
        checkbox.checked = !checkbox.checked;
        toggleSelection(doc.doc_id, checkbox.checked);
      };
      
      title.addEventListener('click', toggleAction);
      checkbox.addEventListener('change', () => toggleSelection(doc.doc_id, checkbox.checked));
      
      deleteBtn.addEventListener('click', (e) => deleteDocument(e, doc.doc_id));
      
      reviewBtn.addEventListener('click', () => inspectDocument(doc.doc_id));
    }

    libraryGridContainer.appendChild(card);
  });
  
  // Enforce button and selection header sync on render
  updateSelectionUI();
}

// Toggle Selection
function toggleSelection(docId, isChecked) {
  if (isChecked) {
    if (!selectedDocIds.includes(docId)) {
      selectedDocIds.push(docId);
    }
  } else {
    selectedDocIds = selectedDocIds.filter(id => id !== docId);
  }
  updateSelectionUI();
}

function updateSelectionUI() {
  // Update sidebar active status classes
  document.querySelectorAll('.lib-doc-card').forEach(card => {
    const id = card.getAttribute('data-id');
    const checkbox = card.querySelector('.lib-doc-checkbox');
    if (selectedDocIds.includes(id)) {
      card.classList.add('active');
      if (checkbox) checkbox.checked = true;
    } else {
      card.classList.remove('active');
      if (checkbox) checkbox.checked = false;
    }
  });

  launchWorkspaceBtn.textContent = `Launch Chat Workspace (${selectedDocIds.length} Selected) →`;
  selectionSummaryText.textContent = `${selectedDocIds.length} files selected`;
  
  if (selectedDocIds.length > 0) {
    launchWorkspaceBtn.removeAttribute('disabled');
    launchWorkspaceBtn.style.opacity = '1';
  } else {
    launchWorkspaceBtn.setAttribute('disabled', 'true');
    launchWorkspaceBtn.style.opacity = '0.5';
  }
}

// Inspect Document Details
function inspectDocument(docId) {
  const doc = documents.find(d => d.doc_id === docId);
  if (!doc || doc.status === 'processing') return;

  activeInspectionDocId = docId;
  
  // Highlight currently inspected document card
  document.querySelectorAll('.review-summary-btn').forEach(btn => {
    btn.style.borderColor = 'var(--border-color)';
    btn.style.color = 'var(--color-gold)';
    btn.style.background = 'transparent';
  });
  
  const card = document.querySelector(`.lib-doc-card[data-id="${docId}"]`);
  if (card) {
    const btn = card.querySelector('.review-summary-btn');
    if (btn) {
      btn.style.borderColor = 'var(--color-gold)';
      btn.style.color = 'var(--bg-base)';
      btn.style.background = 'var(--color-gold)';
    }
  }

  // Populate inspection panel content
  const overview = doc.summary_overview || "Overview summary is being generated by Gemini AI. Please wait...";
  const keyClauses = doc.summary_clauses || "• Key clauses list is currently unavailable.";
  const findings = doc.summary_findings || "• Findings details list is currently unavailable.";
  
  let faqsListHtml = "<li>No FAQ items generated.</li>";
  if (doc.faqs_json) {
    try {
      const faqs = JSON.parse(doc.faqs_json);
      if (Array.isArray(faqs) && faqs.length > 0) {
        faqsListHtml = faqs.map(q => 
          `<li style="margin-bottom: 8px; font-size:12px; color: var(--text-secondary); border-left: 2px solid var(--color-gold); padding-left: 10px;">❓ ${q}</li>`
        ).join('');
      }
    } catch (e) {
      console.error("Error parsing FAQs", e);
    }
  }

  summaryInspectorCard.innerHTML = `
    <!-- Inspector Header -->
    <div style="border-bottom: 1px solid var(--border-color); padding-bottom: 12px; display: flex; justify-content: space-between; align-items: center;">
      <h3 style="font-size: 16px; color: var(--color-gold); font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 75%;" title="${doc.filename}">${doc.filename}</h3>
      <span style="font-size: 10px; background: rgba(255,255,255,0.06); padding: 2px 8px; border-radius: 4px;">${categoryLabels[doc.category] || 'Legal'}</span>
    </div>
    
    <!-- Scrollable content -->
    <div style="flex-grow: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 20px; padding-right: 4px;">
      
      <!-- Overview Card -->
      <div>
        <h4 style="font-size: 12px; text-transform: uppercase; color: var(--color-gold); letter-spacing: 0.05em; margin-bottom: 6px;">Overview Summary</h4>
        <p style="font-size: 13px; line-height: 1.6; color: var(--text-secondary);">${overview.replace(/\n/g, '<br>')}</p>
      </div>

      <!-- Key Clauses -->
      <div>
        <h4 style="font-size: 12px; text-transform: uppercase; color: var(--color-gold); letter-spacing: 0.05em; margin-bottom: 8px;">Key Clauses & Policies</h4>
        <ul style="list-style-type: disc; padding-left: 16px; font-size: 12px; color: var(--text-secondary); line-height: 1.5;">
          ${keyClauses.replace(/\n/g, '').replace(/•/g, '</li><li>').replace(/^<\/li>/, '')}</li>
        </ul>
      </div>

      <!-- Findings -->
      <div>
        <h4 style="font-size: 12px; text-transform: uppercase; color: var(--color-gold); letter-spacing: 0.05em; margin-bottom: 8px;">Compliance & Findings</h4>
        <ul style="list-style-type: disc; padding-left: 16px; font-size: 12px; color: var(--text-secondary); line-height: 1.5;">
          ${findings.replace(/\n/g, '').replace(/•/g, '</li><li>').replace(/^<\/li>/, '')}</li>
        </ul>
      </div>

      <!-- Suggested FAQs -->
      <div>
        <h4 style="font-size: 12px; text-transform: uppercase; color: var(--color-gold); letter-spacing: 0.05em; margin-bottom: 8px;">Suggested Questions</h4>
        <ul style="list-style-type: none; padding-left: 0; display:flex; flex-direction:column; gap: 8px;">
          ${faqsListHtml}
        </ul>
      </div>

    </div>

    <!-- Inspector Footer Action -->
    <div style="border-top: 1px solid var(--border-color); padding-top: 12px;">
      <button class="btn btn-primary" style="width: 100%; font-size: 13px; padding: 10px;" onclick="directChatFromInspector('${doc.doc_id}')">
        Open Workspace and Chat with this File →
      </button>
    </div>
  `;
}

function directChatFromInspector(docId) {
  // Ensure document is checked
  if (!selectedDocIds.includes(docId)) {
    selectedDocIds.push(docId);
  }
  // Redirect
  window.location.href = `app.html?docs=${selectedDocIds.join(',')}`;
}

function resetInspectorPanel() {
  summaryInspectorCard.innerHTML = `
    <div style="display: flex; flex-direction: column; justify-content: center; align-items: center; height: 100%; text-align: center; color: var(--text-secondary); padding: 24px; gap: 16px;">
      <div style="font-size: 48px; color: var(--color-gold);">📊</div>
      <h3 style="font-size: 16px; font-weight: 700; color: var(--text-primary);">Document Inspector</h3>
      <p style="font-size: 13px; max-width: 280px; line-height: 1.6;">Click "Review Summary" on any document card to view its AI overview analysis and suggested FAQs here.</p>
    </div>
  `;
}
