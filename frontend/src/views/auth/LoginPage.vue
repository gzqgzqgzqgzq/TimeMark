<template>
  <section class="login-page">
    <div class="login-shell">
      <div class="hero-panel">
        <p class="eyebrow">TimeMark</p>
        <h1>Welcome back</h1>
        <p class="hero-copy">
          Sign in to access your family memory space, continue editing stories,
          and collaborate with invited family members.
        </p>

        <ul class="hero-points">
          <li>Voice, photo, and document memories in one place</li>
          <li>Search with evidence-backed results</li>
          <li>Collaborate safely inside shared family spaces</li>
        </ul>
      </div>

      <div class="form-panel">
        <div class="form-card">
          <div class="card-header">
            <p class="kicker">Account access</p>
            <h2>Log in</h2>
          </div>

          <form class="login-form" @submit.prevent="handleLogin">
            <label class="field">
              <span>Email</span>
              <input
                v-model.trim="email"
                type="email"
                autocomplete="email"
                placeholder="u@example.com"
                :disabled="submitting"
              />
            </label>

            <label class="field">
              <div class="field-head">
                <span>Password</span>
                <button
                  class="link-btn"
                  type="button"
                  @click="showPassword = !showPassword"
                >
                  {{ showPassword ? 'Hide' : 'Show' }}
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

            <div v-if="error" class="alert alert-error">{{ error }}</div>
            <div v-else-if="statusText" class="alert alert-success">{{ statusText }}</div>

            <button class="btn-primary" type="submit" :disabled="submitting || !canSubmit">
              {{ submitting ? 'Signing in...' : 'Log in' }}
            </button>
          </form>

          <div class="helper-block">
            <p>
              Need to create an account?
              <RouterLink class="text-link inline" to="/signup">Sign up</RouterLink>
            </p>
            <div class="helper-actions">
              <RouterLink class="text-link" to="/">Back to mode selection</RouterLink>
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { apiListSpaces, apiLogin } from '../../apiContract'
import { normalizeAuthSession } from '../../contract/authNormalize'
import { loadAuthSession, saveAuthSession } from '../../utils/authPersist'
import { saveTesterState } from '../../utils/persist'

const router = useRouter()

const email = ref('')
const password = ref('')
const showPassword = ref(false)
const submitting = ref(false)
const error = ref('')
const statusText = ref('')

