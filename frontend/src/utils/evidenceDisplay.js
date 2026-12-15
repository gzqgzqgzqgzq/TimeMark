// Helpers for evidence labels shown to users.
// English: raw IDs remain in state/payloads for backend actions, but UI should show stable labels.

export function getImageAssetId(item) {
  return String(
    item?.asset_id ||
    item?.assetId ||
    item?.id ||
    item?.asset_id_raw ||
    ""
  ).trim();
}

export function getImageCaption(item) {
  return String(
    item?.caption ||
    item?.title ||
    item?.name ||
    ""
  ).trim();
}

export function getIdVariants(value) {
  const raw = String(value || "").trim();
  if (!raw) return [];

  const set = new Set([raw]);
  if (raw.toLowerCase().startsWith("img:")) {
    const withoutPrefix = raw.slice(4).trim();
    if (withoutPrefix) set.add(withoutPrefix);
  }
  if (raw.includes("::")) {
    const tail = raw.split("::").pop()?.trim();
    if (tail) set.add(tail);
  }
  return Array.from(set).filter(Boolean);
}

export function addIdVariantsToMap(map, value, index) {
  for (const key of getIdVariants(value)) {
    if (!map.has(key)) map.set(key, index);
  }
}


export function looksLikeInternalPersonReference(value) {
  const raw = String(value || "").trim();
  if (!raw) return false;

  const lower = raw.toLowerCase();
  if (lower.startsWith("img:")) return false;
  if (lower.includes("asset-")) return false;
  if (/::c\d{4}$/i.test(raw)) return false;

  // Examples:
  // - space_default::1d41a3e9cde94ca1289b52ee8007517e
  // - space_xxx::person-abc123
  // - person-abc123 / cluster-abc123 / face-abc123
  if (/^(person|cluster|face)-[a-z0-9_-]{6,}$/i.test(raw)) return true;
  if (/^[a-z0-9_.-]+::(person|cluster|face)-[a-z0-9_-]{6,}$/i.test(raw)) return true;
  if (/^[a-z0-9_.-]+::[a-f0-9]{16,}$/i.test(raw)) return true;

  return false;
}

export function buildImageEvidenceItems(images) {
  return (Array.isArray(images) ? images : []).map((item, idx) => {
    const assetId = getImageAssetId(item);
    const caption = getImageCaption(item);
    const index = idx + 1;
    const label = `Picture ${index}`;

    return {
      key: assetId || `image-${index}`,
      index,
      label,
      assetId,
      caption,
      title: caption || label,
      item,
    };
  });
}

export function buildImageCitationIndexMap(imageItems) {
  const map = new Map();
  for (const image of Array.isArray(imageItems) ? imageItems : []) {
    const item = image?.item || image;
    const index = Number(image?.index) || 0;
    if (!index) continue;

    addIdVariantsToMap(map, image?.assetId, index);
    addIdVariantsToMap(map, item?.asset_id, index);
    addIdVariantsToMap(map, item?.assetId, index);
    addIdVariantsToMap(map, item?.asset_id_raw, index);
    addIdVariantsToMap(map, item?.asset_id_canon, index);
    addIdVariantsToMap(map, item?.canonical_id, index);
    addIdVariantsToMap(map, item?.canonicalId, index);
    addIdVariantsToMap(map, item?.id, index);
  }
  return map;
}

export function formatAnswerPartsWithEvidence(answer, textCitationIndexMap, imageCitationIndexMap) {
  const text = String(answer || "");
  if (!text) return [];

  const regex = /\[([^\[\]]+)\]/g;
  const parts = [];
  let lastIndex = 0;
  let match;

  while ((match = regex.exec(text)) !== null) {
    const fullMatch = match[0];
    const rawKey = String(match[1] || "").trim();
    const start = match.index;
    const end = start + fullMatch.length;

    if (start > lastIndex) {
      parts.push({ type: "text", text: text.slice(lastIndex, start) });
    }

    if (/^img\s*:/i.test(rawKey)) {
      const imageRef = rawKey.replace(/^img\s*:/i, "").trim();
      let imageIndex = 0;
      for (const key of getIdVariants(imageRef)) {
        imageIndex = imageCitationIndexMap?.get(key) || 0;
        if (imageIndex) break;
      }

      if (imageIndex) {
        parts.push({ type: "imageCitation", rawKey, imageIndex });
      } else {
        parts.push({ type: "text", text: fullMatch });
      }
    } else {
      let sourceIndex = 0;
      for (const key of getIdVariants(rawKey)) {
        sourceIndex = textCitationIndexMap?.get(key) || 0;
        if (sourceIndex) break;
      }

      if (sourceIndex) {
        parts.push({ type: "citation", rawKey, sourceIndex });
      } else if (looksLikeInternalPersonReference(rawKey)) {
        // English: Person ids are internal relationship metadata. Keep them in state,
        // but never render raw ids in the user-facing answer.
        parts.push({ type: "hiddenReference", rawKey });
      } else {
        parts.push({ type: "text", text: fullMatch });
      }
    }

    lastIndex = end;
  }

  if (lastIndex < text.length) {
    parts.push({ type: "text", text: text.slice(lastIndex) });
  }

  return parts;
}
