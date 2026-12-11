// Presentation only: does not authorize or start an update.
type RemoteInfo = { remote_available?: boolean; auto_apply?: boolean; new_version?: string; check_state?: string; download_size?: number }
export function remoteUpdateLabel(info: RemoteInfo | null, failed = false): string {
  if (failed || info?.check_state === "unavailable") return "Retry updates"
  if (info?.remote_available) return info.auto_apply && info.new_version ? "Update to " + info.new_version : "New release"
  return info?.check_state === "current" ? "Up to date" : "Check updates"
}
export function updateConfirmation(info: RemoteInfo): string {
  const size = info.download_size
  const sizeText = typeof size === "number" && Number.isSafeInteger(size) && size > 0
    ? " (" + (size / 1_000_000).toFixed(1) + " MB download)" : ""
  return "Install " + (info.new_version ?? "") + sizeText + "? Crownlab will close, verify the update and restart."
}
