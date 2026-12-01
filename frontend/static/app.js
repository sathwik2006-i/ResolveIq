
const API = "/api/v1/incidents";

let allIncidents = [];
let allFaqs = [];
let currentIncidentId = null;


// ==========================================
// 1. SAFE HTML ESCAPING
// ==========================================

function escapeHtml(value) {
    return String(value ?? "").replace(
        /[&<>"']/g,
        char => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;"
        })[char]
    );
}


// ==========================================
// 2. FORMATTERS
// ==========================================

function formatLabel(value) {
    return String(value ?? "")
        .replaceAll("_", " ")
        .replace(/\b\w/g, char => char.toUpperCase());
}

function formatDate(value) {
    if (!value) return "N/A";

    const date = new Date(value);

    if (Number.isNaN(date.getTime())) return "N/A";

    return date.toLocaleString();
}

// ==========================================
// ANALYTICS - LOAD AND RENDER
// ==========================================

const chartColors = {
    critical: "#d83e4d",
    high: "#e58b39",
    medium: "#3569dc",
    low: "#16865b",

    awaiting_human_review: "#e58b39",
    recommendation_ready: "#3569dc",
    in_progress: "#7351bc",
    resolved: "#16865b",
    closed: "#778197",

    network: "#3569dc",
    database: "#7351bc",
    application: "#16865b",
    access: "#e58b39",
    security: "#d83e4d",
    hardware: "#258e9b",
    other: "#778197"
};


// ==========================================
// RENDER HORIZONTAL BAR CHART
// ==========================================

function renderBarChart(containerId, data) {

    const container = document.getElementById(containerId);

    const entries = Object.entries(data || {});

    if (entries.length === 0) {
        container.innerHTML =
            '<p class="chart-empty">No analytics available.</p>';
        return;
    }

    const maxValue = Math.max(
        1,
        ...entries.map(([key, value]) => Number(value) || 0)
    );

    container.innerHTML = entries.map(([key, value]) => {

        const count = Number(value) || 0;

        const percentage = (count / maxValue) * 100;

        const color = chartColors[key] || "#3569dc";

        return `
            <div class="chart-row">

                <span class="chart-label">
                    ${escapeHtml(formatLabel(key))}
                </span>

                <div
                    class="chart-track"
                    role="img"
                    aria-label="${escapeHtml(formatLabel(key))}: ${count}"
                >
                    <div
                        class="chart-fill"
                        style="width:${percentage}%;background:${color}"
                    ></div>
                </div>

                <span class="chart-value">
                    ${count}
                </span>

            </div>
        `;

    }).join("");
}


// ==========================================
// RENDER DAILY INCIDENT TREND
// ==========================================

function renderDailyTrend(data) {

    const container =
        document.getElementById("dailyTrendChart");

    if (!Array.isArray(data) || data.length === 0) {

        container.innerHTML =
            '<p class="chart-empty">No activity data available.</p>';

        return;
    }

    const maxValue = Math.max(
        1,
        ...data.map(item => Number(item.count) || 0)
    );

    container.innerHTML = data.map(item => {

        const count = Number(item.count) || 0;

        const height = count === 0
            ? 0
            : Math.max(8, (count / maxValue) * 100);

        const label = item.date.slice(5);

        return `
            <div
                class="trend-column"
                title="${escapeHtml(item.date)}: ${count} incidents"
            >

                <span class="trend-value">${count}</span>

                <div class="trend-track">

                    <div
                        class="trend-bar"
                        style="height:${height}%"
                    ></div>

                </div>

                <span class="trend-label">
                    ${escapeHtml(label)}
                </span>

            </div>
        `;

    }).join("");
}


// ==========================================
// LOAD ANALYTICS FROM FASTAPI
// ==========================================

async function loadAnalytics() {

    try {

        const analytics = await apiRequest(
            "/api/v1/analytics/summary?days=7"
        );

        // Update metric cards using database-wide totals.

        document.getElementById("totalIncidents")
            .textContent = analytics.total_incidents;

        document.getElementById("pendingIncidents")
            .textContent = analytics.awaiting_review;

        document.getElementById("highIncidents")
            .textContent = analytics.high_priority;

        document.getElementById("resolvedIncidents")
            .textContent = analytics.resolved_or_closed;

        // Render all four charts.

        renderBarChart(
            "priorityChart",
            analytics.priority_counts
        );

        renderBarChart(
            "categoryChart",
            analytics.category_counts
        );

        renderBarChart(
            "statusChart",
            analytics.status_counts
        );

        renderDailyTrend(
            analytics.daily_counts
        );

    } catch (error) {

        console.error("Analytics loading failed:", error);

        showError(
            `Unable to load analytics: ${error.message}`
        );
    }
}


