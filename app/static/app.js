const STORAGE_KEY = "finance_dashboard_session";
const RECORD_TYPES = ["INCOME", "EXPENSE"];
const RECORD_CATEGORIES = [
  "Enterprise Sales",
  "Consulting",
  "Partnership Revenue",
  "Payroll",
  "Infrastructure",
  "Marketing",
  "Operations",
  "Travel",
  "Software",
  "Utilities",
  "Compliance",
  "Insurance",
];

const state = {
  accessToken: null,
  refreshToken: null,
  currentUser: null,
  dashboard: null,
  monthlyData: [],
  users: [],
  usersMeta: {
    total: 0,
    page: 1,
    limit: 10,
    pages: 0,
    has_next: false,
    has_prev: false,
  },
  records: [],
  recordsMeta: {
    total: 0,
    page: 1,
    limit: 20,
    pages: 0,
    has_next: false,
    has_prev: false,
  },
  recordFilters: {
    type: "",
    category: "",
    description: "",
    dateFrom: "",
    dateTo: "",
    amountMin: "",
    amountMax: "",
  },
  activeRoute: "dashboard",
  resetTargetUser: null,
  editingRecord: null,
};

const authView = document.getElementById("authView");
const passwordView = document.getElementById("passwordView");
const appView = document.getElementById("appView");
const navBar = document.getElementById("navBar");
const toastStack = document.getElementById("toastStack");
const userModal = document.getElementById("userModal");
const recordModal = document.getElementById("recordModal");
const createUserPane = document.getElementById("createUserPane");
const resetPasswordPane = document.getElementById("resetPasswordPane");
const dashboardPage = document.getElementById("dashboardPage");
const usersPage = document.getElementById("usersPage");
const recordsPage = document.getElementById("recordsPage");

document.getElementById("loginForm").addEventListener("submit", onLogin);
document
  .getElementById("changePasswordForm")
  .addEventListener("submit", onChangePassword);
document.getElementById("logoutButton").addEventListener("click", logout);
document.getElementById("closeModalButton").addEventListener("click", closeUserModal);
document
  .getElementById("closeRecordModalButton")
  .addEventListener("click", closeRecordModal);
document.getElementById("createUserForm").addEventListener("submit", onCreateUser);
document
  .getElementById("resetPasswordForm")
  .addEventListener("submit", onResetPassword);
document.getElementById("recordForm").addEventListener("submit", onSaveRecord);
document
  .getElementById("regeneratePasswordButton")
  .addEventListener("click", () => {
    document.getElementById("newUserPassword").value = generatePassword();
  });
document
  .getElementById("regenerateResetPasswordButton")
  .addEventListener("click", () => {
    document.getElementById("resetPasswordInput").value = generatePassword();
  });
document
  .getElementById("copyResetPasswordButton")
  .addEventListener("click", async () => {
    const value = document.getElementById("resetResultPassword").textContent;
    if (!value) {
      return;
    }
    try {
      await navigator.clipboard.writeText(value);
      showToast("Temporary password copied.", "success");
    } catch {
      showToast("Copy failed. Please copy the password manually.", "warning");
    }
  });

window.addEventListener("hashchange", handleRouteChange);
window.addEventListener("resize", () => {
  if (state.monthlyData?.length) {
    drawMonthlyChart(state.monthlyData);
  }
});

bootstrap();

async function bootstrap() {
  hydrateSession();
  if (!state.accessToken) {
    showAuthView();
    return;
  }

  try {
    const user = await api("/api/v1/auth/me");
    state.currentUser = user;
    saveSession();
    if (requiresPasswordChange(user)) {
      showPasswordView();
      return;
    }
    showAppView();
    await loadInitialData();
  } catch (error) {
    clearSession();
    showAuthView();
    showToast(getErrorMessage(error), "warning");
  }
}

function hydrateSession() {
  const raw = window.localStorage.getItem(STORAGE_KEY);
  if (!raw) {
    return;
  }

  try {
    const parsed = JSON.parse(raw);
    state.accessToken = parsed.accessToken || null;
    state.refreshToken = parsed.refreshToken || null;
    state.currentUser = parsed.currentUser || null;
  } catch {
    window.localStorage.removeItem(STORAGE_KEY);
  }
}

function saveSession() {
  window.localStorage.setItem(
    STORAGE_KEY,
    JSON.stringify({
      accessToken: state.accessToken,
      refreshToken: state.refreshToken,
      currentUser: state.currentUser,
    }),
  );
}

function clearSession() {
  state.accessToken = null;
  state.refreshToken = null;
  state.currentUser = null;
  state.dashboard = null;
  state.users = [];
  state.records = [];
  state.recordsMeta = {
    total: 0,
    page: 1,
    limit: 20,
    pages: 0,
    has_next: false,
    has_prev: false,
  };
  state.recordFilters = {
    type: "",
    category: "",
    description: "",
    dateFrom: "",
    dateTo: "",
    amountMin: "",
    amountMax: "",
  };
  state.resetTargetUser = null;
  state.editingRecord = null;
  window.localStorage.removeItem(STORAGE_KEY);
}

