// frontend/src/utils/exif.js
import exifr from "exifr";

/**
 * English: Format a JS Date into <input type="datetime-local"> value: "YYYY-MM-DDTHH:MM".
 */
export function formatDatetimeLocal(d) {
    if (!d || !(d instanceof Date) || Number.isNaN(d.getTime())) return "";
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/**
 * English: Upsert (replace if exists, otherwise append) a tagged EXIF line in caption.
 * Example tagPrefix: "[EXIF GPS]" or "[EXIF CAMERA]"
 */
export function upsertExifLine(caption, tagPrefix, newLine) {
    const cap = String(caption || "");
    const lines = cap
        .split(/\r?\n/)
        .map((l) => l.trim())
        .filter((l) => l.length > 0);

    const filtered = lines.filter((l) => !l.startsWith(tagPrefix));
    if (newLine && String(newLine).trim()) filtered.push(String(newLine).trim());
    return filtered.join("\n").trim();
}

/**
 * English: Extract EXIF info from a File (best-effort).
 * Returns ready-to-use strings matching backend tags.
 */
export async function extractExifFromFile(file) {
    // English: exifr.parse returns an object that may include DateTimeOriginal + gps latitude/longitude.
    const exif = await exifr.parse(file, { tiff: true, ifd0: true, exif: true, gps: true });

    if (!exif) {
        return { capturedAtLocal: "", gpsLine: "", cameraLine: "", raw: null };
    }

    // English: Try common datetime tags.
    const dt =
        exif.DateTimeOriginal ||
        exif.CreateDate ||
        exif.ModifyDate ||
        exif.DateTimeDigitized ||
        exif.DateTime;

    const date = dt instanceof Date ? dt : dt ? new Date(dt) : null;
    const capturedAtLocal = date ? formatDatetimeLocal(date) : "";

    const lat = typeof exif.latitude === "number" ? exif.latitude : null;
    const lon = typeof exif.longitude === "number" ? exif.longitude : null;
    const gpsLine = lat != null && lon != null ? `[EXIF GPS] ${lat.toFixed(6)},${lon.toFixed(6)}` : "";

    const make = (exif.Make || exif.make || "").toString().trim();
    const model = (exif.Model || exif.model || "").toString().trim();
    const camera = [make, model].filter(Boolean).join(" ").trim();
    const cameraLine = camera ? `[EXIF CAMERA] ${camera}` : "";

    return { capturedAtLocal, gpsLine, cameraLine, raw: exif };
}

/**
 * English: Remove previously auto-filled EXIF lines from caption.
 * Keeps user-written caption lines.
 */
export function stripExifLines(caption) {
    const cap = String(caption || "");
    const lines = cap.split(/\r?\n/);

    const kept = lines
        .map((l) => l.trim())
        .filter((l) => l.length > 0)
        .filter((l) => !l.startsWith("[EXIF GPS]") && !l.startsWith("[EXIF CAMERA]"));

    return kept.join("\n").trim();
}