// ==========================================
// REFRESH COMPLETE DASHBOARD
// ==========================================

async function refreshDashboard() {

    await Promise.all([
        loadIncidents(),
        loadAnalytics()
    ]);
}


async function apiRequest(url, options = {}) {
    const response = await fetch(url, options);

    if (!response.ok) {
        const body = await response.json().catch(() => ({}));

        throw new Error(
            body.detail || `Request failed (${response.status})`
        );
    }

    return response.json();
}


// ==========================================
// 3. ERROR MESSAGE
// ==========================================

function showError(message) {
    const error = document.getElementById("errorMessage");

    error.textContent = message;
    error.classList.remove("hidden");
}

function clearError() {
    document.getElementById("errorMessage")
        .classList.add("hidden");
}


// ==========================================
// FAQ KNOWLEDGE CENTER
// ==========================================

async function loadFaqs() {
    const container = document.getElementById("faqResults");
    try {
        const response = await apiRequest("/api/v1/faqs");
        allFaqs = response.faqs || [];
        renderFaqs();
    } catch (error) {
        container.innerHTML = `<p class="empty-state">Unable to load FAQs: ${escapeHtml(error.message)}</p>`;
        document.getElementById("faqCount").textContent = "FAQ unavailable";
    }
}

function renderFaqs() {
    const container = document.getElementById("faqResults");
    const search = document.getElementById("faqSearchInput").value.trim().toLowerCase();
    const category = document.getElementById("faqCategoryFilter").value;

    const filtered = allFaqs.filter(item => {
        const searchable = [
            item.title, item.question, item.answer, ...(item.tags || [])
        ].join(" ").toLowerCase();
        return (!search || searchable.includes(search)) &&
            (!category || item.category === category);
    });

    document.getElementById("faqCount").textContent = `${filtered.length} FAQs`;

    if (!filtered.length) {
        container.innerHTML = '<p class="empty-state">No FAQs match your search.</p>';
        return;
    }

    container.innerHTML = filtered.map(item => `
        <article class="faq-card">
            <div class="faq-card-top">
                <span class="faq-category">${escapeHtml(formatLabel(item.category))}</span>
            </div>
            <h3>${escapeHtml(item.title)}</h3>
            <p class="faq-question">${escapeHtml(item.question)}</p>
            <p class="faq-answer">${escapeHtml(item.answer)}</p>
            <div class="faq-tags">
                ${(item.tags || []).map(tag => `<span class="faq-tag">${escapeHtml(tag)}</span>`).join("")}
            </div>
            <div class="faq-feedback">
                <span class="faq-feedback-counts">Helpful: ${Number(item.helpful_count || 0)} · Not helpful: ${Number(item.not_helpful_count || 0)}</span>
                <button class="faq-vote-btn" type="button" data-faq-id="${escapeHtml(item.faq_id)}" data-helpful="true">Helpful</button>
                <button class="faq-vote-btn" type="button" data-faq-id="${escapeHtml(item.faq_id)}" data-helpful="false">Not helpful</button>
            </div>
        </article>
    `).join("");
}

async function submitFaqVote(faqId, helpful, button) {
    button.disabled = true;
    try {
        const result = await apiRequest(
            `/api/v1/faqs/${encodeURIComponent(faqId)}/feedback`,
            {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ helpful })
            }
        );
        const faq = allFaqs.find(item => item.faq_id === faqId);
        if (faq) {
            faq.helpful_count = result.helpful_count;
            faq.not_helpful_count = result.not_helpful_count;
        }
        renderFaqs();
    } catch (error) {
        showError(`Could not save FAQ feedback: ${error.message}`);
        button.disabled = false;
    }
}


// ==========================================
// 4. FETCH INCIDENTS
// ==========================================

async function loadIncidents() {
    const table = document.getElementById("incidentTable");

    table.innerHTML = `
        <tr>
            <td colspan="7" class="empty-state">
                Loading incidents...
            </td>
        </tr>
    `;

    clearError();

    try {
        const result = await apiRequest(
            `${API}?limit=100&offset=0`
        );

        allIncidents = result.incidents || [];

        
        renderIncidents();

    } catch (error) {
        console.error(error);

        table.innerHTML = `
            <tr>
                <td colspan="7" class="empty-state">
                    Could not load incident records.
                </td>
            </tr>
        `;

        showError(error.message);
    }
}


// ==========================================
// 5. UPDATE DASHBOARD METRICS
// ==========================================

