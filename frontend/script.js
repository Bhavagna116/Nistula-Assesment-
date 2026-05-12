const API_BASE = window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1" ? "http://localhost:8000" : "";

const SCENARIOS = [
    {
        source: "whatsapp",
        guest_name: "Rahul Sharma",
        message: "Is the villa available from April 20 to 24? What is the rate for 2 adults?",
        timestamp: new Date().toISOString(),
        booking_ref: "NIS-2024-0891",
        property_id: "villa-b1"
    },
    {
        source: "whatsapp",
        guest_name: "Sara Lee",
        message: "Hi! What is the WiFi password and what time can we check in?",
        timestamp: new Date().toISOString(),
        booking_ref: "NIS-2024-0950",
        property_id: "villa-b1"
    },
    {
        source: "direct",
        guest_name: "James Cooper",
        message: "The air conditioning is not working. It is unbearably hot.",
        timestamp: new Date().toISOString(),
        booking_ref: "NIS-2024-1001",
        property_id: "villa-b1"
    },
    {
        source: "direct",
        guest_name: "Neha Kapoor",
        message: "I want a full refund immediately. This is absolutely unacceptable.",
        timestamp: new Date().toISOString(),
        booking_ref: "NIS-2024-0877",
        property_id: "villa-b1"
    },
    {
        source: "whatsapp",
        guest_name: "Priya Mehta",
        message: "There is no hot water and we have guests arriving for breakfast in 4 hours. This is unacceptable. I want a refund for tonight.",
        timestamp: new Date().toISOString(),
        booking_ref: "NIS-2024-1042",
        property_id: "villa-b1"
    },
    {
        source: "airbnb",
        guest_name: "Alex Martin",
        message: "Can we do an early check-in at 10am? Also would like to book a chef for dinner on Saturday.",
        timestamp: new Date().toISOString(),
        booking_ref: "NIS-2024-1055",
        property_id: "villa-b1"
    }
];

async function runScenario(index) {
    const payload = SCENARIOS[index];
    
    // Update UI to loading
    document.getElementById('loading').classList.remove('hidden');
    document.getElementById('ticketContent').innerHTML = '';
    document.getElementById('analysisContent').innerHTML = '';

    // Show request
    const ticketHtml = `
        <div class="message-card">
            <div class="guest-info">
                <span><i class="ph ph-${payload.source === 'whatsapp' ? 'whatsapp-logo' : payload.source === 'airbnb' ? 'house' : 'envelope-simple'}"></i> ${payload.source}</span>
                <span class="guest-name">${payload.guest_name}</span>
            </div>
            <div class="message-bubble">
                "${payload.message}"
            </div>
        </div>
    `;
    document.getElementById('ticketContent').innerHTML = ticketHtml;

    try {
        const response = await fetch(`${API_BASE}/webhook/message`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        
        const data = await response.json();
        
        // Hide loading
        document.getElementById('loading').classList.add('hidden');
        
        // Update Ticket with Draft
        document.getElementById('ticketContent').innerHTML += `
            <div class="reply-draft">
                <h4><i class="ph ph-robot"></i> Claude's Drafted Reply</h4>
                <div class="draft-bubble">${data.drafted_reply || 'No reply generated.'}</div>
            </div>
        `;

        // Update Analysis
        const confidencePct = Math.round((data.confidence_score || 0) * 100);
        const analysisHtml = `
            <div class="tags-grid">
                <div class="tag-card">
                    <div class="tag-label">Routing Decision</div>
                    <div class="action-badge action-${data.action}">${data.action.replace('_', ' ')}</div>
                </div>
                <div class="tag-card">
                    <div class="tag-label">Primary Intent</div>
                    <div class="tag-value">${data.query_type.replace(/_/g, ' ')}</div>
                </div>
                <div class="tag-card">
                    <div class="tag-label">Confidence Score</div>
                    <div class="tag-value">${confidencePct}%</div>
                    <div class="score-bar">
                        <div class="score-fill" style="width: ${confidencePct}%"></div>
                    </div>
                </div>
                <div class="tag-card">
                    <div class="tag-label">Urgency & Priority</div>
                    <div class="tag-value priority-${data.priority_level}">${data.priority_level.replace('_', ' ').toUpperCase()}</div>
                </div>
            </div>

            <div class="tag-card" style="margin-bottom: 16px;">
                <div class="tag-label">Detected Intents</div>
                <div style="font-family: monospace; font-size: 13px; color: var(--text-muted);">
                    ${JSON.stringify(data.detected_intents)}
                </div>
            </div>
            
            <div style="display:flex; gap: 16px;">
                <div class="tag-card" style="flex:1;">
                    <div class="tag-label">Sentiment</div>
                    <div class="tag-value" style="text-transform: capitalize;">${data.sentiment}</div>
                </div>
                <div class="tag-card" style="flex:1;">
                    <div class="tag-label">Language</div>
                    <div class="tag-value" style="text-transform: uppercase;">${data.detected_language}</div>
                </div>
            </div>
        `;
        document.getElementById('analysisContent').innerHTML = analysisHtml;

    } catch (error) {
        document.getElementById('loading').classList.add('hidden');
        document.getElementById('analysisContent').innerHTML = `<div class="empty-state" style="color:var(--danger)"><i class="ph ph-warning-circle"></i><p>Server error. Is the FastAPI server running?</p></div>`;
    }
}

async function fetchStats() {
    try {
        const response = await fetch(`${API_BASE}/analytics/stats`);
        const stats = await response.json();
        
        document.getElementById('statsBody').innerHTML = `
            <div class="stats-grid">
                <div class="stat-item">
                    <div class="tag-label">Total Processed</div>
                    <div class="tag-value" style="font-size: 24px;">${stats.total_messages_processed}</div>
                </div>
                <div class="stat-item">
                    <div class="tag-label">Avg Confidence</div>
                    <div class="tag-value" style="font-size: 24px;">${(stats.average_confidence_score * 100).toFixed(1)}%</div>
                </div>
                <div class="stat-item" style="grid-column: span 2;">
                    <div class="tag-label">Action Breakdown</div>
                    <pre>${JSON.stringify(stats.breakdown_by_action, null, 2)}</pre>
                </div>
                <div class="stat-item" style="grid-column: span 2;">
                    <div class="tag-label">Priority Breakdown</div>
                    <pre>${JSON.stringify(stats.breakdown_by_priority, null, 2)}</pre>
                </div>
            </div>
        `;
        document.getElementById('statsModal').classList.remove('hidden');
    } catch (e) {
        alert("Failed to fetch stats. Server running?");
    }
}

function closeStats() {
    document.getElementById('statsModal').classList.add('hidden');
}
