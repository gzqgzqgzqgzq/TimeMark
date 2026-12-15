import { apiMarkOnboardingStep } from "../apiContract.ts";

/**
 * Fire-and-forget: mark an onboarding step as done.
 * @param {import("../apiContract.ts").ApiConfig} cfg
 * @param {number} step  1-5
 */
export function markOnboardingStep(cfg, step) {
  apiMarkOnboardingStep(cfg, step).catch(() => {});
}