function updateMetrics() {
    document.getElementById("totalIncidents")
        .textContent = allIncidents.length;

    document.getElementById("pendingIncidents")
        .textContent = allIncidents.filter(
            item => item.status === "awaiting_human_review"
        ).length;

    document.getElementById("highIncidents")
        .textContent = allIncidents.filter(
            item => ["high", "critical"].includes(item.priority)
        ).length;

    document.getElementById("resolvedIncidents")
        .textContent = allIncidents.filter(
            item => ["resolved", "closed"].includes(item.status)
        ).length;
}


// ==========================================
// 6. FILTER INCIDENTS
// ==========================================

function getFilteredIncidents() {
    const search = document.getElementById("searchInput")
        .value.toLowerCase().trim();

    const status = document.getElementById("statusFilter").value;

    const priority = document.getElementById("priorityFilter").value;

    const category = document.getElementById("categoryFilter").value;

    return allIncidents.filter(item => {

        const matchesSearch =
            String(item.incident_id || "").toLowerCase().includes(search) ||
            String(item.description || "").toLowerCase().includes(search);

        const matchesStatus =
            !status || item.status === status;

        const matchesPriority =
            !priority || item.priority === priority;

        const matchesCategory =
            !category || item.category === category;

        return (
            matchesSearch &&
            matchesStatus &&
            matchesPriority &&
            matchesCategory
        );
    });
}


// ==========================================
// 7. RENDER INCIDENT TABLE
// ==========================================

function renderIncidents() {
    const table = document.getElementById("incidentTable");

    const filtered = getFilteredIncidents();

    document.getElementById("recordCount")
        .textContent = `${filtered.length} records`;

    if (filtered.length === 0) {
        table.innerHTML = `
            <tr>
                <td colspan="7" class="empty-state">
                    No matching incidents found.
                </td>
            </tr>
        `;
        return;
    }

    table.innerHTML = filtered.map(item => {

        const priorityClass = escapeHtml(
            String(item.priority || "low").toLowerCase()
        );

        const statusClass = escapeHtml(
            String(item.status || "awaiting_human_review").toLowerCase()
        );

        return `
            <tr>
                <td class="incident-id">
                    ${escapeHtml(item.incident_id)}
                </td>

                <td>
                    ${escapeHtml(item.description)}
                </td>

                <td>
                    ${escapeHtml(formatLabel(item.category))}
                </td>

                <td>
                    <span class="priority priority-${priorityClass}">
                        ${escapeHtml(formatLabel(item.priority))}
                    </span>
                </td>

                <td>
                    <span class="status-badge status-${statusClass}">
                        ${escapeHtml(formatLabel(item.status))}
                    </span>
                </td>

                <td>
                    ${escapeHtml(formatDate(item.created_at))}
                </td>

                <td>
                    <button
                        class="view-btn"
                        data-incident-id="${escapeHtml(item.incident_id)}"
                    >
                        View
                    </button>
                </td>
            </tr>
        `;
    }).join("");
}


// ==========================================
// 8. VIEW INCIDENT DETAILS
// ==========================================

