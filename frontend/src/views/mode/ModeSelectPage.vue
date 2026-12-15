<script setup>
import timeMarkIcon from '../../assets/TimeMark.png'

import heroFamily from '../../assets/hero/hero-family-main.png'
import captureVoice from '../../assets/hero/section-capture-voice.png'
import organizeTimeline from '../../assets/hero/section-organize-timeline.png'
import searchMemory from '../../assets/hero/section-search-memory.png'
import createMemoir from '../../assets/hero/section-create-memoir.png'
import familySupport from '../../assets/hero/section-family-support.png'
import finalCtaImage from '../../assets/hero/final-cta-family.png'

const modeCards = [
  {
    key: 'elder',
    title: 'Elder Mode',
    description:
        'Larger text, simpler actions, and easier access to upload and search.',
    detail:
        'Best for older adults who want a calmer, clearer, and more guided experience.',
    route: '/elder/login',
    cta: 'Enter Elder Mode',
    recommended: true,
    points: ['Larger text', 'Simpler steps', 'Faster access to upload and search'],
  },
  {
    key: 'normal',
    title: 'Normal Mode',
    description:
        'Full-featured interface for daily management and editing.',
    detail:
        'Best for family members, assistants, or users who want the full workflow and management tools.',
    route: '/login',
    cta: 'Enter Normal Mode',
    recommended: false,
    points: ['Full management view', 'Editing and organization', 'More advanced controls'],
  },
]

const features = [
  {
    eyebrow: 'Capture',
    title: 'Collect memories in a natural way',
    text: 'TimeMark helps older adults and families capture life stories through voice, photos, and documents, instead of forcing them into complex digital workflows.',
    points: [
      'Voice-first story capture',
      'Photo and document upload',
      'Friendly guided interaction',
    ],
    image: captureVoice,
  },
  {
    eyebrow: 'Organise',
    title: 'Turn scattered materials into structured memories',
    text: 'Memories can be organized into timeline-style information with people, places, and event clues, making later review and editing much easier.',
    points: [
      'Timeline-oriented organization',
      'People, places, and events',
      'Family-assisted correction and editing',
    ],
    image: organizeTimeline,
  },
  {
    eyebrow: 'Search',
    title: 'Find grounded answers with supporting evidence',
    text: 'Memory search is designed to return meaningful results with evidence, so users can trace where an answer came from instead of relying on unsupported AI text.',
    points: [
      'Evidence-backed memory search',
      'Better trust and transparency',
      'Useful across large collections of materials',
    ],
    image: searchMemory,
  },
  {
    eyebrow: 'Create',
    title: 'Build editable stories and memoir drafts',
    text: 'Captured memories can be turned into readable drafts for digital sharing and printing, while staying connected to the original materials and family review process.',
    points: [
      'Editable story drafts',
      'Memoir-style output',
      'Designed for sharing and printing',
    ],
    image: createMemoir,
  },
]

const workflow = [
  {
    number: '01',
    title: 'Upload or record',
    text: 'Start with audio, photos, or documents.',
  },
  {
    number: '02',
    title: 'AI helps structure',
    text: 'Memories are organized into searchable information.',
  },
  {
    number: '03',
    title: 'Search with evidence',
    text: 'Find grounded answers and related memory materials.',
  },
  {
    number: '04',
    title: 'Create a story',
    text: 'Turn selected memories into an editable story or memoir draft.',
  },
]

function scrollToId(id) {
  const el = document.getElementById(id)
  if (el) {
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    el.scrollIntoView({ behavior: reducedMotion ? 'instant' : 'smooth', block: 'start' })
  }
}
</script>