function requiresPasswordChange(user) {
  return Boolean(
    user &&
      user.must_change_password &&
      (user.role === "ANALYST" || user.role === "VIEWER"),
  );
}

async function onLogin(event) {
  event.preventDefault();
  const button = document.getElementById("loginButton");
  button.disabled = true;

  try {
    const payload = await api(
      "/api/v1/auth/login",
      {
        method: "POST",
        body: JSON.stringify({
          email: document.getElementById("loginEmail").value,
          password: document.getElementById("loginPassword").value,
        }),
      },
      false,
    );

    state.accessToken = payload.access_token;
    state.refreshToken = payload.refresh_token;
    state.currentUser = payload.user;
    saveSession();

    if (requiresPasswordChange(payload.user)) {
      showPasswordView();
      showToast("Password change required before access is granted.", "warning");
      return;
    }

    showAppView();
    await loadInitialData();
    showToast("Signed in successfully.", "success");
  } catch (error) {
    showToast(getErrorMessage(error), "error");
  } finally {
    button.disabled = false;
  }
}

async function onChangePassword(event) {
  event.preventDefault();

  try {
    await api("/api/v1/auth/change-password", {
      method: "PUT",
      body: JSON.stringify({
        current_password: document.getElementById("currentPassword").value,
        new_password: document.getElementById("newPassword").value,
      }),
    });

    clearSession();
    document.getElementById("changePasswordForm").reset();
    showAuthView();
    showToast("Password updated. Sign in again with your new password.", "success");
  } catch (error) {
    showToast(getErrorMessage(error), "error");
  }
}

async function loadInitialData() {
  const tasks = [loadDashboard()];
  if (state.currentUser.role === "ADMIN") {
    tasks.push(loadUsers());
  }
  await Promise.all(tasks);
  handleRouteChange();
}

async function loadDashboard() {
  const [summary, monthly] = await Promise.all([
    api("/api/v1/dashboard/summary"),
    api("/api/v1/dashboard/monthly"),
  ]);
  state.dashboard = summary;
  state.monthlyData = monthly;
  renderDashboard();
}

async function loadUsers() {
  const params = new URLSearchParams({
    page: String(state.usersMeta.page),
    limit: String(state.usersMeta.limit),
  });
  const payload = await api(`/api/v1/users?${params.toString()}`);
  state.users = payload.items;
  state.usersMeta = payload;
  renderUsers();
}

async function loadRecords() {
  if (state.currentUser.role === "VIEWER") {
    state.records = [];
    return;
  }

  const params = new URLSearchParams({
    page: String(state.recordsMeta.page),
    limit: String(state.recordsMeta.limit),
    sort_by: "date",
    sort_order: "desc",
  });

  if (state.recordFilters.type) {
    params.set("type", state.recordFilters.type);
  }
  if (state.recordFilters.category.trim()) {
    params.set("category", state.recordFilters.category.trim());
  }
  if (state.recordFilters.description.trim()) {
    params.set("description", state.recordFilters.description.trim());
  }
  if (state.recordFilters.dateFrom) {
    params.set("date_from", state.recordFilters.dateFrom);
  }
  if (state.recordFilters.dateTo) {
    params.set("date_to", state.recordFilters.dateTo);
  }
  if (state.recordFilters.amountMin !== "") {
    params.set("amount_min", state.recordFilters.amountMin);
  }
  if (state.recordFilters.amountMax !== "") {
    params.set("amount_max", state.recordFilters.amountMax);
  }

  const payload = await api(`/api/v1/records?${params.toString()}`);
  state.records = payload.items;
  state.recordsMeta = payload;
  renderRecords();
}

function showAuthView() {
  authView.classList.remove("hidden");
  passwordView.classList.add("hidden");
  appView.classList.add("hidden");
}

function showPasswordView() {
  authView.classList.add("hidden");
  passwordView.classList.remove("hidden");
  appView.classList.add("hidden");
}

function showAppView() {
  authView.classList.add("hidden");
  passwordView.classList.add("hidden");
  appView.classList.remove("hidden");

  document.getElementById("userName").textContent = state.currentUser.name;
  document.getElementById("welcomeTitle").textContent = `Welcome back, ${state.currentUser.name}`;
  document.getElementById("userRole").textContent = state.currentUser.role;
  document.getElementById("userRole").className = `role-pill ${roleClass(state.currentUser.role)}`;
  renderRecordCategoryOptions();
  renderNav();
  renderDashboard();
  renderRecords();
  if (state.currentUser.role === "ADMIN") {
    renderUsers();
  }
}

