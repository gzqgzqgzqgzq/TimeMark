<template>
  <section class="elder-login-page">
    <div class="elder-login-card">
      <p class="elder-login-kicker">TimeMark</p>
      <h1>Elder Mode Sign In</h1>
      <p class="elder-login-subtitle">
        Sign in to upload materials, search memories, and use the story feature later.
      </p>

      <form class="elder-login-form" @submit.prevent="handleLogin">
        <label class="elder-field">
          <span>Email</span>
          <input
              v-model.trim="email"
              type="email"
              autocomplete="email"
              placeholder="Enter your email"
              :disabled="submitting"
          />
        </label>

        <label class="elder-field">
          <div class="elder-field-head">
            <span>Password</span>
            <button
                class="elder-link-btn"
                type="button"
                @click="showPassword = !showPassword"
            >
              {{ showPassword ? "Hide" : "Show" }}
            </button>
          </div>

          <input
              v-model="password"
              :type="showPassword ? 'text' : 'password'"
              autocomplete="current-password"
              placeholder="Enter your password"
              :disabled="submitting"
          />
        </label>

        <div v-if="error" class="elder-status error">
          {{ error }}
        </div>
        <div v-else-if="statusText" class="elder-status success">
          {{ statusText }}
        </div>

        <button
            class="elder-primary-btn"
            type="submit"
            :disabled="submitting || !canSubmit"
        >
          {{ submitting ? "Signing in..." : "Sign in" }}
        </button>
      </form>

      <div class="elder-helper-block">
        <RouterLink class="elder-secondary-btn" to="/">
          Back to mode selection
        </RouterLink>

        <div class="elder-helper-links">
          <span>Need the full interface?</span>
          <RouterLink class="elder-text-link" to="/login">
            Go to Normal Mode sign in
          </RouterLink>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { RouterLink, useRouter } from "vue-router";
import { apiListSpaces, apiLogin } from "../../apiContract";
import { normalizeAuthSession } from "../../contract/authNormalize";
import { loadAuthSession, saveAuthSession } from "../../utils/authPersist";
import { saveTesterState } from "../../utils/persist";

const router = useRouter();

const email = ref("");
const password = ref("");
const showPassword = ref(false);
const submitting = ref(false);
const error = ref("");
const statusText = ref("");

