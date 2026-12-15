<template>
  <section class="signup-page">
    <div class="signup-shell">
      <div class="hero-panel">
        <p class="eyebrow">TimeMark</p>
        <h1>Create your account</h1>
        <p class="hero-copy">
          Start a private family memory space for capturing stories, organising
          materials, and building a shared memoir together.
        </p>

        <ul class="hero-points">
          <li>Create a family space from the start, or join one later</li>
          <li>Keep voice, photo, and document memories together</li>
          <li>Continue in the workspace immediately after signing up</li>
        </ul>
      </div>

      <div class="form-panel">
        <div class="form-card">
          <div class="card-header">
            <p class="kicker">New account</p>
            <h2>Sign up</h2>
          </div>

          <form class="signup-form" @submit.prevent="handleSignup">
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
                autocomplete="new-password"
                placeholder="At least 6 characters"
                :disabled="submitting"
              />
            </label>

            <label class="field">
              <span>Confirm password</span>
              <input
                v-model="confirmPassword"
                :type="showPassword ? 'text' : 'password'"
                autocomplete="new-password"
                placeholder="Re-enter your password"
                :disabled="submitting"
              />
            </label>

            <label class="checkbox-row">
              <input v-model="createSpace" type="checkbox" :disabled="submitting" />
              <span>Create a family space now</span>
            </label>

            <label v-if="createSpace" class="field">
              <span>Family space name</span>
              <input
                v-model.trim="spaceName"
                type="text"
                autocomplete="off"
                placeholder="My Family"
                :disabled="submitting"
              />
            </label>

            <label class="field">
              <span>Join code</span>
              <input
                v-model.trim="joinCode"
                type="text"
                autocomplete="off"
                placeholder="Optional invite code"
                :disabled="submitting"
              />
            </label>

            <div v-if="error" class="alert alert-error">{{ error }}</div>
            <div v-else-if="statusText" class="alert alert-success">{{ statusText }}</div>

            <button class="btn-primary" type="submit" :disabled="submitting || !canSubmit">
              {{ submitting ? 'Creating account...' : 'Sign up' }}
            </button>
          </form>

          <div class="helper-block">
            <p>
              Already have an account?
              <RouterLink class="text-link inline" to="/login">Log in</RouterLink>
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
import { computed, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { apiListSpaces, apiLogin, apiRegister } from '../../apiContract'
import { normalizeAuthSession } from '../../contract/authNormalize'
import { saveAuthSession } from '../../utils/authPersist'
import { saveTesterState } from '../../utils/persist'

const router = useRouter()

const email = ref('')
const password = ref('')
const confirmPassword = ref('')
const showPassword = ref(false)
const createSpace = ref(true)
const spaceName = ref('My Family')
const joinCode = ref('')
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
  return (
    !!email.value.trim() &&
    !!password.value &&
    password.value.length >= 6 &&
    password.value === confirmPassword.value &&
    (!createSpace.value || !!spaceName.value.trim())
  )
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
  const fallback = err?.message || 'Sign up failed. Please try again.'

  if (typeof fallback !== 'string') return 'Sign up failed. Please try again.'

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
    access_token: accessToken,
    refresh_token: refreshToken,
    refresh_expires_at: refreshExpiresAt,
    active_space_id: activeSpaceId,
    spaces: Array.isArray(spaces) ? spaces : [],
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

async function ensureSessionFromRegister(registerResp) {
  const patch = normalizeAuthSession(registerResp || {})
  let accessToken = String(patch?.access_token || '').trim()
  let refreshToken = String(patch?.refresh_token || '').trim()
  let refreshExpiresAt = patch?.refresh_expires_at || ''
  let activeSpaceId = String(patch?.active_space_id || '').trim()

  if (!accessToken) {
    const loginResp = await apiLogin(cfgNoAuth(), {
      email: email.value.trim(),
      password: password.value,
    })
    const loginPatch = normalizeAuthSession(loginResp || {})
    accessToken = String(loginPatch?.access_token || '').trim()
    refreshToken = String(loginPatch?.refresh_token || '').trim()
    refreshExpiresAt = loginPatch?.refresh_expires_at || ''
    activeSpaceId = String(loginPatch?.active_space_id || '').trim() || activeSpaceId
  }

  if (!accessToken) {
    throw new Error('Sign up succeeded but no access token was returned.')
  }

  const spacesResult = await fetchSpaces(accessToken, activeSpaceId)

  persistSessions({
    accessToken,
    refreshToken,
    refreshExpiresAt,
    activeSpaceId: spacesResult.activeSpaceId,
    spaces: spacesResult.spaces,
  })
}

async function handleSignup() {
  if (submitting.value) return

  error.value = ''
  statusText.value = ''

  if (!email.value.trim()) {
    error.value = 'Please enter your email.'
    return
  }
  if (!password.value) {
    error.value = 'Please enter your password.'
    return
  }
  if (password.value.length < 6) {
    error.value = 'Password must be at least 6 characters long.'
    return
  }
  if (password.value !== confirmPassword.value) {
    error.value = 'The two password fields do not match.'
    return
  }
  if (createSpace.value && !spaceName.value.trim()) {
    error.value = 'Please enter a family space name, or turn off space creation.'
    return
  }

  submitting.value = true

  try {
    const registerResp = await apiRegister(cfgNoAuth(), {
      email: email.value.trim(),
      password: password.value,
      create_space: !!createSpace.value,
      space_name: createSpace.value ? spaceName.value.trim() : '',
      join_code: joinCode.value.trim() || null,
    })

    await ensureSessionFromRegister(registerResp)

    statusText.value = 'Account created successfully. Redirecting to your workspace...'
    await router.push('/app')
  } catch (err) {
    error.value = extractFriendlyError(err)
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.signup-page {
  min-height: 100vh;
  display: flex;
  align-items: stretch;
  justify-content: center;
  background:
    radial-gradient(circle at top left, rgba(47, 143, 113, 0.18), transparent 28%),
    radial-gradient(circle at bottom right, rgba(78, 167, 133, 0.18), transparent 24%),
    #f6f8fb;
}

.signup-shell {
  width: min(1120px, 100%);
  min-height: 100vh;
  display: grid;
  grid-template-columns: 1.05fr 0.95fr;
}

.hero-panel {
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 72px 56px;
  color: #0f172a;
}

.eyebrow {
  margin: 0 0 14px;
  font-size: 0.84rem;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: #1f6d56;
}

.hero-panel h1 {
  margin: 0;
  font-size: clamp(2.3rem, 4vw, 3.6rem);
  line-height: 1.05;
}

.hero-copy {
  margin: 20px 0 0;
  max-width: 560px;
  font-size: 1.05rem;
  line-height: 1.75;
  color: #475569;
}

.hero-points {
  margin: 28px 0 0;
  padding-left: 18px;
  display: grid;
  gap: 12px;
  color: #334155;
  line-height: 1.6;
}

.form-panel {
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 36px 28px;
}

.form-card {
  width: min(480px, 100%);
  padding: 28px;
  border: 1px solid rgba(148, 163, 184, 0.22);
  border-radius: 28px;
  background: rgba(255, 255, 255, 0.88);
  box-shadow: 0 24px 60px rgba(15, 23, 42, 0.08);
  backdrop-filter: blur(8px);
}

.card-header {
  margin-bottom: 22px;
}

.card-header h2 {
  margin: 0;
  font-size: 1.8rem;
  color: #0f172a;
}

.card-copy {
  margin: 10px 0 0;
  color: #64748b;
  line-height: 1.6;
}

.signup-form {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.checkbox-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.checkbox-row input {
  width: 16px;
  height: 16px;
}

.link-btn,
.text-link {
  border: none;
  background: transparent;
  padding: 0;
  color: #4ea785;
  font-weight: 700;
  cursor: pointer;
  text-decoration: none;
}

.text-link.inline {
  display: inline;
  margin-left: 6px;
}

.btn-primary {
  width: 100%;
  background: linear-gradient(135deg, #2f8f71 0%, #4ea785 100%);
  box-shadow: 0 14px 28px rgba(79, 70, 229, 0.18);
}

.btn-ghost {
  width: 100%;
}

.helper-block {
  margin-top: 22px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  color: #475569;
}

.helper-block p {
  margin: 0;
  line-height: 1.6;
}

.helper-actions {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

@media (max-width: 960px) {
  .signup-shell {
    grid-template-columns: 1fr;
  }

  .hero-panel {
    padding: 52px 28px 24px;
  }

  .form-panel {
    padding: 0 20px 32px;
  }
}

@media (max-width: 640px) {
  .hero-panel h1 {
    font-size: 2rem;
  }

  .hero-copy,
  .hero-points {
    font-size: 0.96rem;
  }

  .form-card {
    padding: 22px 18px;
    border-radius: 22px;
  }
}
</style>