function renderNav() {
  const links = navItemsForRole(state.currentUser.role);
  navBar.innerHTML = links
    .map(
      (item) => `
        <button
          class="nav-link ${state.activeRoute === item.route ? "active" : ""}"
          type="button"
          data-route="${item.route}"
        >
          ${item.label}
        </button>
      `,
    )
    .join("") + `<a href="/docs" target="_blank" rel="noopener noreferrer" class="nav-link nav-link-docs">API Docs</a>`;

  navBar.querySelectorAll("[data-route]").forEach((button) => {
    button.addEventListener("click", () => {
      window.location.hash = button.dataset.route;
    });
  });
}

function renderDashboard() {
  const summary = state.dashboard || {
    total_income: "0.00",
    total_expense: "0.00",
    net_balance: "0.00",
    record_count: 0,
    recent_records: [],
  };

  const income = asNumber(summary.total_income);
  const expense = asNumber(summary.total_expense);
  const maxValue = Math.max(income, expense, 1);
  const recentRecordsMarkup = summary.recent_records.length
    ? summary.recent_records
        .map(
          (record) => `
            <li class="activity-item">
              <span class="activity-dot"></span>
              <div>
                <strong>${escapeHtml(record.category)}</strong>
                <div class="muted">${escapeHtml(record.description || "No description")}</div>
              </div>
              <div>
                <div class="amount-pill ${amountClass(record.type)}">${formatCurrency(record.amount)}</div>
                <div class="muted">${formatDate(record.date)}</div>
              </div>
            </li>
          `,
        )
        .join("")
    : `<div class="empty-state">No financial records yet. Admin can add seed-like production records from the Records tab.</div>`;

  dashboardPage.innerHTML = `
    <div class="dashboard-layout">
      <div class="page-header">
        <div>
          <p class="eyebrow">Dashboard</p>
          <h3 class="page-title">Financial overview</h3>
        </div>
        <p class="muted">
          ${state.currentUser.role === "VIEWER"
            ? "Summary-only access is active for this account."
            : "Totals update live from the financial records ledger."}
        </p>
      </div>

      <div class="metric-grid">
        <article class="panel metric-card metric-income">
          <span class="section-label">Total Income</span>
          <strong class="metric-value">${formatCurrency(summary.total_income)}</strong>
          <span class="metric-note">Revenue recorded across active entries.</span>
        </article>
        <article class="panel metric-card metric-expense">
          <span class="section-label">Total Expense</span>
          <strong class="metric-value">${formatCurrency(summary.total_expense)}</strong>
          <span class="metric-note">Operational and departmental outflow.</span>
        </article>
        <article class="panel metric-card metric-net">
          <span class="section-label">Net Balance</span>
          <strong class="metric-value">${formatCurrency(summary.net_balance)}</strong>
          <span class="metric-note">Income minus expense across active records.</span>
        </article>
        <article class="panel metric-card metric-records">
          <span class="section-label">Active Records</span>
          <strong class="metric-value">${summary.record_count}</strong>
          <span class="metric-note">${state.currentUser.role} visibility is already applied.</span>
        </article>
      </div>

      <article class="panel section-card chart-card">
        <div class="chart-header">
          <div>
            <p class="eyebrow">Monthly Breakdown</p>
            <h3>Income &amp; expense by month</h3>
          </div>
          <div class="chart-legend">
            <span class="legend-dot legend-income"></span><span class="legend-label">Income</span>
            <span class="legend-dot legend-expense"></span><span class="legend-label">Expense</span>
          </div>
        </div>
        <div class="chart-wrap">
          <canvas id="monthlyChart"></canvas>
        </div>
      </article>

      <div class="dashboard-grid">
        <article class="panel section-card">
          <p class="eyebrow">Mix Snapshot</p>
          <h3>Income vs expense balance</h3>
          <div class="trend-bars">
            <div class="trend-row">
              <div class="metric-row">
                <strong>Income</strong>
                <span class="muted">${formatCurrency(summary.total_income)}</span>
              </div>
              <div class="trend-track">
                <div class="trend-fill trend-fill-income" style="width: ${(income / maxValue) * 100}%"></div>
              </div>
            </div>
            <div class="trend-row">
              <div class="metric-row">
                <strong>Expense</strong>
                <span class="muted">${formatCurrency(summary.total_expense)}</span>
              </div>
              <div class="trend-track">
                <div class="trend-fill trend-fill-expense" style="width: ${(expense / maxValue) * 100}%"></div>
              </div>
            </div>
          </div>
          <ul class="insight-list">
            <li>${state.currentUser.role === "ADMIN" ? "Use the Records tab to create, edit, or soft-delete entries." : "You can inspect the ledger and use filters in the Records tab."}</li>
            <li>Viewer users stay on this summary page and do not see ledger routes in navigation.</li>
            <li>Seeded data gives the dashboard a realistic starting point on a fresh local database.</li>
          </ul>
        </article>

        <article class="panel aside-card">
          <p class="eyebrow">Recent Activity</p>
          <h3>Latest financial entries</h3>
          <ul class="activity-list">${recentRecordsMarkup}</ul>
        </article>
      </div>
    </div>
  `;

  drawMonthlyChart(state.monthlyData);
}