async function viewIncident(incidentId) {
    const dialog = document.getElementById("incidentDialog");
    const details = document.getElementById("incidentDetails");

    try {
        const item = await apiRequest(
            `${API}/${encodeURIComponent(incidentId)}`
        );

        currentIncidentId = item.incident_id;

        document.getElementById("detailIncidentId")
            .textContent = item.incident_id;

        document.getElementById("newStatus")
            .value = item.status;

        document.getElementById("updateMessage")
            .textContent = "";

        const sources = Array.isArray(item.sources)
            ? item.sources
            : [];

        const sourceHtml = sources.length
            ? sources.map(source => `
                <div class="source-item">
                    <strong>${escapeHtml(source.source)}</strong>
                    <p>Chunk: ${escapeHtml(source.chunk_id)}</p>
                    <p>Distance: ${escapeHtml(source.distance)}</p>
                    <p>${escapeHtml(source.excerpt)}</p>
                </div>
            `).join("")
            : "<p>No relevant source documents.</p>";

        const similarIncidents = Array.isArray(item.similar_incidents)
            ? item.similar_incidents
            : [];

        const similarHtml = similarIncidents.length
            ? `<div class="similar-incidents-list">${similarIncidents.map(match => {
                const similarity = Number(match.similarity);
                const similarityLabel = Number.isFinite(similarity)
                    ? `${Math.round(similarity * 100)}% cosine similarity`
                    : "Similar historical case";
                return `
                    <div class="similar-incident-card">
                        <div class="similar-incident-heading">
                            <strong>${escapeHtml(match.incident_id)}</strong>
                            <span class="similarity-score">${escapeHtml(similarityLabel)}</span>
                        </div>
                        <p><strong>Previous issue:</strong> ${escapeHtml(match.description)}</p>
                        <p><strong>Verified resolution:</strong> ${escapeHtml(match.resolution_note)}</p>
                        <p><strong>Category:</strong> ${escapeHtml(formatLabel(match.category))}</p>
                    </div>
                `;
            }).join("")}</div>`
            : "<p>No sufficiently similar verified incidents were found. Resolved cases with engineer-entered notes will become searchable here.</p>";

        document.getElementById("resolutionNote").value = item.resolution_note || "";
        toggleResolutionNoteInput();

        details.innerHTML = `
            <div class="detail-block">
                <h3>Incident Description</h3>
                <div class="detail-content">
                    ${escapeHtml(item.description)}
                </div>
            </div>

            <div class="detail-block">
                <h3>Classification</h3>
                <div class="detail-content">
                    Category: ${escapeHtml(formatLabel(item.category))}<br>
                    Priority: ${escapeHtml(formatLabel(item.priority))}<br>
                    Impact: ${escapeHtml(formatLabel(item.affected_scope))}<br>
                    Status: ${escapeHtml(formatLabel(item.status))}
                </div>
            </div>

            <div class="detail-block">
                <h3>Classification Reason</h3>
                <div class="detail-content">
                    ${escapeHtml(item.classification_reason)}
                </div>
            </div>

            <div class="detail-block">
                <h3>AI Recommendation</h3>
                <div class="detail-content">
                    ${escapeHtml(item.recommendation)}
                </div>
            </div>

            <div class="detail-block">
                <h3>Escalation Reason</h3>
                <div class="detail-content">
                    ${escapeHtml(item.escalation_reason || "No escalation reason recorded.")}
                </div>
            </div>

            <div class="detail-block">
                <h3>Retrieved Sources</h3>
                ${sourceHtml}
            </div>

            <div class="detail-block">
                <h3>Similar Resolved Incidents</h3>
                ${similarHtml}
            </div>

            ${item.resolution_verified ? `
                <div class="detail-block">
                    <h3>Recorded Resolution</h3>
                    <div class="detail-content">${escapeHtml(item.resolution_note)}</div>
                    <p>${item.similarity_indexed ? "Available for future semantic search." : "Saved; semantic indexing is pending until the local embedding service is available."}</p>
                </div>
            ` : ""}

            <div class="detail-block">
                <h3>Created At</h3>
                <div class="detail-content">
                    ${escapeHtml(formatDate(item.created_at))}
                </div>
            </div>
        `;

        if (!dialog.open) {
            dialog.showModal();
        }

    } catch (error) {
        showError(error.message);
    }
}


// ==========================================
// 9. UPDATE INCIDENT STATUS
// ==========================================

function toggleResolutionNoteInput() {
    const group = document.getElementById("resolutionNoteGroup");
    const status = document.getElementById("newStatus").value;
    group.classList.toggle("hidden", status !== "resolved");
}

async function updateIncidentStatus() {
    if (!currentIncidentId) return;

    const button = document.getElementById("updateStatusBtn");
    const message = document.getElementById("updateMessage");
    const status = document.getElementById("newStatus").value;
    const resolutionNote = document.getElementById("resolutionNote").value.trim();

    if (status === "resolved" && resolutionNote.length < 10) {
        message.textContent = "Enter at least 10 characters describing the verified resolution.";
        return;
    }

    button.disabled = true;
    message.textContent = "Updating...";

    try {
        const updated = await apiRequest(
            `${API}/${encodeURIComponent(currentIncidentId)}/status`,
            {
                method: "PATCH",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    status,
                    resolution_note: status === "resolved" ? resolutionNote : null
                })
            }
        );

        await loadIncidents();
        await viewIncident(currentIncidentId);

        if (status === "resolved") {
            message.textContent = updated.similarity_indexed
                ? "Incident resolved. The verified resolution is searchable for future similar cases."
                : "Resolution saved. Similar-incident indexing is pending; check that Ollama and ChromaDB are available.";
        } else {
            message.textContent = "Incident status updated successfully.";
        }
    } catch (error) {
        message.textContent = error.message;
    } finally {
        button.disabled = false;
    }
}


// ==========================================
// 10. EVENT LISTENERS
// ==========================================

// ==========================================
// DASHBOARD EVENT LISTENERS
// ==========================================

document.getElementById("refreshBtn")
    .addEventListener("click", refreshDashboard);

document.getElementById("searchInput")
    .addEventListener("input", renderIncidents);

