export function isProviderKeyMissing(status) {
  return Boolean(status && !status.is_keyless && !status.api_key_optional && !status.has_key);
}
