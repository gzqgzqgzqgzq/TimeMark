// Simple localStorage persistence for the tester UI.
// English-only comments per user's preference.

const KEY = "rag_tester_state_v1";

export function loadTesterState() {
    try {
        const raw = localStorage.getItem(KEY);
        if (!raw) return null;
        const obj = JSON.parse(raw);
        if (!obj || typeof obj !== "object") return null;
        return obj;
    } catch {
        return null;
    }
}

export function saveTesterState(state) {
    try {
        localStorage.setItem(KEY, JSON.stringify(state || {}));
    } catch {
        // ignore quota / disabled storage
    }
}

export function clearTesterState() {
    try {
        localStorage.removeItem(KEY);
    } catch {
        // ignore
    }
}
