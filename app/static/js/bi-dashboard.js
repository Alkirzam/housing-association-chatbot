let categoryChart = null;
let trendChart = null;
let resolutionChart = null;
let biDashboardInitialized = false;
let biRefreshInterval = null;

function loadBIDashboard() {
  if (biRefreshInterval) {
    clearInterval(biRefreshInterval);
    biRefreshInterval = null;
  }
  if (!window.Chart) {
    loadChartJs().then(initDashboard).catch(() => showDashboardError('Failed to load charting library'));
  } else {
    initDashboard();
  }
  biDashboardInitialized = true;
}

function initDashboard() {
  destroyExistingCharts();
  loadMetrics();
  loadIssuesByCategory();
  loadIssueTrends();
  loadResolutionTimes();
  biRefreshInterval = setInterval(() => {
    destroyExistingCharts();
    loadMetrics();
    loadIssuesByCategory();
    loadIssueTrends();
    loadResolutionTimes();
  }, 300000);
}

function destroyExistingCharts() {
  if (categoryChart) { categoryChart.destroy(); categoryChart = null; }
  if (trendChart) { trendChart.destroy(); trendChart = null; }
  if (resolutionChart) { resolutionChart.destroy(); resolutionChart = null; }
}

function loadChartJs() {
  return new Promise((resolve, reject) => {
    const script = document.createElement('script');
    script.src = 'https://cdn.jsdelivr.net/npm/chart.js';
    script.onload = resolve;
    script.onerror = reject;
    document.head.appendChild(script);
  });
}

function showDashboardError(message) {
  const container = document.getElementById('bi-dashboard');
  if (!container) return;
  container.innerHTML = `
    <div class="dashboard-error">
      <h3>Dashboard Error</h3>
      <p>${message}</p>
      <button onclick="loadBIDashboard()">Retry</button>
    </div>
  `;
}

async function loadMetrics() {
  try {
    const container = document.getElementById('metrics-container');
    if (!container) return;
    container.innerHTML = '<div class="loading">Loading metrics...</div>';
    const res = await fetch('/bi/metrics');
    if (!res.ok) throw new Error(`Failed to fetch metrics`);
    const data = await res.json();
    container.innerHTML = `
      <div class="metric"><span class="metric-value" id="total-issues">${data.totalIssues || 0}</span><span class="metric-label">Total Issues</span></div>
      <div class="metric"><span class="metric-value" id="resolved-issues">${data.resolvedIssues || 0}</span><span class="metric-label">Resolved</span></div>
      <div class="metric"><span class="metric-value" id="avg-resolution-time">${data.averageResolutionTime || 0}</span><span class="metric-label">Avg. Resolution (days)</span></div>
      <div class="metric"><span class="metric-value" id="active-users">${data.activeUsers || 0}</span><span class="metric-label">Active Tenants</span></div>
    `;
  } catch (e) {
    document.getElementById('metrics-container').innerHTML = `<div class="error-message">Failed to load metrics data</div>`;
  }
}

async function loadIssuesByCategory() {
  try {
    const container = document.getElementById('category-chart');
    if (!container) return;
    container.innerHTML = '<div class="loading">Loading category data...</div>';

    const res = await fetch('/bi/issues-by-category');
    if (!res.ok) throw new Error('Failed');
    const data = await res.json();
    if (!Array.isArray(data)) throw new Error('Bad data');

    container.innerHTML = '';
    const canvas = document.createElement('canvas');
    container.appendChild(canvas);

    const colors = ['#4285F4', '#34A853', '#FBBC05', '#EA4335', '#8E24AA', '#00ACC1', '#FB8C00', '#607D8B'];
    const total = data.reduce((s, x) => s + x.value, 0);

    categoryChart = new Chart(canvas.getContext('2d'), {
      type: 'pie',
      data: {
        labels: data.map(i => i.category),
        datasets: [{ data: data.map(i => i.value), backgroundColor: colors.slice(0, data.length), borderWidth: 1 }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { position: 'right', labels: { boxWidth: 12, padding: 10 } },
          tooltip: { callbacks: { label: ctx => `${ctx.label}: ${ctx.raw} (${((ctx.raw / total) * 100).toFixed(1)}%)` } }
        }
      }
    });
  } catch (e) {
    document.getElementById('category-chart').innerHTML = '<div class="error-message">Failed to load category data</div>';
  }
}