function renderRecords() {
  if (state.currentUser.role === "VIEWER") {
    recordsPage.innerHTML = "";
    return;
  }

  const rows = state.records.length
    ? state.records
        .map(
          (record) => `
            <div class="record-row">
              <div class="record-meta">
                <strong>${formatDate(record.date)}</strong>
                <span class="muted">Updated ${formatDateTime(record.updated_at)}</span>
              </div>
              <div class="record-meta">
                <strong>${escapeHtml(record.category)}</strong>
              </div>
              <span class="type-pill">${record.type}</span>
              <span class="amount-pill ${amountClass(record.type)}">${formatCurrency(record.amount)}</span>
              <div class="muted">${escapeHtml(record.description || "No description")}</div>
              <div class="row-actions">
                ${state.currentUser.role === "ADMIN"
                  ? `
                    <button class="button button-secondary" type="button" data-edit-record="${record.id}">Edit</button>
                    <button class="button button-danger" type="button" data-delete-record="${record.id}">Delete</button>
                  `
                  : `<span class="muted">Read only</span>`}
              </div>
            </div>
          `,
        )
        .join("")
    : `<div class="empty-state">No records match the current filters. Try clearing filters or create the first record.</div>`;

  recordsPage.innerHTML = `
    <div class="page-header">
      <div>
        <p class="eyebrow">Records</p>
        <h3 class="page-title">Financial ledger</h3>
      </div>
      <p class="muted">
        ${state.currentUser.role === "ADMIN"
          ? "Admin can create, update, and soft-delete records from this view."
          : "Analyst access is read only, with filters and full ledger visibility."}
      </p>
    </div>

    <div class="record-shell">
      <article class="panel table-card">
        <div class="toolbar">
          <div>
            <h3>Active records</h3>
            <p class="muted">${state.recordsMeta.total} record(s) in the current result set.</p>
          </div>
          <div class="toolbar-actions">
            ${state.currentUser.role === "ADMIN"
              ? `<button id="openCreateRecordButton" class="button button-primary" type="button">+ New Record</button>`
              : ""}
          </div>
        </div>

        <div class="table-header record-header">
          <span>Date</span>
          <span>Category</span>
          <span>Type</span>
          <span>Amount</span>
          <span>Description</span>
          <span>Actions</span>
        </div>
        <form id="recordFiltersForm" class="filter-row record-header" autocomplete="off">
          <div class="filter-col">
            <input id="filterDateFrom" name="dateFrom" type="date" value="${escapeAttribute(state.recordFilters.dateFrom)}" title="From date" />
            <input id="filterDateTo" name="dateTo" type="date" value="${escapeAttribute(state.recordFilters.dateTo)}" title="To date" />
          </div>
          <div class="filter-col">
            <select id="filterCategory" name="category">
              ${renderCategoryOptions(state.recordFilters.category, true)}
            </select>
          </div>
          <div class="filter-col">
            <select id="filterType" name="type">
              <option value="">All types</option>
              ${RECORD_TYPES.map(
                (type) =>
                  `<option value="${type}" ${state.recordFilters.type === type ? "selected" : ""}>${capitalize(type.toLowerCase())}</option>`,
              ).join("")}
            </select>
          </div>
          <div class="filter-col">
            <input id="filterAmountMin" name="amountMin" type="number" min="0" step="0.01" value="${escapeAttribute(state.recordFilters.amountMin)}" placeholder="Min" />
            <input id="filterAmountMax" name="amountMax" type="number" min="0" step="0.01" value="${escapeAttribute(state.recordFilters.amountMax)}" placeholder="Max" />
          </div>
          <div class="filter-col">
            <input id="filterDescription" name="description" type="text" value="${escapeAttribute(state.recordFilters.description)}" placeholder="Description" />
          </div>
          <div class="filter-col filter-actions-col">
            <button class="button button-primary filter-apply-btn" type="submit">Apply</button>
            <button id="clearFiltersButton" class="button button-secondary filter-apply-btn" type="button">Clear</button>
          </div>
        </form>

        <div class="stack">${rows}</div>

        <div class="pagination">
          <button class="button button-secondary pagination-btn" type="button" data-page="${state.recordsMeta.page - 1}" ${!state.recordsMeta.has_prev ? "disabled" : ""}>← Prev</button>
          <span class="pagination-info">
            Page <strong>${state.recordsMeta.pages > 0 ? state.recordsMeta.page : 0}</strong> of <strong>${state.recordsMeta.pages}</strong>
            &nbsp;·&nbsp; ${state.recordsMeta.total} record(s)
          </span>
          <button class="button button-secondary pagination-btn" type="button" data-page="${state.recordsMeta.page + 1}" ${!state.recordsMeta.has_next ? "disabled" : ""}>Next →</button>
        </div>
      </article>
    </div>
  `;

  const filterForm = document.getElementById("recordFiltersForm");
  if (filterForm) {
    filterForm.addEventListener("submit", onApplyRecordFilters);
  }
  const clearFiltersButton = document.getElementById("clearFiltersButton");
  if (clearFiltersButton) {
    clearFiltersButton.addEventListener("click", onClearRecordFilters);
  }

  recordsPage.querySelectorAll(".pagination-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const page = Number(btn.dataset.page);
      if (page >= 1) {
        state.recordsMeta.page = page;
        loadRecords();
      }
    });
  });

  const createButton = document.getElementById("openCreateRecordButton");
  if (createButton) {
    createButton.addEventListener("click", openCreateRecordModal);
  }

  recordsPage.querySelectorAll("[data-edit-record]").forEach((button) => {
    button.addEventListener("click", () => {
      const record = state.records.find(
        (item) => String(item.id) === button.dataset.editRecord,
      );
      if (record) {
        openEditRecordModal(record);
      }
    });
  });

  recordsPage.querySelectorAll("[data-delete-record]").forEach((button) => {
    button.addEventListener("click", async () => {
      const record = state.records.find(
        (item) => String(item.id) === button.dataset.deleteRecord,
      );
      if (record) {
        await onDeleteRecord(record);
      }
    });
  });
}