const apiPrefix = computed(() => {
  const raw = String(import.meta.env.VITE_API_PREFIX || "/v1").trim();
  if (!raw || raw === "/") return "";
  if (/^https?:\/\//i.test(raw)) return raw.replace(/\/+$/, "");
  const normalized = raw.replace(/\/+$/, "");
  return normalized.startsWith("/") ? normalized : `/${normalized}`;
});

const canSubmit = computed(() => {
  return !!email.value.trim() && !!password.value;
});

function normalizePrefix(input) {
  const raw = String(input || "").trim();
  if (!raw || raw === "/") return "";
  if (/^https?:\/\//i.test(raw)) return raw.replace(/\/+$/, "");
  const normalized = raw.replace(/\/+$/, "");
  return normalized.startsWith("/") ? normalized : `/${normalized}`;
}

function cfgNoAuth() {
  return {
    apiPrefix: apiPrefix.value,
  };
}

function cfgAuth(accessToken, spaceId = "") {
  return {
    apiPrefix: apiPrefix.value,
    apiKeyHeader: accessToken ? "Authorization" : "",
    apiKey: accessToken ? `Bearer ${accessToken}` : "",
    spaceId: spaceId || "",
  };
}

function extractFriendlyError(err) {
  const fallback = err?.message || "Sign in failed. Please try again.";

  if (typeof fallback !== "string") return "Sign in failed. Please try again.";

  try {
    const parsed = JSON.parse(fallback);
    if (typeof parsed?.detail === "string") return parsed.detail;
    if (typeof parsed?.message === "string") return parsed.message;
    if (Array.isArray(parsed?.detail)) {
      return parsed.detail.map((x) => x?.msg).filter(Boolean).join("; ") || fallback;
    }
  } catch {
    // Keep original string if not JSON
  }

  return fallback;
}

function normalizeSpaces(resp) {
  const arr = resp?.results || resp?.spaces || resp?.items || [];
  if (!Array.isArray(arr)) return [];

  return arr
      .map((x) => ({
        space_id: String(x?.space_id || x?.id || "").trim(),
        name: String(x?.name || x?.title || x?.space_id || x?.id || "").trim(),
        role: x?.role || x?.member_role || null,
      }))
      .filter((x) => !!x.space_id);
}

async function fetchSpaces(accessToken, currentSpaceId = "") {
  try {
    const resp = await apiListSpaces(cfgAuth(accessToken, currentSpaceId || ""));
    const spaces = normalizeSpaces(resp);
    const activeSpaceId =
        String(resp?.active_space_id || "").trim() ||
        String(resp?.space_id || "").trim() ||
        String(currentSpaceId || "").trim() ||
        String(spaces?.[0]?.space_id || "").trim();

    return {
      activeSpaceId,
      spaces,
    };
  } catch {
    return {
      activeSpaceId: String(currentSpaceId || "").trim(),
      spaces: [],
    };
  }
}

function persistSessions({
                           accessToken,
                           refreshToken,
                           refreshExpiresAt,
                           activeSpaceId,
                           spaces,
                         }) {
  const normalizedPrefix = normalizePrefix(apiPrefix.value || "/v1") || "/v1";

  saveAuthSession({
    apiPrefixLocal: normalizedPrefix,
    access_token: accessToken,
    refresh_token: refreshToken,
    refresh_expires_at: refreshExpiresAt,
    active_space_id: activeSpaceId,
    spaces: Array.isArray(spaces) ? spaces : [],
    pickedSpaceId: activeSpaceId,
    email: email.value.trim(),
  });

  saveTesterState({
    apiPrefix: normalizedPrefix,
    apiKeyHeader: accessToken ? "Authorization" : "",
    apiKey: accessToken ? `Bearer ${accessToken}` : "",
    spaceId: activeSpaceId || "",
    spacesList: Array.isArray(spaces) ? spaces : [],
  });
}

async function handleLogin() {
  if (!canSubmit.value || submitting.value) return;

  submitting.value = true;
  error.value = "";
  statusText.value = "";

  try {
    const resp = await apiLogin(cfgNoAuth(), {
      email: email.value.trim(),
      password: password.value,
    });

    const patch = normalizeAuthSession(resp || {});
    const accessToken = String(patch?.access_token || "").trim();
    const refreshToken = String(patch?.refresh_token || "").trim();
    const refreshExpiresAt = patch?.refresh_expires_at || "";

    if (!accessToken) {
      throw new Error("Sign-in succeeded, but the server did not return an access token.");
    }

    const { activeSpaceId, spaces } = await fetchSpaces(
        accessToken,
        String(patch?.active_space_id || "").trim()
    );

    persistSessions({
      accessToken,
      refreshToken,
      refreshExpiresAt,
      activeSpaceId,
      spaces,
    });

    statusText.value = "Sign-in successful. Opening Elder Mode...";
    await router.push("/elder/home");
  } catch (err) {
    error.value = extractFriendlyError(err);
  } finally {
    submitting.value = false;
  }
}

onMounted(() => {
  const saved = loadAuthSession();
  if (!saved) return;

  if (saved?.access_token || saved?.accessToken) {
    statusText.value = "A previous sign-in session was found on this device.";
  }

  if (saved?.email && !email.value) {
    email.value = saved.email;
  }
});
</script>

<style scoped>
.elder-login-page {
  min-height: 100vh;
  display: grid;
  place-items: center;
  padding: 24px;
  background:
      radial-gradient(circle at top left, rgba(245, 212, 183, 0.32), transparent 28%),
      radial-gradient(circle at 85% 12%, rgba(182, 226, 210, 0.4), transparent 24%),
      linear-gradient(180deg, #fcfbf8 0%, #f7f6f2 38%, #f4f6f2 100%);
}

.elder-login-card {
  width: min(720px, 100%);
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid rgba(24, 50, 44, 0.08);
  border-radius: 28px;
  padding: 36px 24px;
  box-shadow: 0 24px 70px rgba(20, 42, 35, 0.10);
  backdrop-filter: blur(12px);
}

.elder-login-kicker {
  margin: 0 0 8px;
  color: #1f6d56;
  font-size: 16px;
  font-weight: 800;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

h1 {
  margin: 0;
  font-size: clamp(34px, 5vw, 46px);
  color: #18322c;
  line-height: 1.15;
}

.elder-login-subtitle {
  margin: 14px 0 0;
  font-size: 20px;
  line-height: 1.8;
  color: #55746c;
}

.elder-login-form {
  margin-top: 26px;
  display: grid;
  gap: 18px;
}

.elder-field {
  display: grid;
  gap: 10px;
}

.elder-field span {
  font-size: 20px;
  font-weight: 800;
  color: #18322c;
}

.elder-field input {
  width: 100%;
  box-sizing: border-box;
  min-height: 60px;
  border: 2px solid rgba(24, 50, 44, 0.12);
  border-radius: 18px;
  padding: 0 18px;
  font-size: 20px;
  color: #18322c;
  background: rgba(255, 255, 255, 0.88);
  transition: border-color 0.15s ease, box-shadow 0.15s ease;
}

.elder-field input:focus {
  outline: none;
  border-color: #2f8f71;
  box-shadow: 0 0 0 5px rgba(47, 143, 113, 0.12);
}

.elder-field-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.elder-link-btn {
  border: none;
  background: transparent;
  color: #2f8f71;
  font-size: 17px;
  font-weight: 800;
  cursor: pointer;
  padding: 0;
}

.elder-status {
  border-radius: 18px;
  padding: 14px 16px;
  font-size: 18px;
  line-height: 1.6;
}

.elder-status.error {
  background: #fef2f2;
  color: #b91c1c;
  border: 1px solid #fecaca;
}

.elder-status.success {
  background: #dff1ea;
  color: #1f6d56;
  border: 1px solid #a7d7c5;
}

.elder-primary-btn,
.elder-secondary-btn {
  min-height: 60px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 18px;
  font-size: 20px;
  font-weight: 800;
  text-decoration: none;
  transition: transform 0.15s ease, box-shadow 0.15s ease, background 0.15s ease;
}

.elder-primary-btn {
  border: none;
  background: linear-gradient(135deg, #2f8f71, #4ea785);
  color: #ffffff;
  cursor: pointer;
  box-shadow: 0 14px 28px rgba(47, 143, 113, 0.23);
}

.elder-primary-btn:hover {
  box-shadow: 0 18px 36px rgba(47, 143, 113, 0.28);
  transform: translateY(-1px);
}

.elder-primary-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
  transform: none;
}

.elder-helper-block {
  margin-top: 22px;
  display: grid;
  gap: 14px;
}

.elder-secondary-btn {
  background: rgba(255, 255, 255, 0.88);
  color: #18322c;
  border: 1px solid rgba(24, 50, 44, 0.08);
}

.elder-helper-links {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  justify-content: center;
  font-size: 17px;
  color: #55746c;
}

.elder-text-link {
  color: #2f8f71;
  font-weight: 800;
}

@media (max-width: 640px) {
  .elder-login-page {
    padding: 16px;
  }

  .elder-login-card {
    padding: 26px 18px;
  }

  .elder-field span,
  .elder-helper-links,
  .elder-link-btn {
    font-size: 18px;
  }

  .elder-field input,
  .elder-primary-btn,
  .elder-secondary-btn,
  .elder-status {
    font-size: 18px;
  }
}
</style>