async function loadIssueTrends() {
  try {
    const container = document.getElementById('trend-chart');
    if (!container) return;
    container.innerHTML = '<div class="loading">Loading trend data...</div>';

    const res = await fetch('/bi/issues-trend');
    if (!res.ok) throw new Error('Failed');
    const data = await res.json();
    if (!Array.isArray(data)) throw new Error('Bad data');

    container.innerHTML = '';
    const canvas = document.createElement('canvas');
    container.appendChild(canvas);

    const formatMonth = (m) => {
      const [y, mm] = m.split('-');
      const d = new Date(y, mm - 1);
      return d.toLocaleDateString('default', { month: 'short', year: 'numeric' });
    };

    trendChart = new Chart(canvas.getContext('2d'), {
      type: 'line',
      data: {
        labels: data.map(i => formatMonth(i.month)),
        datasets: [
          { label: 'Total Issues', data: data.map(i => i.issues), borderColor: '#4285F4', backgroundColor: 'rgba(66,133,244,0.1)', borderWidth: 2, fill: true, tension: 0.2 },
          { label: 'Resolved Issues', data: data.map(i => i.resolved), borderColor: '#34A853', backgroundColor: 'rgba(52,168,83,0.1)', borderWidth: 2, fill: true, tension: 0.2 }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: 'top' }, tooltip: { mode: 'index', intersect: false } },
        scales: { y: { beginAtZero: true, ticks: { precision: 0 } } }
      }
    });
  } catch (e) {
    document.getElementById('trend-chart').innerHTML = '<div class="error-message">Failed to load trend data</div>';
  }
}

async function loadResolutionTimes() {
  try {
    const container = document.getElementById('resolution-chart');
    if (!container) return;
    container.innerHTML = '<div class="loading">Loading resolution data...</div>';

    const res = await fetch('/bi/resolution-times');
    if (!res.ok) throw new Error('Failed');
    const data = await res.json();
    if (!Array.isArray(data) || data.length === 0) throw new Error('No data');

    const processed = data.map(i => ({ category: i.category || 'Unknown', time: parseFloat(i.time) || 0 }));
    const maxValue = Math.max(...processed.map(i => i.time));

    container.innerHTML = '';
    const canvas = document.createElement('canvas');
    container.appendChild(canvas);

    resolutionChart = new Chart(canvas.getContext('2d'), {
      type: 'bar',
      data: {
        labels: processed.map(i => i.category),
        datasets: [{ label: 'Days to Resolve', data: processed.map(i => i.time), backgroundColor: ['#4285F4','#34A853','#FBBC05','#EA4335','#8E24AA'], borderWidth: 1 }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        indexAxis: 'y',
        plugins: { legend: { display: false }, tooltip: { callbacks: { label: ctx => `${(ctx.raw || 0).toFixed(1)} days` } } },
        scales: { x: { beginAtZero: true, title: { display: true, text: 'Average Days to Resolution' }, suggestedMin: 0, suggestedMax: maxValue > 0 ? maxValue * 1.2 : 10 } }
      }
    });
  } catch (e) {
    document.getElementById('resolution-chart').innerHTML = '<div class="error-message">Failed to load resolution time data</div>';
  }
}

function cleanupBIDashboard() {
  if (biRefreshInterval) {
    clearInterval(biRefreshInterval);
    biRefreshInterval = null;
  }
  destroyExistingCharts();
  biDashboardInitialized = false;
}

document.addEventListener('DOMContentLoaded', function () {
  const section = document.getElementById('bi-dashboard');
  if (section && section.style.display !== 'none') loadBIDashboard();

  const tab = document.querySelector('[data-section="bi-dashboard"]');
  if (tab) {
    tab.addEventListener('click', function () {
      if (!biDashboardInitialized) loadBIDashboard();
    });
  }

  const nonBiTabs = document.querySelectorAll('[data-section]:not([data-section="bi-dashboard"])');
  nonBiTabs.forEach(t => t.addEventListener('click', cleanupBIDashboard));
});

document.addEventListener('visibilitychange', function () {
  if (document.visibilityState === 'hidden') {
    if (biRefreshInterval) {
      clearInterval(biRefreshInterval);
      biRefreshInterval = null;
    }
  } else if (document.visibilityState === 'visible') {
    const section = document.getElementById('bi-dashboard');
    if (section && section.style.display !== 'none' && biDashboardInitialized) {
      destroyExistingCharts();
      loadMetrics();
      loadIssuesByCategory();
      loadIssueTrends();
      loadResolutionTimes();
      biRefreshInterval = setInterval(() => {
        destroyExistingCharts();
        loadMetrics();
        loadIssuesByCategory();
        loadIssueTrends();
        loadResolutionTimes();
      }, 300000);
    }
  }
});
