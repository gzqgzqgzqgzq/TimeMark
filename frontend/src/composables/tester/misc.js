import { apiHealth, apiPing, apiDebugSettings } from "../../apiContract";

/**
 * Small utility endpoints (health/ping/debug).
 */
export function createMisc(ctx) {
  async function doGetHealth() {
    try {
            const path = ctx.healthPath.value || "/health";
      const isDefault = path === "/health" || path === "/v1/health";
      const res = isDefault
        ? await apiHealth(ctx.cfg.value)
        : await ctx.requestNoBody("GET", path, { includeSpace: false });
      ctx.setOk(res);
      ctx.rightTab.value = "last";
    } catch (e) {
      ctx.setErr(e);
    }
  }

  async function doGetPing() {
    try {
            const path = ctx.pingPath.value || "/ping";
      const isDefault = path === "/ping" || path === "/v1/ping";
      const res = isDefault
        ? await apiPing(ctx.cfg.value)
        : await ctx.requestNoBody("GET", path, { includeSpace: false });
      ctx.setOk(res);
      ctx.rightTab.value = "last";
    } catch (e) {
      ctx.setErr(e);
    }
  }

  async function doGetDebugSettings() {
    try {
            const path = ctx.debugSettingsPath.value || "/debug/settings";
      const isDefault = path === "/debug/settings" || path === "/v1/debug/settings";
      const res = isDefault
        ? await apiDebugSettings(ctx.cfg.value)
        : await ctx.requestNoBody("GET", path, { includeSpace: false });
      ctx.setOk(res);
      ctx.rightTab.value = "last";
    } catch (e) {
      ctx.setErr(e);
    }
  }

  return { doGetHealth, doGetPing, doGetDebugSettings };
}
