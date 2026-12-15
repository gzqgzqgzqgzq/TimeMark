<template>
  <div class="app">
    <div class="layout">
      <LeftPanel />
      <RightPanel />
    </div>

    <!-- Floating button: does not affect existing layout -->
    <button class="authFab" @click="authOpen = true" title="Open Auth Tester">
      Auth
    </button>

    <AuthTesterModal :open="authOpen" @close="authOpen = false" />

    <!-- Admin floating button + modal -->
    <button class="adminFab" @click="adminOpen = true" title="Open Admin Console">
      Admin
    </button>

    <AdminModal :open="adminOpen" @close="adminOpen = false" />
  </div>
</template>

<script setup>
import { provide, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

import LeftPanel from "../components/LeftPanel.vue";
import RightPanel from "../components/RightPanel.vue";
import AuthTesterModal from "../components/AuthTesterModal.vue";
import AdminModal from "../components/AdminModal.vue";
import { useTester } from "../composables/useTester";

// English: Create one tester instance per page load.
// The tester itself handles persistence of auth/session fields.
const tester = useTester();
provide("tester", tester);

const authOpen = ref(false);
const adminOpen = ref(false);

// --- Router <-> rightTab sync ---
// English: Make URL the source of truth for the active right panel tab on refresh.
// - Changing route updates tester.rightTab
// - Changing tester.rightTab updates route

const route = useRoute();
const router = useRouter();

function tabFromRoute(r) {
  const p = String(r?.path || "");
  if (p.startsWith("/stream")) return "stream";
  if (p.startsWith("/asset")) return "asset";
  return "last";
}

// Route -> state
watch(
  () => route.path,
  () => {
    const tab = tabFromRoute(route);
    if (!tester?.rightTab) return;
    if (tester.rightTab.value !== tab) tester.rightTab.value = tab;
  },
  { immediate: true }
);

// State -> route
watch(
  () => tester.rightTab?.value,
  (tab) => {
    const t = String(tab || "last");
    const want = t === "stream" ? "/stream" : t === "asset" ? "/asset" : "/last";
    if (route.path !== want) {
      // English: replace avoids filling browser history when tab auto-switches.
      // Preserve query-string (e.g. left panel tab) when switching right-panel routes.
      router.replace({
        path: want,
        query: { ...route.query },
      });
    }
  }
);
</script>

<style scoped>
.authFab {
  position: fixed;
  right: 18px;
  bottom: 18px;
  z-index: 9998;

  border: 1px solid rgba(0, 0, 0, 0.25);
  border-radius: 999px;
  padding: 10px 14px;

  background: rgba(59, 130, 246, 0.9);
  color: white;
  font-weight: 700;
  cursor: pointer;

  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.25);
}

.authFab:hover {
  filter: brightness(1.05);
}

.adminFab {
  position: fixed;
  right: 18px;
  bottom: 68px;
  z-index: 9998;

  border: 1px solid rgba(0, 0, 0, 0.25);
  border-radius: 999px;
  padding: 10px 14px;

  background: rgba(16, 185, 129, 0.92);
  color: white;
  font-weight: 800;
  cursor: pointer;

  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.25);
}

.adminFab:hover {
  filter: brightness(1.05);
}
</style>