const apiPrefix = computed(() => {
  const raw = String(import.meta.env.VITE_API_PREFIX || '/v1').trim()
  if (!raw || raw === '/') return ''
  if (/^https?:\/\//i.test(raw)) return raw.replace(/\/+$/, '')
  const normalized = raw.replace(/\/+$/, '')
  return normalized.startsWith('/') ? normalized : `/${normalized}`
})

const canSubmit = computed(() => {
  return !!email.value.trim() && !!password.value
})

function normalizePrefix(input) {
  const raw = String(input || '').trim()
  if (!raw || raw === '/') return ''
  if (/^https?:\/\//i.test(raw)) return raw.replace(/\/+$/, '')
  const normalized = raw.replace(/\/+$/, '')
  return normalized.startsWith('/') ? normalized : `/${normalized}`
}

function cfgNoAuth() {
  return {
    apiPrefix: apiPrefix.value,
  }
}

function cfgAuth(accessToken, spaceId = '') {
  return {
    apiPrefix: apiPrefix.value,
    apiKeyHeader: accessToken ? 'Authorization' : '',
    apiKey: accessToken ? `Bearer ${accessToken}` : '',
    spaceId: spaceId || '',
  }
}

function extractFriendlyError(err) {
  const fallback = err?.message || 'Login failed. Please try again.'

  if (typeof fallback !== 'string') return 'Login failed. Please try again.'

  try {
    const parsed = JSON.parse(fallback)
    if (typeof parsed?.detail === 'string') return parsed.detail
    if (typeof parsed?.message === 'string') return parsed.message
    if (Array.isArray(parsed?.detail)) {
      return parsed.detail.map((x) => x?.msg).filter(Boolean).join('; ') || fallback
    }
  } catch {
    // Keep original string when message is not JSON.
  }

  return fallback
}

function normalizeSpaces(resp) {
  const arr = resp?.results || resp?.spaces || resp?.items || []
  if (!Array.isArray(arr)) return []

  return arr
    .map((x) => ({
      space_id: String(x?.space_id || x?.id || '').trim(),
      name: String(x?.name || x?.title || x?.space_id || x?.id || '').trim(),
      role: x?.role || x?.member_role || null,
    }))
    .filter((x) => !!x.space_id)
}

async function fetchSpaces(accessToken, currentSpaceId = '') {
  try {
    const resp = await apiListSpaces(cfgAuth(accessToken, currentSpaceId || ''))
    const spaces = normalizeSpaces(resp)
    const activeSpaceId =
      String(resp?.active_space_id || '').trim() ||
      String(resp?.space_id || '').trim() ||
      String(currentSpaceId || '').trim() ||
      String(spaces?.[0]?.space_id || '').trim()

    return {
      activeSpaceId,
      spaces,
    }
  } catch {
    return {
      activeSpaceId: String(currentSpaceId || '').trim(),
      spaces: [],
    }
  }
}

function persistSessions({ accessToken, refreshToken, refreshExpiresAt, activeSpaceId, spaces }) {
  const normalizedPrefix = normalizePrefix(apiPrefix.value || '/v1') || '/v1'

  saveAuthSession({
    apiPrefixLocal: normalizedPrefix,

    // 统一成 authNormalize / AppShell 使用的字段名
    access_token: accessToken,
    refresh_token: refreshToken,
    refresh_expires_at: refreshExpiresAt,
    active_space_id: activeSpaceId,
    spaces: Array.isArray(spaces) ? spaces : [],

    // 这些兼容字段可以保留
    pickedSpaceId: activeSpaceId,
    email: email.value.trim(),
  })

  saveTesterState({
    apiPrefix: normalizedPrefix,
    apiKeyHeader: accessToken ? 'Authorization' : '',
    apiKey: accessToken ? `Bearer ${accessToken}` : '',
    spaceId: activeSpaceId || '',
    spacesList: Array.isArray(spaces) ? spaces : [],
  })
}

async function handleLogin() {
  if (!canSubmit.value || submitting.value) return

  submitting.value = true
  error.value = ''
  statusText.value = ''

  try {
    const resp = await apiLogin(cfgNoAuth(), {
      email: email.value.trim(),
      password: password.value,
    })

    const patch = normalizeAuthSession(resp || {})
    const accessToken = String(patch?.access_token || '').trim()
    const refreshToken = String(patch?.refresh_token || '').trim()
    const refreshExpiresAt = patch?.refresh_expires_at || ''

    if (!accessToken) {
      throw new Error('Login succeeded but no access token was returned.')
    }

    const { activeSpaceId, spaces } = await fetchSpaces(
      accessToken,
      String(patch?.active_space_id || '').trim()
    )

    persistSessions({
      accessToken,
      refreshToken,
      refreshExpiresAt,
      activeSpaceId,
      spaces,
    })

    statusText.value = 'Login successful. Redirecting to your workspace...'
    await router.push('/app')
  } catch (err) {
    error.value = extractFriendlyError(err)
  } finally {
    submitting.value = false
  }
}

onMounted(() => {
  const saved = loadAuthSession()
  if (!saved) return

  if (saved?.accessToken) {
    statusText.value = 'Existing session found on this device.'
  }

  if (saved?.email && !email.value) {
    email.value = saved.email
  }
})
</script>

<style scoped>
.login-page {
  min-height: 100vh;
  background:
    radial-gradient(circle at top left, rgba(47, 143, 113, 0.16), transparent 32%),
    radial-gradient(circle at bottom right, rgba(78, 167, 133, 0.18), transparent 28%),
    #f6f8fb;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 28px;
  box-sizing: border-box;
}

.login-shell {
  width: min(1120px, 100%);
  min-height: 680px;
  display: grid;
  grid-template-columns: 1.1fr 0.95fr;
  background: rgba(255, 255, 255, 0.9);
  border: 1px solid rgba(226, 232, 240, 0.95);
  border-radius: 28px;
  overflow: hidden;
  box-shadow: 0 24px 70px rgba(15, 23, 42, 0.12);
}

.hero-panel {
  padding: 56px 48px;
  background: linear-gradient(180deg, #18322c 0%, #1a3a2e 100%);
  color: #f8fafc;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.eyebrow {
  margin: 0 0 12px;
  font-size: 0.84rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #a7d7c5;
}

.hero-panel h1 {
  margin: 0;
  font-size: clamp(2rem, 4vw, 3rem);
  line-height: 1.08;
}

.hero-copy {
  margin: 18px 0 0;
  font-size: 1rem;
  line-height: 1.7;
  color: #cbd5e1;
  max-width: 560px;
}

.hero-points {
  margin: 28px 0 0;
  padding: 0;
  list-style: none;
  display: grid;
  gap: 14px;
}

.hero-points li {
  position: relative;
  padding-left: 20px;
  color: #e2e8f0;
  line-height: 1.55;
}

.hero-points li::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0.6em;
  width: 8px;
  height: 8px;
  border-radius: 999px;
  background: linear-gradient(135deg, #4ea785 0%, #2f8f71 100%);
}

.form-panel {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px 32px;
}

.form-card {
  width: min(460px, 100%);
  background: rgba(255, 255, 255, 0.96);
  border: 1px solid #e2e8f0;
  border-radius: 24px;
  padding: 28px;
  box-shadow: 0 18px 36px rgba(15, 23, 42, 0.08);
}

.card-header {
  margin-bottom: 24px;
  text-align: center;
}

.card-header h2 {
  margin: 0;
  font-size: 1.8rem;
  color: #18322c;
}

.card-copy {
  margin: 10px 0 0;
  color: #64748b;
  line-height: 1.6;
}

.login-form {
  display: grid;
  gap: 16px;
}

.field-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.link-btn {
  border: none;
  background: transparent;
  color: #2f8f71;
  font-weight: 700;
  cursor: pointer;
  padding: 0;
}

.helper-block {
  margin-top: 22px;
  padding-top: 18px;
  border-top: 1px solid #e2e8f0;
}

.helper-block p {
  margin: 0;
  color: #334155;
  line-height: 1.6;
}

.muted {
  color: #64748b;
}

.helper-actions {
  margin-top: 14px;
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  align-items: center;
}

.text-link {
  color: #2f8f71;
  text-decoration: none;
  font-weight: 700;
}

@media (max-width: 960px) {
  .login-shell {
    grid-template-columns: 1fr;
  }

  .hero-panel {
    padding: 40px 28px;
  }

  .form-panel {
    padding: 24px;
  }
}

@media (max-width: 640px) {
  .login-page {
    padding: 16px;
  }

  .hero-panel,
  .form-panel {
    padding: 22px;
  }

  .form-card {
    padding: 22px;
  }

  .btn-primary,
  .btn-ghost {
    width: 100%;
  }

  .helper-actions {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