document.getElementById("statusFilter")
    .addEventListener("change", renderIncidents);

document.getElementById("priorityFilter")
    .addEventListener("change", renderIncidents);

document.getElementById("categoryFilter")
    .addEventListener("change", renderIncidents);

document.getElementById("incidentTable")
    .addEventListener("click", event => {
        const button = event.target.closest(".view-btn");
        if (button) viewIncident(button.dataset.incidentId);
    });

document.getElementById("closeDialog")
    .addEventListener("click", () => document.getElementById("incidentDialog").close());

document.getElementById("updateStatusBtn")
    .addEventListener("click", updateIncidentStatus);

document.getElementById("newStatus")
    .addEventListener("change", toggleResolutionNoteInput);

document.getElementById("faqSearchInput")
    .addEventListener("input", renderFaqs);

document.getElementById("faqCategoryFilter")
    .addEventListener("change", renderFaqs);

document.getElementById("faqResults")
    .addEventListener("click", event => {
        const button = event.target.closest(".faq-vote-btn");
        if (!button) return;
        submitFaqVote(
            button.dataset.faqId,
            button.dataset.helpful === "true",
            button
        );
    });

document.querySelectorAll(".sidebar .nav-item").forEach(link => {
    link.addEventListener("click", () => {
        document.querySelectorAll(".sidebar .nav-item")
            .forEach(item => item.classList.remove("active"));
        link.classList.add("active");
    });
});

// ==========================================
// INITIALIZE DASHBOARD AND FAQ CENTER
// ==========================================

refreshDashboard();
loadFaqs();
setInterval(refreshDashboard, 30000);


// ==========================================
// 12. CREATE NEW INCIDENT
// ==========================================

const createIncidentDialog =
    document.getElementById("createIncidentDialog");

const createIncidentForm =
    document.getElementById("createIncidentForm");

const incidentQuestion =
    document.getElementById("incidentQuestion");

const createIncidentMessage =
    document.getElementById("createIncidentMessage");

const submitIncidentBtn =
    document.getElementById("submitIncidentBtn");


// ==========================================
// 13. OPEN INCIDENT FORM
// ==========================================

document.getElementById("newIncidentBtn")
    .addEventListener("click", () => {

        createIncidentForm.reset();

        createIncidentMessage.textContent = "";
        createIncidentMessage.className = "";

        createIncidentDialog.showModal();

        incidentQuestion.focus();
    });


// ==========================================
// 14. CLOSE INCIDENT FORM
// ==========================================

function closeCreateIncidentDialog() {

    createIncidentDialog.close();

    createIncidentForm.reset();

    createIncidentMessage.textContent = "";
    createIncidentMessage.className = "";
}

document.getElementById("closeCreateDialog")
    .addEventListener("click", closeCreateIncidentDialog);

document.getElementById("cancelCreateIncident")
    .addEventListener("click", closeCreateIncidentDialog);


// ==========================================
// 15. SUBMIT INCIDENT TO FASTAPI
// ==========================================

createIncidentForm.addEventListener("submit", async (event) => {

    event.preventDefault();

    const question = incidentQuestion.value.trim();

    if (question.length < 5) {

        createIncidentMessage.textContent =
            "Please provide a more detailed incident description.";

        createIncidentMessage.className = "error";

        return;
    }

    // Disable button to prevent duplicate submissions.

    submitIncidentBtn.disabled = true;

    submitIncidentBtn.textContent = "Analysing Incident...";

    createIncidentMessage.textContent =
        "ResolveIQ is classifying your incident and retrieving knowledge...";

    createIncidentMessage.className = "";

    try {

        // ------------------------------------------
        // CALL LANGGRAPH TRIAGE API
        // ------------------------------------------

        const result = await apiRequest(
            `${API}/triage`,
            {
                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    question: question,
                    top_k: 4
                })
            }
        );

        // ------------------------------------------
        // SUCCESS
        // ------------------------------------------

        createIncidentMessage.textContent =
            `Incident ${result.incident_id} created successfully.`;

        createIncidentMessage.className = "success";

        // Close the form.

        createIncidentDialog.close();

        createIncidentForm.reset();

        // Refresh SQLite incident history.

        await refreshDashboard();

        // Open the newly created incident.

        if (result.incident_id) {

            await viewIncident(result.incident_id);
        }

    } catch (error) {

        console.error("Incident submission failed:", error);

        createIncidentMessage.textContent =
            `Unable to submit incident: ${error.message}`;

        createIncidentMessage.className = "error";

    } finally {

        submitIncidentBtn.disabled = false;

        submitIncidentBtn.textContent = "Analyse Incident →";
    }

});