function renderUsers() {
  if (state.currentUser.role !== "ADMIN") {
    usersPage.innerHTML = "";
    return;
  }

  const rows = state.users.length
    ? state.users
        .map(
          (user) => `
            <div class="user-row">
              <div class="user-meta">
                <strong>${escapeHtml(user.name)}</strong>
                <span class="muted">${formatDateTime(user.created_at)}</span>
              </div>
              <div class="user-email">${escapeHtml(user.email)}</div>
              <span class="role-tag ${roleClass(user.role)}">${user.role}</span>
              <span class="status-pill">
                <span class="status-dot"></span>
                ${user.status}
              </span>
              <div class="row-actions">
                <button class="button button-secondary" type="button" data-reset-user="${user.id}">
                  Reset Password
                </button>
              </div>
            </div>
          `,
        )
        .join("")
    : `<div class="empty-state">No users created yet. Start with an analyst or viewer account.</div>`;

  usersPage.innerHTML = `
    <div class="users-layout">
    <div class="page-header">
      <div>
        <p class="eyebrow">Users</p>
        <h3 class="page-title">Access management</h3>
      </div>
      <button id="openCreateUserButton" class="button button-primary" type="button">
        + New User
      </button>
    </div>

    <div class="users-grid">
      <article class="panel users-card">
        <div class="table-header user-header">
          <span>Name</span>
          <span>Email</span>
          <span>Role</span>
          <span>Status</span>
          <span>Actions</span>
        </div>
        <div class="user-shell">${rows}</div>
        <div class="pagination">
          <button class="button button-secondary pagination-btn" type="button" data-page="${state.usersMeta.page - 1}" ${!state.usersMeta.has_prev ? "disabled" : ""}>← Prev</button>
          <span class="pagination-info">
            Page <strong>${state.usersMeta.pages > 0 ? state.usersMeta.page : 0}</strong> of <strong>${state.usersMeta.pages}</strong>
            &nbsp;·&nbsp; ${state.usersMeta.total} user(s)
          </span>
          <button class="button button-secondary pagination-btn" type="button" data-page="${state.usersMeta.page + 1}" ${!state.usersMeta.has_next ? "disabled" : ""}>Next →</button>
        </div>
      </article>

      <article class="panel aside-card">
        <p class="eyebrow">Admin Notes</p>
        <h3>Recommended testing path</h3>
        <ul class="insight-list">
          <li>Create an analyst or viewer user with a generated temporary password.</li>
          <li>Log in as that user and confirm the forced password-change screen appears.</li>
          <li>Return as admin to reset passwords or seed additional access patterns.</li>
        </ul>
      </article>
    </div>
    </div>
  `;

  document
    .getElementById("openCreateUserButton")
    .addEventListener("click", openCreateUserModal);

  usersPage.querySelectorAll(".pagination-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const page = Number(btn.dataset.page);
      if (page >= 1) {
        state.usersMeta.page = page;
        loadUsers();
      }
    });
  });

  usersPage.querySelectorAll("[data-reset-user]").forEach((button) => {
    button.addEventListener("click", () => {
      const target = state.users.find(
        (user) => String(user.id) === button.dataset.resetUser,
      );
      if (target) {
        openResetPasswordModal(target);
      }
    });
  });
}

