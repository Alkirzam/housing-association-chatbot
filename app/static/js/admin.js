// Global variables
let currentQuestions = [];
let issueStatusFilters = null;

document.addEventListener('DOMContentLoaded', () => {
  initializeAdminDashboard();
  setupAutoRefresh();
  setupEventListeners();
});

function initializeAdminDashboard() {
  fetchIssues();
  setupNavigation();

  if (document.getElementById('knowledge-base')) {
    loadKnowledgeBaseEditor();
  }
  if (document.getElementById('unanswered-questions-list')) {
    loadUnansweredQuestions();
  }
  const today = new Date().toISOString().split('T')[0];
  document.querySelectorAll('input[type="date"]').forEach(input => {
    input.min = today;
  });
}

function setupNavigation() {
  const navLinks = document.querySelectorAll('[data-section]');
  navLinks.forEach(link => {
    link.addEventListener('click', function () {
      const sectionId = this.getAttribute('data-section');
      navigateToSection(sectionId);
      document.querySelectorAll('.nav-tab').forEach(tab => tab.classList.remove('active'));
      this.classList.add('active');
    });
  });
}

function setupAutoRefresh() {
  setInterval(() => {
    if (document.getElementById('reported-issues').style.display !== 'none') {
      fetchIssues(issueStatusFilters);
    }
  }, 30000);
}

function setupEventListeners() {
  document.querySelectorAll('.close').forEach(button => {
    button.addEventListener('click', function () {
      const modal = this.closest('.modal');
      if (!modal) return;
      if (modal.id === 'schedule-modal') {
        closeScheduleModal();
      } else {
        modal.style.display = 'none';
      }
    });
  });

  const scheduleForm = document.getElementById('schedule-form');
  if (scheduleForm) {
    scheduleForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const modal = document.getElementById('schedule-modal');
      const issueId = modal ? modal.dataset.issueId : null;
      const date = document.getElementById('visit-date').value;
      const time = document.getElementById('visit-time').value;
      await scheduleVisit(issueId, date, time);
    });
  }

  const filterButtons = document.querySelectorAll('.issue-filter');
  filterButtons.forEach(button => {
    button.addEventListener('click', function () {
      const status = this.dataset.filter;
      issueStatusFilters = status === 'all' ? null : status;
      filterButtons.forEach(btn => btn.classList.remove('active'));
      this.classList.add('active');
      fetchIssues(issueStatusFilters);
    });
  });

  const addQuestionButton = document.getElementById('add-question');
  if (addQuestionButton) {
    addQuestionButton.addEventListener('click', addNewQuestion);
  }

  const refreshQuestionsButton = document.getElementById('refresh-questions');
  if (refreshQuestionsButton) {
    refreshQuestionsButton.addEventListener('click', loadUnansweredQuestions);
  }
}

function navigateToSection(sectionId) {
  document.querySelectorAll('.section').forEach(section => section.style.display = 'none');
  const active = document.getElementById(sectionId);
  if (active) active.style.display = 'block';

  switch (sectionId) {
    case 'reported-issues':
      fetchIssues(issueStatusFilters);
      break;
    case 'bi-dashboard':
      if (typeof loadBIDashboard === 'function') {
        loadBIDashboard();
      }
      break;
    case 'knowledge-base':
      loadKnowledgeBaseEditor();
      break;
    case 'unanswered-questions':
      loadUnansweredQuestions();
      break;
  }
}

// ---------- Issues ----------
async function fetchIssues(statusFilter = null) {
  try {
    const issuesList = document.getElementById('issues-list');
    if (!issuesList) return;
    issuesList.innerHTML = '<div class="loading">Loading issues...</div>';

    const res = await fetch('/api/get_all_issues');
    const data = await res.json();

    if (data.success) {
      let filtered = data.issues;
      if (statusFilter) filtered = filtered.filter(i => i.status === statusFilter);

      const count = document.getElementById('issue-count');
      if (count) count.textContent = `${filtered.length} issues`;

      renderIssues(filtered);
    } else {
      issuesList.innerHTML = '<p class="error-message">Failed to load issues. Please try again later.</p>';
    }
  } catch (e) {
    console.error('Error fetching issues:', e);
    document.getElementById('issues-list').innerHTML = '<p class="error-message">Error loading issues. Please refresh the page.</p>';
  }
}