<template>
  <div class="tm-landing">
    <header class="topbar">
      <div class="brand">
        <div class="brand-mark">
          <img :src="timeMarkIcon" alt="TimeMark logo" />
        </div>
        <span>TimeMark</span>
      </div>

      <nav class="topnav">
        <a href="#features" @click.prevent="scrollToId('features')">Features</a>
        <a href="#choose-mode" @click.prevent="scrollToId('choose-mode')">Choose Mode</a>
        <a href="#workflow" @click.prevent="scrollToId('workflow')">Workflow</a>
      </nav>

      <div class="top-actions">
        <RouterLink class="btn btn-ghost router-btn" to="/login">Log in</RouterLink>
        <RouterLink class="btn btn-primary router-btn" to="/signup">Sign up</RouterLink>
      </div>
    </header>

    <section class="hero section-shell">
      <div class="hero-copy">
        <p class="eyebrow">Preserve stories with dignity</p>
        <h1>
          A warm digital home
          <span>for family memories</span>
        </h1>
        <p class="hero-text">
          Record a voice note, add a photo, or save a family story.
          Find the original memory behind each answer and turn the moments
          you choose into a shared memoir.
        </p>

        <div class="hero-actions">
          <button class="btn btn-primary btn-lg" @click="scrollToId('choose-mode')">
            Choose Your Mode
          </button>
          <button class="btn btn-secondary btn-lg" @click="scrollToId('features')">
            Explore Features
          </button>
        </div>

        <div class="hero-metrics">
          <div class="metric-card">
            <strong>Capture</strong>
            <span>Collect photos and voice notes</span>
          </div>
          <div class="metric-card">
            <strong>Search</strong>
            <span>Trace answers to their sources</span>
          </div>
          <div class="metric-card">
            <strong>Create</strong>
            <span>Edit stories with your family</span>
          </div>
        </div>
      </div>

      <div class="hero-visual">
        <div class="hero-photo-wrap">
          <img
              :src="heroFamily"
              alt="Older adult and family reviewing memories together"
              class="hero-main-photo"
          />

          <div class="floating-card card-a">
            <div class="floating-label">Voice story</div>
            <div class="floating-title">
              “What do you remember about the house you grew up in?”
            </div>
          </div>

          <div class="floating-card card-b">
            <div class="floating-label">Memory search</div>
            <div class="floating-title">
              Find the photo behind a family story.
            </div>
          </div>
        </div>

      </div>
    </section>

    <section class="intro-band">
      <div class="intro-band-inner section-shell">
        <div class="intro-col">
          <p class="mini-label">Why this product</p>
          <h2>Keep each memory with its story.</h2>
        </div>

        <div class="intro-col intro-text-col">
          <p>
            Families already have old photos, recordings, and documents.
            The real challenge is that these materials are fragmented, hard to search,
            and difficult to turn into a coherent story. TimeMark gives them structure,
            context, and a path toward preservation.
          </p>
        </div>
      </div>
    </section>

    <section id="choose-mode" class="mode-section">
      <div class="section-shell">
        <div class="section-heading center">
          <p class="eyebrow">Choose your experience</p>
          <h2>Two ways to enter TimeMark</h2>
          <p>
            Select the interface that fits the user and the situation best.
          </p>
        </div>

        <div class="mode-grid">
          <article
              v-for="mode in modeCards"
              :key="mode.key"
              class="mode-card"
              :class="{ recommended: mode.recommended }"
          >
            <div class="mode-card-top">
              <span v-if="mode.recommended" class="mode-badge">Recommended for seniors</span>
              <span v-else class="mode-badge muted">For family and assistants</span>
            </div>

            <div class="mode-icon" :class="mode.key">
              <svg
                  v-if="mode.key === 'elder'"
                  width="30"
                  height="30"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.6"
                  stroke-linecap="round"
                  stroke-linejoin="round"
              >
                <path d="M20.84 4.61a5.5 5.5 0 00-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 00-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 000-7.78z"/>
              </svg>

              <svg
                  v-else
                  width="30"
                  height="30"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  stroke-width="1.6"
                  stroke-linecap="round"
                  stroke-linejoin="round"
              >
                <rect x="2" y="3" width="20" height="14" rx="2" ry="2"/>
                <line x1="8" y1="21" x2="16" y2="21"/>
                <line x1="12" y1="17" x2="12" y2="21"/>
              </svg>
            </div>

            <h3>{{ mode.title }}</h3>
            <p class="mode-desc">{{ mode.description }}</p>
            <p class="mode-detail">{{ mode.detail }}</p>

            <ul class="mode-points">
              <li v-for="point in mode.points" :key="point">{{ point }}</li>
            </ul>

            <RouterLink
                class="mode-button"
                :class="{ primary: mode.recommended }"
                :to="mode.route"
            >
              {{ mode.cta }}
            </RouterLink>
          </article>
        </div>
      </div>
    </section>

    <section id="features" class="feature-stack">
      <div
          v-for="(feature, index) in features"
          :key="feature.title"
          class="feature-row section-shell"
          :class="{ reverse: index % 2 === 1 }"
      >
        <div class="feature-image-wrap">
          <img loading="lazy" :src="feature.image" :alt="feature.title" class="feature-image" />
        </div>

        <div class="feature-copy">
          <p class="eyebrow">{{ feature.eyebrow }}</p>
          <h2>{{ feature.title }}</h2>
          <p class="feature-text">{{ feature.text }}</p>

          <ul class="feature-points">
            <li v-for="point in feature.points" :key="point">{{ point }}</li>
          </ul>
        </div>
      </div>
    </section>

    <section class="split-highlight section-shell">
      <div class="split-card split-copy">
        <p class="eyebrow">Family-centered design</p>
        <h2>Built for older adults, but helpful for the whole family</h2>
        <p>
          TimeMark is designed to support both self-use and assisted use.
          Older adults can interact through a calmer experience, while family
          members can help organize, review, and preserve memories in a more structured way.
        </p>

        <div class="bullet-grid">
          <div class="bullet-item">
            <span class="bullet-dot"></span>
            <span>Elder-friendly interaction patterns</span>
          </div>
          <div class="bullet-item">
            <span class="bullet-dot"></span>
            <span>Family-assisted editing and organization</span>
          </div>
          <div class="bullet-item">
            <span class="bullet-dot"></span>
            <span>Evidence-backed search for better trust</span>
          </div>
          <div class="bullet-item">
            <span class="bullet-dot"></span>
            <span>Story and memoir creation from real materials</span>
          </div>
        </div>
      </div>

      <div class="split-card split-image">
        <img
            loading="lazy" :src="familySupport"
            alt="Family members helping organize memories together"
        />
      </div>
    </section>

    <section id="workflow" class="workflow-section">
      <div class="section-shell">
        <div class="section-heading center">
          <p class="eyebrow">Workflow</p>
          <h2>From memory collection to story creation</h2>
          <p>
            A simple flow that explains how TimeMark works across both modes.
          </p>
        </div>

        <div class="workflow-grid">
          <article
              v-for="step in workflow"
              :key="step.number"
              class="workflow-card"
          >
            <div class="workflow-number">{{ step.number }}</div>
            <h3>{{ step.title }}</h3>
            <p>{{ step.text }}</p>
          </article>
        </div>
      </div>
    </section>

    <section class="evidence-banner">
      <div class="section-shell evidence-inner">
        <div class="evidence-copy">
          <p class="eyebrow">Trust matters</p>
          <h2>AI support should not erase where a memory came from</h2>
          <p>
            TimeMark emphasizes evidence-backed retrieval so that answers and
            drafted stories stay connected to the original family materials.
            That makes the experience easier to trust, review, and refine.
          </p>
        </div>

        <div class="evidence-panel">
          <div class="evidence-answer">
            “When was this family photo taken?”
          </div>
          <div class="evidence-source">
            Result: a grounded answer appears together with the supporting memory source.
          </div>
        </div>
      </div>
    </section>

    <section class="final-cta section-shell">
      <div class="final-cta-copy">
        <p class="eyebrow">Start with the right mode</p>
        <h2>Choose the experience that best fits your user</h2>
        <p>
          Use Elder Mode for a simpler and calmer journey, or use Normal Mode
          for full management, editing, and organization tools.
        </p>

        <div class="hero-actions">
          <RouterLink class="btn btn-primary btn-lg router-btn" to="/elder/login">
            Enter Elder Mode
          </RouterLink>
          <RouterLink class="btn btn-secondary btn-lg router-btn" to="/login">
            Enter Normal Mode
          </RouterLink>
        </div>
      </div>

      <div class="final-cta-image-wrap">
        <img
            loading="lazy" :src="finalCtaImage"
            alt="Warm family memory moment"
            class="final-cta-image"
        />
      </div>
    </section>
  </div>