function handleRouteChange() {
  if (!state.currentUser) {
    return;
  }

  const requestedRoute = window.location.hash.replace("#", "") || "dashboard";
  const allowedRoutes = navItemsForRole(state.currentUser.role).map((item) => item.route);

  if (!allowedRoutes.includes(requestedRoute)) {
    state.activeRoute = "dashboard";
    if (requestedRoute && requestedRoute !== "dashboard") {
      showToast(
        `You don't have access to ${capitalize(requestedRoute)}. Contact your administrator.`,
        "warning",
      );
    }
    window.location.hash = "dashboard";
    return;
  }

  state.activeRoute = requestedRoute;
  renderNav();

  dashboardPage.classList.toggle("hidden", requestedRoute !== "dashboard");
  recordsPage.classList.toggle("hidden", requestedRoute !== "records");
  usersPage.classList.toggle("hidden", requestedRoute !== "users");

  if (requestedRoute === "records" && state.currentUser.role !== "VIEWER") {
    loadRecords();
  }

  if (requestedRoute === "dashboard" && state.monthlyData?.length) {
    drawMonthlyChart(state.monthlyData);
  }
}

function openCreateUserModal() {
  createUserPane.classList.remove("hidden");
  resetPasswordPane.classList.add("hidden");
  document.getElementById("createUserForm").reset();
  document.getElementById("newUserRole").value = "ANALYST";
  document.getElementById("newUserPassword").value = generatePassword();
  userModal.showModal();
}

function openResetPasswordModal(user) {
  state.resetTargetUser = user;
  createUserPane.classList.add("hidden");
  resetPasswordPane.classList.remove("hidden");
  document.getElementById("resetUserTitle").textContent = `Reset password for ${user.name}`;
  document.getElementById("resetPasswordInput").value = generatePassword();
  document.getElementById("resetResult").classList.add("hidden");
  userModal.showModal();
}

function closeUserModal() {
  userModal.close();
  state.resetTargetUser = null;
}

async function onCreateUser(event) {
  event.preventDefault();

  try {
    const payload = await api("/api/v1/users", {
      method: "POST",
      body: JSON.stringify({
        name: document.getElementById("newUserName").value,
        email: document.getElementById("newUserEmail").value,
        password: document.getElementById("newUserPassword").value,
        role: document.getElementById("newUserRole").value,
      }),
    });

    closeUserModal();
    state.usersMeta.page = 1;
    await loadUsers();
    window.location.hash = "users";
    showToast(
      `${payload.role} account created. Share the temporary password and ask the user to change it after login.`,
      "success",
    );
  } catch (error) {
    showToast(getErrorMessage(error), "error");
  }
}

async function onResetPassword(event) {
  event.preventDefault();
  if (!state.resetTargetUser) {
    return;
  }

  const temporaryPassword = document.getElementById("resetPasswordInput").value;

  try {
    await api(`/api/v1/users/${state.resetTargetUser.id}/reset-password`, {
      method: "POST",
      body: JSON.stringify({
        temporary_password: temporaryPassword,
      }),
    });

    document.getElementById("resetResultPassword").textContent = temporaryPassword;
    document.getElementById("resetResult").classList.remove("hidden");
    state.usersMeta.page = 1;
    await loadUsers();
    showToast("Password reset applied.", "success");
  } catch (error) {
    showToast(getErrorMessage(error), "error");
  }
}

function openCreateRecordModal() {
  state.editingRecord = null;
  document.getElementById("recordModalEyebrow").textContent = "New Record";
  document.getElementById("recordModalTitle").textContent = "Create financial record";
  document.getElementById("recordForm").reset();
  document.getElementById("recordType").value = "INCOME";
  renderRecordCategoryOptions(RECORD_CATEGORIES[0]);
  document.getElementById("recordDate").value = todayIso();
  recordModal.showModal();
}

function openEditRecordModal(record) {
  state.editingRecord = record;
  document.getElementById("recordModalEyebrow").textContent = "Edit Record";
  document.getElementById("recordModalTitle").textContent = `Edit ${record.category}`;
  document.getElementById("recordAmount").value = asNumber(record.amount).toFixed(2);
  document.getElementById("recordType").value = record.type;
  renderRecordCategoryOptions(record.category);
  document.getElementById("recordDate").value = record.date;
  document.getElementById("recordDescription").value = record.description || "";
  recordModal.showModal();
}

function closeRecordModal() {
  recordModal.close();
  state.editingRecord = null;
}