function renderIssues(issues) {
  const issuesList = document.getElementById('issues-list');
  if (!issuesList) return;

  if (!issues || issues.length === 0) {
    issuesList.innerHTML = '<p class="no-issues">No issues match the current filter.</p>';
    return;
  }

  issuesList.innerHTML = issues.map(issue => {
    let imageHTML = "<p>No images uploaded</p>";
    if (issue.photos && issue.photos !== "No images uploaded") {
      const imagePaths = issue.photos.split(',').map(p => p.trim()).filter(Boolean);
      if (imagePaths.length) {
        imageHTML = imagePaths.map(photo => `
          <a href="${photo}" target="_blank">
            <img src="${photo}" alt="Issue Photo" width="150" onerror="this.src='/static/images/default-image.png';">
          </a>
        `).join('');
      }
    }

    const visitHTML = (issue.visit_date && issue.visit_time) ? `
      <div class="visit-info">
        <h4>Scheduled Visit</h4>
        <p><strong>Date:</strong> ${issue.visit_date}</p>
        <p><strong>Time:</strong> ${issue.visit_time}</p>
        <button onclick="openScheduleModal(${issue.id}, true)" class="reschedule-btn">Reschedule Visit</button>
      </div>
    ` : '';

    const statusClass = issue.status.toLowerCase().replace(/\s+/g, '-');

    return `
      <div class="issue-card">
        <div class="issue-header">
          <h3>Issue #${issue.id}</h3>
          <span class="status ${statusClass}">${issue.status}</span>
        </div>
        <div class="issue-content">
          <p><strong>Tenancy:</strong> ${issue.tenancy_number}</p>
          <p><strong>Description:</strong> ${issue.description}</p>
          <p><strong>Reported:</strong> ${new Date(issue.report_date).toLocaleString()}</p>
          ${visitHTML}
          <div class="issue-images">${imageHTML}</div>
          <div class="issue-actions">
            ${issue.status !== 'In Progress' ? `<button onclick="updateIssueStatus(${issue.id}, 'In Progress')">Mark In Progress</button>` : ''}
            ${issue.status !== 'Resolved' ? `<button onclick="updateIssueStatus(${issue.id}, 'Resolved')">Mark Resolved</button>` : ''}
            ${issue.status !== 'New' ? `<button onclick="updateIssueStatus(${issue.id}, 'New')">Mark as New</button>` : ''}
          </div>
          ${!issue.visit_date ? `
            <div class="scheduling-section">
              <h4>Schedule Visit</h4>
              <form onsubmit="scheduleVisit(${issue.id}, event)" class="schedule-form">
                <input type="date" name="visit_date" required min="${new Date().toISOString().split('T')[0]}">
                <input type="time" name="visit_time" required>
                <button type="submit">Schedule Visit</button>
              </form>
            </div>
          ` : ''}
        </div>
      </div>
    `;
  }).join('');
}

async function updateIssueStatus(issueId, status) {
  try {
    const res = await fetch('/api/update_issue_status', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ issue_id: issueId, status })
    });
    const data = await res.json();
    if (data.success) {
      showToast('Status updated successfully', 'success');
      fetchIssues(issueStatusFilters);
    } else {
      showToast(`Failed to update status: ${data.message}`, 'error');
    }
  } catch (e) {
    console.error('Error updating status:', e);
    showToast('Error updating status. Please try again.', 'error');
  }
}

function openScheduleModal(issueId, isReschedule = false) {
  const modal = document.getElementById('schedule-modal');
  if (!modal) return;
  modal.style.display = 'flex';
  modal.dataset.issueId = issueId;
  modal.dataset.isReschedule = isReschedule;
  const title = modal.querySelector('h2');
  if (title) title.textContent = isReschedule ? 'Reschedule Maintenance Visit' : 'Schedule Maintenance Visit';
  const dateInput = document.getElementById('visit-date');
  if (dateInput) dateInput.min = new Date().toISOString().split('T')[0];
}

function closeScheduleModal() {
  const modal = document.getElementById('schedule-modal');
  if (modal) {
    modal.style.display = 'none';
    const form = document.getElementById('schedule-form');
    if (form) form.reset();
  }
}

async function scheduleVisit(issueId, eventOrDate, timeValue) {
  let visit_date, visit_time, is_reschedule = false;

  if (eventOrDate instanceof Event) {
    eventOrDate.preventDefault();
    const form = eventOrDate.target;
    visit_date = form.visit_date.value;
    visit_time = form.visit_time.value;
  } else {
    visit_date = eventOrDate;
    visit_time = timeValue;
    const modal = document.getElementById('schedule-modal');
    is_reschedule = modal?.dataset.isReschedule === 'true';
  }

  try {
    const res = await fetch('/api/schedule_visit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ issue_id: issueId, visit_date, visit_time, is_reschedule })
    });
    const data = await res.json();
    if (data.success) {
      showToast(is_reschedule ? 'Visit rescheduled successfully' : 'Visit scheduled successfully', 'success');
      fetchIssues(issueStatusFilters);
      closeScheduleModal();
    } else {
      showToast(data.message || 'Failed to schedule visit', 'error');
    }
  } catch (e) {
    console.error('Error scheduling visit:', e);
    showToast('Error scheduling visit', 'error');
  }
}