</template>

<style scoped>
.tm-landing {
  --bg: #f7f6f2;
  --surface: rgba(255, 255, 255, 0.82);
  --surface-strong: #ffffff;
  --text: #18322c;
  --muted: #55746c;
  --line: rgba(24, 50, 44, 0.08);
  --primary: #2f8f71;
  --primary-deep: #1f6d56;
  --accent: #eea76a;
  --accent-soft: #f8e3d2;
  --mint-soft: #dff1ea;
  --blue-soft: #e9f1ff;
  --shadow-lg: 0 24px 70px rgba(20, 42, 35, 0.10);
  --shadow-md: 0 14px 36px rgba(20, 42, 35, 0.08);

  min-height: 100vh;
  background:
      radial-gradient(circle at top left, rgba(245, 212, 183, 0.38), transparent 28%),
      radial-gradient(circle at 85% 12%, rgba(182, 226, 210, 0.45), transparent 24%),
      linear-gradient(180deg, #fcfbf8 0%, #f7f6f2 38%, #f4f6f2 100%);
  color: var(--text);
}

* {
  box-sizing: border-box;
}

section[id] {
  scroll-margin-top: 92px;
}

.section-shell {
  width: min(1240px, calc(100% - 48px));
  margin: 0 auto;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 30;
  width: min(1280px, calc(100% - 32px));
  margin: 16px auto 0;
  padding: 14px 18px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  background: rgba(255, 255, 255, 0.76);
  border: 1px solid rgba(255, 255, 255, 0.55);
  backdrop-filter: blur(18px);
  border-radius: 999px;
  box-shadow: 0 12px 30px rgba(26, 38, 34, 0.08);
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
  font-weight: 800;
  letter-spacing: 0.02em;
}

.brand-mark {
  width: 42px;
  height: 42px;
  border-radius: 14px;
  overflow: hidden;
  display: grid;
  place-items: center;
  box-shadow: 0 10px 22px rgba(47, 143, 113, 0.20);
}

.brand-mark img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.topnav {
  display: flex;
  align-items: center;
  gap: 24px;
}

.topnav a {
  text-decoration: none;
  color: var(--text);
  font-size: 0.96rem;
  opacity: 0.82;
}

.topnav a:hover {
  opacity: 1;
}

.top-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}

