import { ref } from "vue";
import { apiListSpaceDocuments } from "../../apiContract";

export function createDocuments(ctx) {
    const documentsSpaceId = ref("");
    const documentsItems = ref([]);
    const documentsLoading = ref(false);

    function setFromResponse(resp) {
        documentsItems.value = Array.isArray(resp?.items) ? resp.items : [];
    }

    async function doListSpaceDocuments() {
        try {
            documentsLoading.value = true;
            const sid = String(documentsSpaceId.value || ctx.spaceId.value || "").trim();
            if (!sid) throw new Error("space_id is required");

            const resp = await apiListSpaceDocuments(
                {
                    apiPrefix: ctx.apiPrefix.value,
                    apiKeyHeader: ctx.apiKeyHeader.value,
                    apiKey: ctx.apiKey.value,
                    spaceId: sid,
                },
                sid
            );

            ctx.setOk(resp);
            setFromResponse(resp);
        } catch (e) {
            ctx.setErr(e);
        } finally {
            documentsLoading.value = false;
        }
    }

    return {
        documentsSpaceId,
        documentsItems,
        documentsLoading,
        doListSpaceDocuments,
    };
}