// ---------- Knowledge Base ----------
async function loadKnowledgeBaseEditor() {
  try {
    const container = document.getElementById('knowledge-base-editor');
    if (!container) return;
    container.innerHTML = '<div class="loading">Loading editor...</div>';

    const res = await fetch('/admin/knowledge-base');
    if (!res.ok) throw new Error('Failed to load editor');
    const html = await res.text();
    container.innerHTML = html;

    const form = document.querySelector('#knowledge-base form');
    if (form) {
      form.onsubmit = async (e) => {
        e.preventDefault();
        const submitBtn = form.querySelector('button[type="submit"]');
        submitBtn.disabled = true;
        submitBtn.textContent = 'Saving...';
        try {
          const response = await fetch('/admin/knowledge-base', { method: 'POST', body: new FormData(form) });
          const result = await response.json();
          if (result.success) showToast('Knowledge base updated successfully', 'success');
          else showToast(`Error: ${result.message}`, 'error');
        } catch (err) {
          showToast('Network error - changes not saved', 'error');
        } finally {
          submitBtn.disabled = false;
          submitBtn.textContent = 'Save Changes';
        }
      };
    }
  } catch (e) {
    console.error('Editor load error:', e);
    document.getElementById('knowledge-base-editor').innerHTML = `
      <div class="error">
        <p>⚠️ Failed to load editor</p>
        <button onclick="loadKnowledgeBaseEditor()">Retry</button>
      </div>
    `;
  }
}

// ---------- Unanswered Questions ----------
async function loadUnansweredQuestions() {
  const container = document.getElementById('unanswered-questions-list');
  if (!container) return;
  container.innerHTML = '<div class="loading">Loading questions...</div>';

  try {
    const response = await fetch('/admin/api/unanswered_questions');
    if (!response.ok) throw new Error('Server error');
    const questions = await response.json();

    if (!questions || questions.length === 0) {
      container.innerHTML = '<p class="no-questions">No unanswered questions found!</p>';
      return;
    }

    const list = document.createElement('div');
    list.className = 'questions-list';

    questions.forEach(question => {
      const item = document.createElement('div');
      item.className = 'question-item';
      const text = document.createElement('p');
      text.textContent = question;
      item.appendChild(text);
      const btns = document.createElement('div');
      btns.className = 'question-actions';

      const del = document.createElement('button');
      del.className = 'delete-btn';
      del.textContent = 'Delete';
      del.onclick = () => deleteQuestion(question);

      const add = document.createElement('button');
      add.className = 'add-kb-btn';
      add.textContent = 'Add to Knowledge Base';
      add.onclick = () => addToKnowledgeBase(question);

      btns.appendChild(del);
      btns.appendChild(add);
      item.appendChild(btns);
      list.appendChild(item);
    });

    container.innerHTML = '';
    container.appendChild(list);
  } catch (e) {
    console.error('Error loading questions:', e);
    container.innerHTML = `
      <div class="error-message">
        Error loading questions: ${e.message}
        <button onclick="loadUnansweredQuestions()" class="retry-btn">Try Again</button>
      </div>
    `;
  }
}

async function deleteQuestion(question) {
  try {
    const response = await fetch(`/admin/api/unanswered_questions?question=${encodeURIComponent(question)}`, { method: 'DELETE' });
    if (!response.ok) throw new Error('Delete failed');
    const result = await response.json();
    if (result.success) {
      showToast('Question deleted successfully', 'success');
      loadUnansweredQuestions();
    } else {
      throw new Error(result.error || 'Unknown error');
    }
  } catch (e) {
    console.error('Error deleting question:', e);
    showToast(`Error: ${e.message}`, 'error');
  }
}

function addToKnowledgeBase(question) {
  navigateToSection('knowledge-base');
  document.querySelectorAll('.nav-tab').forEach(tab => {
    tab.classList.remove('active');
    if (tab.getAttribute('data-section') === 'knowledge-base') tab.classList.add('active');
  });

  setTimeout(() => {
    const kbTextarea = document.querySelector('#kb-content');
    if (kbTextarea) {
      const current = kbTextarea.value;
      const newContent = current + (current.endsWith('\n\n') ? '' : '\n\n') + `Q: ${question}\nA: [Answer to be provided]\n`;
      kbTextarea.value = newContent;
      kbTextarea.scrollTop = kbTextarea.scrollHeight;
      kbTextarea.classList.add('highlight');
      setTimeout(() => kbTextarea.classList.remove('highlight'), 1000);
      showToast('Question added to Knowledge Base editor', 'success');
    } else {
      showToast('Knowledge Base editor not found', 'error');
    }
  }, 500);
}

function addNewQuestion() {
  showToast('Add new question functionality not implemented', 'info');
}

// ---------- Utils ----------
function showToast(message, type = 'info') {
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  toast.textContent = message;
  document.body.appendChild(toast);
  setTimeout(() => {
    toast.classList.add('fade-out');
    setTimeout(() => toast.remove(), 300);
  }, 3000);
}