.btn {
  border: none;
  cursor: pointer;
  transition: 0.22s ease;
  font-weight: 700;
  border-radius: 999px;
  white-space: nowrap;
  text-decoration: none;
}

.btn:hover {
  transform: translateY(-1px);
}

.btn-primary {
  color: white;
  background: linear-gradient(135deg, var(--primary), #4ea785);
  box-shadow: 0 12px 24px rgba(47, 143, 113, 0.23);
}

.btn-primary:hover {
  box-shadow: 0 16px 32px rgba(47, 143, 113, 0.28);
}

.btn-secondary {
  color: var(--text);
  background: rgba(255, 255, 255, 0.88);
  border: 1px solid rgba(24, 50, 44, 0.08);
}

.btn-ghost {
  color: var(--text);
  background: transparent;
  border: 1px solid rgba(24, 50, 44, 0.10);
}

.btn-lg {
  padding: 15px 24px;
  font-size: 1rem;
}

.top-actions .btn {
  padding: 11px 18px;
  font-size: 0.95rem;
}

.router-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.hero {
  padding: 46px 0 54px;
  display: grid;
  grid-template-columns: 1.06fr 0.94fr;
  gap: 44px;
  align-items: center;
}

.hero-copy {
  padding: 4px 0;
}

.eyebrow,
.mini-label {
  margin: 0 0 14px;
  color: var(--primary-deep);
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  font-size: 0.8rem;
}

.hero h1 {
  margin: 0;
  font-size: clamp(2.55rem, 4.65vw, 4.25rem);
  line-height: 1.04;
  letter-spacing: -0.045em;
  max-width: 15ch;
  text-wrap: balance;
}

.hero h1 span {
  display: block;
  color: #2f6959;
}

.hero-text {
  margin: 24px 0 0;
  max-width: 640px;
  font-size: 1.14rem;
  line-height: 1.8;
  color: var(--muted);
}

.hero-actions {
  margin-top: 30px;
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
}

.hero-metrics {
  margin-top: 28px;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 14px;
}

.metric-card {
  padding: 18px;
  border-radius: 24px;
  background: rgba(255, 255, 255, 0.76);
  border: 1px solid rgba(24, 50, 44, 0.06);
  box-shadow: var(--shadow-md);
}

.metric-card strong {
  display: block;
  margin-bottom: 8px;
  font-size: 1rem;
}

.metric-card span {
  display: block;
  color: var(--muted);
  font-size: 0.94rem;
  line-height: 1.6;
}

.hero-visual {
  position: relative;
}

.hero-photo-wrap {
  position: relative;
  padding: 28px;
  border-radius: 40px;
  background:
      linear-gradient(180deg, rgba(255, 255, 255, 0.82), rgba(255, 255, 255, 0.6)),
      linear-gradient(135deg, rgba(223, 241, 234, 0.9), rgba(248, 227, 210, 0.55));
  border: 1px solid rgba(255, 255, 255, 0.8);
  box-shadow: var(--shadow-lg);
}

.hero-main-photo {
  display: block;
  width: 100%;
  height: clamp(475px, 38vw, 550px);
  object-fit: cover;
  border-radius: 30px;
}

.floating-card {
  position: absolute;
  max-width: 250px;
  padding: 16px 18px;
  border-radius: 22px;
  background: rgba(255, 255, 255, 0.92);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(24, 50, 44, 0.07);
  box-shadow: 0 18px 36px rgba(23, 40, 35, 0.14);
}

.card-a {
  left: -14px;
  bottom: 32px;
}

.card-b {
  right: -14px;
  top: 34px;
}

.floating-label {
  font-size: 0.78rem;
  font-weight: 800;
  color: var(--primary-deep);
  text-transform: uppercase;
  letter-spacing: 0.08em;
  margin-bottom: 8px;
}

.floating-title {
  font-size: 0.95rem;
  line-height: 1.55;
  color: var(--text);
}

.intro-band {
  padding: 24px 0 0;
}

.intro-band-inner {
  padding: 28px 34px;
  border-radius: 34px;
  background: rgba(255, 255, 255, 0.68);
  border: 1px solid rgba(24, 50, 44, 0.06);
  box-shadow: var(--shadow-md);
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 24px;
}

.intro-band h2 {
  margin: 0;
  font-size: clamp(2rem, 3.2vw, 3rem);
  line-height: 1.08;
  letter-spacing: -0.04em;
  max-width: 12ch;
}

.intro-text-col p {
  margin: 0;
  color: var(--muted);
  font-size: 1.05rem;
  line-height: 1.9;
}

.mode-section {
  padding: 110px 0 70px;
}

.section-heading {
  margin-bottom: 28px;
}

.section-heading.center {
  text-align: center;
}

.section-heading h2 {
  margin: 0;
  font-size: clamp(2.2rem, 4vw, 4.2rem);
  line-height: 1.04;
  letter-spacing: -0.045em;
}

.section-heading p:not(.eyebrow) {
  margin: 16px 0 0;
  color: var(--muted);
  font-size: 1.05rem;
  line-height: 1.8;
}

.mode-grid {
  margin-top: 34px;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 22px;
}

.mode-card {
  position: relative;
  padding: 30px;
  border-radius: 30px;
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid rgba(24, 50, 44, 0.07);
  box-shadow: var(--shadow-md);
  transition: transform 0.2s ease, box-shadow 0.2s ease, border-color 0.2s ease;
}

.mode-card:hover {
  transform: translateY(-3px);
  box-shadow: 0 20px 40px rgba(20, 42, 35, 0.10);
  border-color: rgba(47, 143, 113, 0.22);
}

.mode-card.recommended {
  background:
      linear-gradient(180deg, rgba(223, 241, 234, 0.55), rgba(255, 255, 255, 0.86)),
      rgba(255, 255, 255, 0.92);
}

.mode-card-top {
  margin-bottom: 18px;
}

.mode-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 32px;
  padding: 0 12px;
  border-radius: 999px;
  background: rgba(47, 143, 113, 0.10);
  color: var(--primary-deep);
  font-size: 0.84rem;
  font-weight: 700;
}

