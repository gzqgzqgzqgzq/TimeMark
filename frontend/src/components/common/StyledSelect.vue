<template>
  <div
    ref="rootEl"
    class="styled-select"
    :class="[
      `styled-select--${variant}`,
      { 'is-open': open, 'is-disabled': disabled, 'is-empty': isEmptyValue }
    ]"
  >
    <button
      class="styled-select-trigger"
      type="button"
      :disabled="disabled"
      :aria-expanded="open ? 'true' : 'false'"
      aria-haspopup="listbox"
      @click="toggleOpen"
      @keydown="handleTriggerKeydown"
    >
      <span class="styled-select-value">{{ selectedLabel }}</span>
      <span class="styled-select-arrow" aria-hidden="true">
        <svg viewBox="0 0 20 20" focusable="false">
          <path d="M5.5 7.5L10 12L14.5 7.5" />
        </svg>
      </span>
    </button>

    <Transition name="styled-select-menu">
      <div v-if="open" class="styled-select-menu" role="listbox">
        <button
          v-for="option in normalizedOptions"
          :key="option.value"
          class="styled-select-option"
          type="button"
          role="option"
          :disabled="option.disabled"
          :aria-selected="String(option.value) === String(modelValue)"
          :class="{
            'is-selected': String(option.value) === String(modelValue),
            'is-placeholder': option.value === '',
          }"
          @click="selectOption(option)"
        >
          <span>{{ option.label }}</span>
          <span v-if="String(option.value) === String(modelValue)" class="styled-select-check" aria-hidden="true">✓</span>
        </button>
      </div>
    </Transition>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from "vue";

const props = defineProps({
  modelValue: {
    type: [String, Number, Boolean],
    default: "",
  },
  options: {
    type: Array,
    default: () => [],
  },
  placeholder: {
    type: String,
    default: "Select an option",
  },
  disabled: {
    type: Boolean,
    default: false,
  },
  variant: {
    type: String,
    default: "default",
    validator: (value) => ["default", "modal", "compact", "dark"].includes(value),
  },
});

const emit = defineEmits(["update:modelValue", "change"]);

const rootEl = ref(null);
const open = ref(false);

const normalizedOptions = computed(() => {
  return props.options
    .map((option) => {
      if (typeof option === "string" || typeof option === "number" || typeof option === "boolean") {
        return {
          value: option,
          label: String(option),
          disabled: false,
        };
      }

      return {
        value: option?.value ?? "",
        label: String(option?.label ?? option?.value ?? ""),
        disabled: !!option?.disabled,
      };
    })
    .filter((option) => option.label || option.value === "");
});

const selectedOption = computed(() => {
  return normalizedOptions.value.find((option) => String(option.value) === String(props.modelValue));
});

const selectedLabel = computed(() => selectedOption.value?.label || props.placeholder);
const isEmptyValue = computed(() => !String(props.modelValue ?? ""));

function toggleOpen() {
  if (props.disabled) return;
  open.value = !open.value;
}

function closeMenu() {
  open.value = false;
}

function selectOption(option) {
  if (!option || option.disabled) return;
  emit("update:modelValue", option.value);
  emit("change", option.value);
  closeMenu();
}

function selectByOffset(offset) {
  const selectable = normalizedOptions.value.filter((option) => !option.disabled);
  if (!selectable.length) return;

  const currentIndex = selectable.findIndex((option) => String(option.value) === String(props.modelValue));
  const nextIndex = currentIndex < 0
    ? (offset > 0 ? 0 : selectable.length - 1)
    : (currentIndex + offset + selectable.length) % selectable.length;

  selectOption(selectable[nextIndex]);
}

function handleTriggerKeydown(event) {
  if (props.disabled) return;

  if (["Enter", " "].includes(event.key)) {
    event.preventDefault();
    toggleOpen();
    return;
  }

  if (event.key === "Escape") {
    closeMenu();
    return;
  }

  if (event.key === "ArrowDown") {
    event.preventDefault();
    open.value = true;
    selectByOffset(1);
    return;
  }

  if (event.key === "ArrowUp") {
    event.preventDefault();
    open.value = true;
    selectByOffset(-1);
  }
}

function handleDocumentClick(event) {
  const root = rootEl.value;
  if (!root || root.contains(event.target)) return;
  closeMenu();
}

onMounted(() => {
  document.addEventListener("click", handleDocumentClick);
});

onBeforeUnmount(() => {
  document.removeEventListener("click", handleDocumentClick);
});
</script>

<style scoped>
.styled-select {
  position: relative;
  width: 100%;
  min-width: 0;
  font-family: inherit;
}

