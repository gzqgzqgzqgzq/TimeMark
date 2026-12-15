<template>
  <main class="left">
    <LeftPanelTabs :tabs="tabs" :activeKey="activeKey" @select="selectTab" />

    <ConfigCard />

    <component :is="activeComponent" />
  </main>
</template>

<script setup>
import { computed } from "vue";
import { useRoute, useRouter } from "vue-router";

import LeftPanelTabs from "./leftpanel/LeftPanelTabs.vue";
import ConfigCard from "./leftpanel/cards/ConfigCard.vue";

import AllPage from "./leftpanel/pages/AllPage.vue";
import QueryPage from "./leftpanel/pages/QueryPage.vue";
import SpeechPage from "./leftpanel/pages/SpeechPage.vue";
import AssetsPage from "./leftpanel/pages/AssetsPage.vue";
import FacesPeoplePage from "./leftpanel/pages/FacesPeoplePage.vue";
import AdminPage from "./leftpanel/pages/AdminPage.vue";

const router = useRouter();
const route = useRoute();

const tabs = [
  { key: "all", label: "All" },
  { key: "query", label: "Query" },
  { key: "speech", label: "Speech" },
  { key: "assets", label: "Doc&Asset" },
  { key: "faces", label: "Faces & People" },
  { key: "admin", label: "Admin" },
];

const pageMap = {
  all: AllPage,
  query: QueryPage,
  speech: SpeechPage,
  assets: AssetsPage,
  faces: FacesPeoplePage,
  admin: AdminPage,
};

const activeKey = computed(() => {
  const raw = String(route.query.lp || "all");
  // Backward compatible: merge "ingest" into "assets".
  const key = raw === "ingest" ? "assets" : raw;
  return pageMap[key] ? key : "all";
});

const activeComponent = computed(() => pageMap[activeKey.value] || AllPage);

function selectTab(key) {
  // Keep the existing right-panel route path (/last, /stream, /asset) intact.
  // Only update the left-panel tab in query-string.
  router.replace({
    path: route.path,
    query: { ...route.query, lp: key },
  });
}
</script>