.mode-badge.muted {
  background: rgba(24, 50, 44, 0.06);
  color: var(--text);
}

.mode-icon {
  width: 62px;
  height: 62px;
  border-radius: 18px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 18px;
}

.mode-icon.elder {
  background: var(--blue-soft);
  color: #2f8f71;
}

.mode-icon.normal {
  background: #eefcf3;
  color: #16a34a;
}

.mode-card h3 {
  margin: 0;
  font-size: 1.55rem;
  line-height: 1.2;
}

.mode-desc {
  margin: 12px 0 0;
  font-size: 1rem;
  line-height: 1.75;
  color: var(--text);
}

.mode-detail {
  margin: 10px 0 0;
  font-size: 0.97rem;
  line-height: 1.75;
  color: var(--muted);
}

.mode-points {
  list-style: none;
  padding: 0;
  margin: 22px 0 26px;
  display: grid;
  gap: 10px;
}

.mode-points li {
  position: relative;
  padding-left: 22px;
  color: var(--text);
  line-height: 1.6;
}

.mode-points li::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0.72em;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: linear-gradient(135deg, var(--accent), #f4c59a);
  transform: translateY(-50%);
}

.mode-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 50px;
  padding: 0 22px;
  border-radius: 16px;
  background: #ffffff;
  color: var(--text);
  border: 1px solid rgba(24, 50, 44, 0.10);
  text-decoration: none;
  font-weight: 700;
  transition: 0.18s ease;
}