async function onSaveRecord(event) {
  event.preventDefault();

  const button = document.getElementById("saveRecordButton");
  button.disabled = true;

  try {
    const payload = {
      amount: document.getElementById("recordAmount").value,
      type: document.getElementById("recordType").value,
      category: document.getElementById("recordCategory").value,
      date: document.getElementById("recordDate").value,
      description: document.getElementById("recordDescription").value.trim() || null,
    };

    if (state.editingRecord) {
      await api(`/api/v1/records/${state.editingRecord.id}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      showToast("Record updated.", "success");
    } else {
      await api("/api/v1/records", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      showToast("Record created.", "success");
    }

    closeRecordModal();
    await Promise.all([loadRecords(), loadDashboard()]);
    window.location.hash = "records";
  } catch (error) {
    showToast(getErrorMessage(error), "error");
  } finally {
    button.disabled = false;
  }
}

async function onDeleteRecord(record) {
  if (!window.confirm(`Delete "${record.category}" from the active ledger?`)) {
    return;
  }

  try {
    await api(`/api/v1/records/${record.id}`, { method: "DELETE" });
    await Promise.all([loadRecords(), loadDashboard()]);
    showToast("Record deleted from active view.", "success");
  } catch (error) {
    showToast(getErrorMessage(error), "error");
  }
}

async function onApplyRecordFilters(event) {
  event.preventDefault();
  state.recordFilters.type = document.getElementById("filterType").value;
  state.recordFilters.category = document.getElementById("filterCategory").value;
  state.recordFilters.description = document.getElementById("filterDescription").value;
  state.recordFilters.dateFrom = document.getElementById("filterDateFrom").value;
  state.recordFilters.dateTo = document.getElementById("filterDateTo").value;
  state.recordFilters.amountMin = document.getElementById("filterAmountMin").value;
  state.recordFilters.amountMax = document.getElementById("filterAmountMax").value;
  state.recordsMeta.page = 1;
  await loadRecords();
}

async function onClearRecordFilters() {
  state.recordFilters = {
    type: "",
    category: "",
    description: "",
    dateFrom: "",
    dateTo: "",
    amountMin: "",
    amountMax: "",
  };
  state.recordsMeta.page = 1;
  await loadRecords();
}

function logout() {
  clearSession();
  showAuthView();
  window.location.hash = "";
  showToast("Signed out.", "success");
}

async function api(path, options = {}, useAuth = true, _skipRefresh = false) {
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };

  if (useAuth && state.accessToken) {
    headers.Authorization = `Bearer ${state.accessToken}`;
  }

  const response = await fetch(path, {
    ...options,
    headers,
  });

  const contentType = response.headers.get("content-type") || "";
  const payload = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const detail =
      payload && typeof payload === "object" && "detail" in payload
        ? payload.detail
        : `Request failed with status ${response.status}.`;

    if (response.status === 401) {
      if (useAuth && !_skipRefresh && state.refreshToken) {
        try {
          const fresh = await api(
            "/api/v1/auth/refresh",
            { method: "POST", body: JSON.stringify({ refresh_token: state.refreshToken }) },
            false,
            true,
          );
          state.accessToken = fresh.access_token;
          state.refreshToken = fresh.refresh_token;
          saveSession();
          return api(path, options, useAuth, true);
        } catch {
          clearSession();
          showAuthView();
        }
      } else {
        clearSession();
        showAuthView();
      }
    }

    throw new Error(detail);
  }

  return payload;
}

function showToast(message, tone = "info") {
  const toast = document.createElement("div");
  toast.className = `toast ${tone ? `toast-${tone}` : ""}`;
  toast.textContent = message;
  toastStack.appendChild(toast);
  window.setTimeout(() => toast.remove(), 3600);
}

function navItemsForRole(role) {
  if (role === "ADMIN") {
    return [
      { route: "dashboard", label: "Dashboard" },
      { route: "records", label: "Records" },
      { route: "users", label: "Users" },
    ];
  }
  if (role === "ANALYST") {
    return [
      { route: "dashboard", label: "Dashboard" },
      { route: "records", label: "Records" },
    ];
  }
  return [{ route: "dashboard", label: "Dashboard" }];
}

function amountClass(type) {
  return type === "INCOME" ? "amount-income" : "amount-expense";
}

function drawMonthlyChart(data) {
  const canvas = document.getElementById("monthlyChart");
  if (!canvas || !data || !data.length) return;

  // Defer until the browser has laid out the DOM so getBoundingClientRect has real dimensions
  requestAnimationFrame(() => {
    const ctx = canvas.getContext("2d");
    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();

    // Guard: if still 0 (e.g. hidden tab) we can't draw
    if (rect.width === 0 || rect.height === 0) return;

    canvas.width = rect.width * dpr;
    canvas.height = rect.height * dpr;
    ctx.scale(dpr, dpr);

    const W = rect.width;
    const H = rect.height;
    const padL = 72;
    const padR = 18;
    const padT = 16;
    const padB = 38;
    const chartW = W - padL - padR;
    const chartH = H - padT - padB;

    const maxVal = Math.max(...data.map((d) => Math.max(d.income, d.expense)), 1);

    const groupW = chartW / data.length;
    const barGap = 3;
    const barW = Math.min((groupW - barGap * 3) / 2, 24);
    const groupInner = barW * 2 + barGap;
    const groupOffset = (groupW - groupInner) / 2;

    // Grid lines & Y labels
    const gridCount = 4;
    ctx.textBaseline = "middle";
    for (let i = 0; i <= gridCount; i++) {
      const y = padT + chartH * (1 - i / gridCount);
      ctx.strokeStyle = "rgba(31, 36, 34, 0.07)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(padL, y);
      ctx.lineTo(W - padR, y);
      ctx.stroke();

      ctx.fillStyle = "rgba(101, 112, 108, 0.75)";
      ctx.font = `11px "Trebuchet MS", sans-serif`;
      ctx.textAlign = "right";
      const val = (maxVal * i) / gridCount;
      ctx.fillText(chartShortAmount(val), padL - 8, y);
    }

    // Bars
    data.forEach((d, i) => {
      const x = padL + i * groupW + groupOffset;

      // Income
      const incH = Math.max((d.income / maxVal) * chartH, d.income > 0 ? 2 : 0);
      const incGrad = ctx.createLinearGradient(0, padT + chartH - incH, 0, padT + chartH);
      incGrad.addColorStop(0, "#27c3a8");
      incGrad.addColorStop(1, "#11a88f");
      ctx.fillStyle = incGrad;
      ctx.beginPath();
      ctx.roundRect(x, padT + chartH - incH, barW, incH, [4, 4, 0, 0]);
      ctx.fill();

      // Expense
      const expH = Math.max((d.expense / maxVal) * chartH, d.expense > 0 ? 2 : 0);
      const expGrad = ctx.createLinearGradient(0, padT + chartH - expH, 0, padT + chartH);
      expGrad.addColorStop(0, "#f19a86");
      expGrad.addColorStop(1, "#e07b67");
      ctx.fillStyle = expGrad;
      ctx.beginPath();
      ctx.roundRect(x + barW + barGap, padT + chartH - expH, barW, expH, [4, 4, 0, 0]);
      ctx.fill();

      // Month label
      const label = monthLabel(d.month);
      ctx.fillStyle = "rgba(101, 112, 108, 0.8)";
      ctx.font = `11px "Trebuchet MS", sans-serif`;
      ctx.textAlign = "center";
      ctx.textBaseline = "top";
      ctx.fillText(label, x + groupInner / 2, padT + chartH + 8);
    });
  });
}

function chartShortAmount(val) {
  if (val >= 1_000_000) return `$${(val / 1_000_000).toFixed(1)}M`;
  if (val >= 1_000) return `$${(val / 1_000).toFixed(0)}K`;
  return `$${val.toFixed(0)}`;
}

function monthLabel(ym) {
  const [y, m] = ym.split("-");
  return new Date(Number(y), Number(m) - 1, 1).toLocaleString("default", { month: "short" });
}

function roleClass(role) {
  if (role === "ADMIN") {
    return "role-admin";
  }
  if (role === "ANALYST") {
    return "role-analyst";
  }
  return "role-viewer";
}

function formatCurrency(value) {
  const amount = asNumber(value);
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 2,
  }).format(amount);
}

function asNumber(value) {
  const amount = Number.parseFloat(value || 0);
  return Number.isFinite(amount) ? amount : 0;
}

function formatDate(value) {
  if (!value) {
    return "No date";
  }
  const date = new Date(`${value}T00:00:00`);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat("en-US", { dateStyle: "medium" }).format(date);
}

function formatDateTime(value) {
  if (!value) {
    return "Not yet logged";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}

function generatePassword() {
  const alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789!@#$";
  let output = "";
  for (let index = 0; index < 12; index += 1) {
    output += alphabet[Math.floor(Math.random() * alphabet.length)];
  }
  return output;
}

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

function renderCategoryOptions(selectedCategory = "", includeBlank = true) {
  const categories = [...RECORD_CATEGORIES];
  if (selectedCategory && !categories.includes(selectedCategory)) {
    categories.push(selectedCategory);
  }

  return [
    includeBlank ? '<option value="">All categories</option>' : "",
    ...categories.map(
      (category) =>
        `<option value="${escapeAttribute(category)}" ${selectedCategory === category ? "selected" : ""}>${escapeHtml(category)}</option>`,
    ),
  ].join("");
}

function renderRecordCategoryOptions(selectedCategory = "") {
  const select = document.getElementById("recordCategory");
  if (!select) {
    return;
  }

  const fallbackCategory = selectedCategory || RECORD_CATEGORIES[0];
  select.innerHTML = renderCategoryOptions(fallbackCategory, false);
  select.value = fallbackCategory;
}

function getErrorMessage(error) {
  return error instanceof Error ? error.message : "Something went wrong.";
}

function capitalize(value) {
  return value.charAt(0).toUpperCase() + value.slice(1);
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function escapeAttribute(value) {
  return escapeHtml(value).replaceAll("`", "&#96;");
}
