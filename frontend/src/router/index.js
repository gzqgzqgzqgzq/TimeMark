import { createRouter, createWebHashHistory } from "vue-router";
import { loadAuthSession } from "../utils/authPersist";

const MainView = () => import("../views/MainView.vue");

// Existing normal mode shell/pages
const AppShell = () => import("../layouts/AppShell.vue");
const DashboardPage = () => import("../views/app/DashboardPage.vue");
const CapturePage = () => import("../views/app/CapturePage.vue");
const OrganizePage = () => import("../views/app/OrganizePage.vue");
const SearchPage = () => import("../views/app/SearchPage.vue");
const MemoirPage = () => import("../views/app/MemoirPage.vue");
const AdminPage = () => import("../views/app/AdminPage.vue");
const PeoplePage = () => import("../views/app/PeoplePage.vue");
const LoginPage = () => import("../views/auth/LoginPage.vue");
const SignupPage = () => import("../views/auth/SignupPage.vue");

// New mode-select + elder mode
const ModeSelectPage = () => import("../views/mode/ModeSelectPage.vue");
const ElderShell = () => import("../layouts/ElderShell.vue");
const ElderHomePage = () => import("../views/elder/ElderHomePage.vue");
const ElderLoginPage = () => import("../views/elder/ElderLoginPage.vue");
const ElderUploadPage = () => import("../views/elder/ElderUploadPage.vue");
const ElderSearchPage = () => import("../views/elder/ElderSearchPage.vue");
const ElderStoryPage = () => import("../views/elder/ElderStoryPage.vue");
const ElderStoryDetailPage = () => import("../views/elder/ElderStoryDetailPage.vue");


function hasSavedSession() {
  const saved = loadAuthSession();
  if (!saved || typeof saved !== "object") return false;

  const token =
      String(saved.access_token || "").trim() ||
      String(saved.accessToken || "").trim();

  return !!token;
}

const routes = [
  { path: "/", name: "mode-select", component: ModeSelectPage },

  // Normal mode auth
  {
    path: "/login",
    name: "login",
    component: LoginPage,
    meta: { guestOnly: true, redirectIfAuthed: "/app" },
  },
  {
    path: "/signup",
    name: "signup",
    component: SignupPage,
    meta: { guestOnly: true, redirectIfAuthed: "/app" },
  },

  // The developer console is opt-in and excluded from normal builds.
  ...(import.meta.env.DEV && import.meta.env.VITE_ENABLE_TESTER === "true" ? [
    { path: "/last", name: "last", component: MainView, meta: { tab: "last" } },
    { path: "/stream", name: "stream", component: MainView, meta: { tab: "stream" } },
    { path: "/asset", name: "asset", component: MainView, meta: { tab: "asset" } },
  ] : []),

  // Normal mode app
  {
    path: "/app",
    component: AppShell,
    meta: { requiresAuth: true, authMode: "normal", loginPath: "/login" },
    children: [
      { path: "", name: "dashboard", component: DashboardPage },
      { path: "capture", name: "capture", component: CapturePage },
      { path: "organize", name: "organize", component: OrganizePage },
      { path: "search", name: "search", component: SearchPage },
      { path: "memoir", name: "memoir", component: MemoirPage },
      { path: "people", name: "people", component: PeoplePage },
      { path: "admin", name: "admin", component: AdminPage },
    ],
  },

  // Elder mode auth
  {
    path: "/elder/login",
    name: "elder-login",
    component: ElderLoginPage,
    meta: { guestOnly: true, redirectIfAuthed: "/elder/home" },
  },

  // Elder mode app
  {
    path: "/elder",
    component: ElderShell,
    meta: { requiresAuth: true, authMode: "elder", loginPath: "/elder/login" },
    children: [
      { path: "", redirect: "/elder/home" },
      { path: "home", name: "elder-home", component: ElderHomePage },
      { path: "upload", name: "elder-upload", component: ElderUploadPage },
      { path: "search", name: "elder-search", component: ElderSearchPage },
      { path: "story", name: "elder-story", component: ElderStoryPage },
      { path: "story/:id", name: "elder-story-detail", component: ElderStoryDetailPage },
    ],
  },

  { path: "/:pathMatch(.*)*", redirect: "/" },
];

export const router = createRouter({
  history: createWebHashHistory(),
  routes,
});

router.beforeEach((to) => {
  const authed = hasSavedSession();

  if (to.meta?.requiresAuth && !authed) {
    return String(to.meta?.loginPath || "/login");
  }

  if (to.meta?.guestOnly && authed) {
    return String(to.meta?.redirectIfAuthed || "/app");
  }

  return true;
});