.mode-button:hover {
  transform: translateY(-1px);
}

.mode-button.primary {
  background: linear-gradient(135deg, var(--primary), #4ea785);
  border-color: transparent;
  color: #fff;
  box-shadow: 0 12px 24px rgba(47, 143, 113, 0.22);
}

.feature-stack {
  padding: 40px 0 60px;
}

.feature-row {
  display: grid;
  grid-template-columns: 0.96fr 1.04fr;
  gap: 52px;
  align-items: center;
  margin-bottom: 88px;
}

.feature-row.reverse {
  grid-template-columns: 1.04fr 0.96fr;
}

.feature-row.reverse .feature-image-wrap {
  order: 2;
}

.feature-row.reverse .feature-copy {
  order: 1;
}

.feature-image-wrap {
  position: relative;
}

.feature-image {
  display: block;
  width: 100%;
  height: 520px;
  object-fit: cover;
  border-radius: 34px;
  box-shadow: var(--shadow-lg);
}

.feature-copy {
  padding: 18px 0;
}

.feature-copy h2 {
  margin: 0;
  font-size: clamp(2.2rem, 4vw, 4rem);
  line-height: 1.04;
  letter-spacing: -0.04em;
  max-width: 11ch;
}

.feature-text {
  margin: 20px 0 0;
  color: var(--muted);
  line-height: 1.9;
  font-size: 1.08rem;
  max-width: 560px;
}

.feature-points {
  list-style: none;
  padding: 0;
  margin: 28px 0 0;
  display: grid;
  gap: 14px;
}

.feature-points li {
  position: relative;
  padding-left: 24px;
  color: var(--text);
  line-height: 1.7;
}

.feature-points li::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0.72em;
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: linear-gradient(135deg, var(--primary), #74c4a4);
  transform: translateY(-50%);
}

.split-highlight {
  padding: 16px 0 100px;
  display: grid;
  grid-template-columns: 1.02fr 0.98fr;
  gap: 28px;
}

.split-card {
  border-radius: 34px;
  overflow: hidden;
  background: rgba(255, 255, 255, 0.76);
  border: 1px solid rgba(24, 50, 44, 0.06);
  box-shadow: var(--shadow-md);
}

.split-copy {
  padding: 42px;
}

.split-copy h2 {
  margin: 0;
  font-size: clamp(2rem, 3.4vw, 3.35rem);
  line-height: 1.08;
  letter-spacing: -0.04em;
  max-width: 12ch;
}

.split-copy p:not(.eyebrow) {
  margin: 20px 0 0;
  color: var(--muted);
  line-height: 1.85;
  font-size: 1.02rem;
}

.split-image img {
  display: block;
  width: 100%;
  height: 100%;
  min-height: 520px;
  object-fit: cover;
}

.bullet-grid {
  margin-top: 28px;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 18px 20px;
}

.bullet-item {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  color: var(--text);
  line-height: 1.6;
}

.bullet-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
  margin-top: 7px;
  background: linear-gradient(135deg, var(--accent), #f4c59a);
  flex-shrink: 0;
}

.workflow-section {
  padding: 120px 0;
  background:
      linear-gradient(180deg, rgba(223, 241, 234, 0.38), rgba(255, 255, 255, 0)),
      linear-gradient(180deg, transparent, transparent);
}

.workflow-grid {
  margin-top: 38px;
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 18px;
}

.workflow-card {
  padding: 28px;
  border-radius: 28px;
  background: rgba(255, 255, 255, 0.82);
  border: 1px solid rgba(24, 50, 44, 0.06);
  box-shadow: var(--shadow-md);
}

.workflow-number {
  width: 56px;
  height: 56px;
  border-radius: 18px;
  display: grid;
  place-items: center;
  font-size: 1rem;
  font-weight: 800;
  color: var(--primary-deep);
  background: var(--mint-soft);
  margin-bottom: 18px;
}

.workflow-card h3 {
  margin: 0;
  font-size: 1.16rem;
}

.workflow-card p {
  margin: 12px 0 0;
  color: var(--muted);
  line-height: 1.75;
  font-size: 0.97rem;
}

.evidence-banner {
  padding: 0 0 110px;
}

.evidence-inner {
  padding: 38px;
  border-radius: 36px;
  background:
      linear-gradient(135deg, rgba(47, 143, 113, 0.10), rgba(238, 167, 106, 0.12)),
      rgba(255, 255, 255, 0.7);
  border: 1px solid rgba(24, 50, 44, 0.06);
  display: grid;
  grid-template-columns: 1.08fr 0.92fr;
  gap: 26px;
  align-items: center;
}

.evidence-copy h2 {
  margin: 0;
  font-size: clamp(2rem, 3.2vw, 3.25rem);
  line-height: 1.06;
  letter-spacing: -0.04em;
  max-width: 12ch;
}

.evidence-copy p:not(.eyebrow) {
  margin: 18px 0 0;
  color: var(--muted);
  line-height: 1.85;
  max-width: 580px;
}

.evidence-panel {
  padding: 26px;
  border-radius: 28px;
  background: rgba(255, 255, 255, 0.9);
  border: 1px solid rgba(24, 50, 44, 0.06);
  box-shadow: var(--shadow-md);
}

.evidence-answer {
  padding: 16px 18px;
  border-radius: 18px;
  background: var(--mint-soft);
  font-weight: 700;
  color: var(--primary-deep);
}

.evidence-source {
  margin-top: 14px;
  padding: 16px 18px;
  border-radius: 18px;
  background: rgba(24, 50, 44, 0.04);
  color: var(--muted);
  line-height: 1.75;
}

.final-cta {
  padding: 0 0 90px;
  display: grid;
  grid-template-columns: 0.96fr 1.04fr;
  gap: 30px;
  align-items: center;
}

.final-cta-copy h2 {
  margin: 0;
  font-size: clamp(2.3rem, 4vw, 4.35rem);
  line-height: 1.04;
  letter-spacing: -0.045em;
  max-width: 11ch;
}

.final-cta-copy p:not(.eyebrow) {
  margin: 18px 0 0;
  color: var(--muted);
  line-height: 1.9;
  font-size: 1.06rem;
  max-width: 620px;
}

.final-cta-image-wrap {
  position: relative;
}

.final-cta-image {
  width: 100%;
  height: 540px;
  object-fit: cover;
  border-radius: 34px;
  box-shadow: var(--shadow-lg);
  display: block;
}

@media (max-width: 1180px) {
  .hero,
  .feature-row,
  .feature-row.reverse,
  .split-highlight,
  .evidence-inner,
  .final-cta {
    grid-template-columns: 1fr;
  }

  .feature-row.reverse .feature-image-wrap,
  .feature-row.reverse .feature-copy {
    order: initial;
  }

  .workflow-grid,
  .hero-metrics,
  .mode-grid {
    grid-template-columns: repeat(2, 1fr);
  }

  .topnav {
    display: none;
  }

  .intro-band-inner {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 820px) {
  .section-shell {
    width: min(100% - 28px, 1240px);
  }

  .topbar {
    width: min(100% - 18px, 1280px);
    border-radius: 24px;
    padding: 14px;
    display: grid;
    grid-template-columns: auto 1fr;
    gap: 8px;
  }

  .top-actions {
    justify-content: flex-end;
    gap: 6px;
  }

  .top-actions .btn {
    padding: 8px 12px;
    font-size: 0.95rem;
  }

  .hero-metrics {
    grid-template-columns: 1fr;
  }

  .hero {
    padding-top: 28px;
    gap: 26px;
  }

  .hero-main-photo {
    height: 420px;
  }

  .feature-image {
    height: 380px;
  }

  .split-image img,
  .final-cta-image {
    min-height: auto;
    height: 360px;
  }

  .floating-card {
    position: static;
    max-width: none;
    margin-top: 14px;
  }

  .hero-photo-wrap {
    padding: 18px;
  }

  .workflow-grid,
  .mode-grid,
  .bullet-grid {
    grid-template-columns: 1fr;
  }

  .split-copy,
  .evidence-inner,
  .workflow-card,
  .mode-card,
  .intro-band-inner {
    padding-left: 22px;
    padding-right: 22px;
  }
}
@media (max-width: 380px) {
  .brand-mark { display: none; }
  .top-actions .btn { padding: 8px 9px; }
}
</style>