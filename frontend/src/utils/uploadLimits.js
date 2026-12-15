export const UPLOAD_MAX_BYTES = 1 * 1024 * 1024;

export function formatFileSize(bytes) {
  const units = ["B", "KB", "MB", "GB"];
  let value = Math.max(0, Number(bytes || 0));
  let index = 0;

  while (value >= 1024 && index < units.length - 1) {
    value /= 1024;
    index += 1;
  }

  if (index === 0) return `${Math.round(value)} ${units[index]}`;
  return `${value.toFixed(1).replace(/\.0$/, "")} ${units[index]}`;
}

export function uploadLimitLabel() {
  return formatFileSize(UPLOAD_MAX_BYTES);
}

export function getUploadSizeError(file) {
  if (!file || Number(file.size || 0) <= UPLOAD_MAX_BYTES) return "";
  return (
    `The selected file is ${formatFileSize(file.size)}. ` +
    `The upload limit is ${uploadLimitLabel()}. Please choose a smaller file.`
  );
}

export function isWithinUploadLimit(file) {
  return !getUploadSizeError(file);
}
