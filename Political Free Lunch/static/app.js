document.addEventListener("DOMContentLoaded", () => {
    const xmlForm = document.getElementById("xml-upload-form");
    const adbBtn = document.getElementById("adb-import-btn");
    const statusEl = document.getElementById("import-status");
    const statsSection = document.getElementById("stats-section");
    const violationsSection = document.getElementById("violations-section");
    const violationsList = document.getElementById("violations-list");
    const filterViolations = document.getElementById("filter-violations");

    let allData = [];

    function showStatus(msg, type) {
        statusEl.textContent = msg;
        statusEl.className = "status " + type;
    }

    xmlForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const file = document.getElementById("xml-file").files[0];
        if (!file) return;
        showStatus("Importing texts...", "loading");
        const form = new FormData();
        form.append("file", file);
        try {
            const res = await fetch("/api/import/xml", { method: "POST", body: form });
            const data = await res.json();
            if (res.ok) {
                showStatus(`Imported ${data.imported} messages.`, "success");
                loadData();
            } else {
                showStatus(data.error || "Import failed", "error");
            }
        } catch (err) {
            showStatus("Network error: " + err.message, "error");
        }
    });

    adbBtn.addEventListener("click", async () => {
        adbBtn.disabled = true;
        showStatus("Connecting to phone via ADB...", "loading");
        try {
            const res = await fetch("/api/import/adb", { method: "POST" });
            const data = await res.json();
            if (res.ok) {
                showStatus(`Pulled ${data.imported} messages from phone.`, "success");
                loadData();
            } else {
                showStatus(data.error || "ADB import failed.", "error");
            }
        } catch (err) {
            showStatus("Network error: " + err.message, "error");
        } finally {
            adbBtn.disabled = false;
        }
    });

    filterViolations.addEventListener("change", () => render());

    async function loadData() {
        try {
            const [statsRes, violationsRes] = await Promise.all([
                fetch("/api/stats"),
                fetch("/api/violations")
            ]);
            const stats = await statsRes.json();
            allData = await violationsRes.json();

            console.log("[DEBUG] /api/violations data:", allData);

            document.getElementById("stat-total").textContent = stats.total_messages;
            document.getElementById("stat-political").textContent = stats.political_messages;
            document.getElementById("stat-convos").textContent = stats.political_conversations;
            document.getElementById("stat-violations").textContent = stats.violations;
            statsSection.classList.remove("hidden");

            if (allData.length > 0) {
                violationsSection.classList.remove("hidden");
                render();
            }
        } catch (err) {
            console.error("Failed to load data:", err);
        }
    }

    function render() {
        const onlyWithAfter = filterViolations.checked;
        let data = allData;
        if (onlyWithAfter) {
            data = data.filter(v => v.post_stop_messages.length > 0);
        }

        if (data.length === 0) {
            violationsList.innerHTML = '<div class="no-data">No political texts found.</div>';
            return;
        }

        let html = '';
        data.forEach((v, idx) => {
            const name = esc(v.contact_name || v.address);
            const number = esc(v.address);
            const id = esc(v.address);
            html += `<div class="conversation-card">
                <div class="conv-header">
                    <div><strong>ID</strong> ${id}</div>
                    <div><strong>NAME</strong> ${name}</div>
                    <div><strong>PHONE NUMBER</strong> ${number}</div>
                </div>`;

            // Message table
            html += `<table class="conv-table">
                <thead>
                    <tr>
                        <th>TYPE</th>
                        <th>DATE</th>
                        <th>TIME</th>
                        <th>TEXT / CALL</th>
                    </tr>
                </thead>
                <tbody>`;

                (Array.isArray(v.messages) ? v.messages : []).forEach((m, index) => {
                const d = new Date(m.date_utc);
                let typeLabel = `#${index + 1}`;
                if (m.msg_type === "incoming_call") {
                    typeLabel = "📞 RX CALL";
                } else if (m.msg_type === "outgoing_call") {
                    typeLabel = "📞 TX CALL";
                } else if (m.msg_type === "missed_call") {
                    typeLabel = "⚠️ MISSED CALL";
                } else if (m.msg_type === "voicemail") {
                    typeLabel = "🎙️ VOICEMAIL";
                } else if (m.msg_type === "rejected_call") {
                    typeLabel = "❌ REJECTED CALL";
                } else if (m.msg_type === "blocked_call") {
                    typeLabel = "🚫 BLOCKED CALL";
                } else if (m.msg_type === "outgoing") {
                    typeLabel = `TX TEXT #${index + 1}`;
                } else if (m.msg_type === "incoming") {
                    typeLabel = `RX TEXT #${index + 1}`;
                }

                html += `<tr>
                    <td>${typeLabel}</td>
                    <td>${d.toLocaleDateString()}</td>
                    <td>${d.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'})}</td>
                    <td>${esc(m.body || "")}</td>
                </tr>`;
            });

            html += `</tbody></table></div>`;
        });
        violationsList.innerHTML = html;
    }

    function fmtDT(iso) {
        if (!iso) return "";
        const d = new Date(iso);
        return d.toLocaleDateString() + " " + d.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'});
    }

    function esc(str) {
        if (!str) return "";
        const div = document.createElement("div");
        div.textContent = str;
        return div.innerHTML;
    }

    loadData();
});