.styled-select-trigger {
  width: 100%;
  min-height: 46px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  border: 1px solid #b6e2d2;
  border-radius: 14px;
  padding: 10px 12px 10px 14px;
  background: #ffffff;
  color: #18322c;
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.15s ease, box-shadow 0.15s ease, background 0.15s ease;
}

.styled-select-value {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.styled-select-arrow {
  width: 22px;
  height: 22px;
  flex: 0 0 auto;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #2f8f71;
  line-height: 1;
  transform-origin: 50% 50%;
  transition: transform 0.15s ease, color 0.15s ease;
}

.styled-select-arrow svg {
  width: 16px;
  height: 16px;
  display: block;
  overflow: visible;
  transform-origin: 50% 50%;
}

.styled-select-arrow path {
  fill: none;
  stroke: currentColor;
  stroke-width: 2.2;
  stroke-linecap: round;
  stroke-linejoin: round;
}

.styled-select.is-open .styled-select-trigger,
.styled-select-trigger:focus-visible {
  outline: none;
  border-color: #4ea785;
  box-shadow: 0 0 0 4px rgba(47, 143, 113, 0.13);
}

.styled-select.is-open .styled-select-arrow {
  color: #2f8f71;
  transform: rotate(180deg);
}

.styled-select.is-empty .styled-select-value {
  color: #64748b;
}

.styled-select.is-disabled .styled-select-trigger {
  cursor: not-allowed;
  opacity: 0.58;
  background: #f8fafc;
}

.styled-select-menu {
  position: absolute;
  left: 0;
  right: 0;
  top: calc(100% + 8px);
  z-index: 40;
  max-height: 260px;
  overflow-y: auto;
  padding: 8px;
  border: 1px solid #b6e2d2;
  border-radius: 16px;
  background: #ffffff;
  box-shadow: 0 18px 42px rgba(15, 23, 42, 0.16);
}

.styled-select-option {
  width: 100%;
  min-height: 38px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  border: none;
  border-radius: 12px;
  padding: 9px 10px;
  background: transparent;
  color: #18322c;
  font: inherit;
  font-size: 0.94rem;
  text-align: left;
  cursor: pointer;
  transition: background 0.15s ease, color 0.15s ease, transform 0.15s ease;
}

.styled-select-option:hover:not(:disabled),
.styled-select-option:focus-visible {
  outline: none;
  background: #f0faf6;
}

.styled-select-option.is-selected {
  background: #dff1ea;
  color: #1f6d56;
  font-weight: 700;
}

.styled-select-option.is-placeholder:not(.is-selected) {
  color: #64748b;
}

.styled-select-option:disabled {
  cursor: not-allowed;
  opacity: 0.45;
}

.styled-select-check {
  color: #2f8f71;
  font-weight: 900;
}

.styled-select-menu-enter-active,
.styled-select-menu-leave-active {
  transition: opacity 0.14s ease, transform 0.14s ease;
}

.styled-select-menu-enter-from,
.styled-select-menu-leave-to {
  opacity: 0;
  transform: translateY(-4px) scale(0.98);
}

.styled-select--modal .styled-select-trigger {
  min-height: 48px;
  border-color: #e2e8f0;
  border-radius: 12px;
  padding: 0 12px 0 14px;
  background: #f8fafc;
  color: #1e293b;
  font-size: 16px;
}

.styled-select--modal .styled-select-menu {
  border-color: #e2e8f0;
  border-radius: 14px;
}

.styled-select--compact .styled-select-trigger {
  min-height: 40px;
  border-color: #cbd5e1;
  border-radius: 12px;
  padding: 8px 10px 8px 12px;
  background: #ffffff;
  font-size: 0.92rem;
}

.styled-select--compact .styled-select-menu {
  max-height: 220px;
  border-color: #cbd5e1;
}

.styled-select--dark .styled-select-trigger {
  min-height: 36px;
  border-color: rgba(148, 163, 184, 0.25);
  border-radius: 10px;
  padding: 8px 10px;
  background: rgba(2, 6, 23, 0.55);
  color: #e2e8f0;
  font-size: 12px;
}

.styled-select--dark .styled-select-arrow {
  color: #6ee7b7;
}

.styled-select--dark .styled-select-menu {
  border-color: rgba(148, 163, 184, 0.25);
  background: #0f172a;
  box-shadow: 0 18px 42px rgba(0, 0, 0, 0.35);
}

.styled-select--dark .styled-select-option {
  color: #e2e8f0;
}

.styled-select--dark .styled-select-option:hover:not(:disabled),
.styled-select--dark .styled-select-option:focus-visible {
  background: rgba(59, 130, 246, 0.18);
}

.styled-select--dark .styled-select-option.is-selected {
  background: rgba(59, 130, 246, 0.28);
  color: #dbeafe;
}
</style>
