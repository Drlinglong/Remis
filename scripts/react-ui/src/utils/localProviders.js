export const DISCOVERABLE_LOCAL_PROVIDERS = ['strata', 'basalt'];
export const LOCAL_OPENAI_PROVIDERS = [
  'lm_studio', 'vllm', 'koboldcpp', 'oobabooga', 'text-generation-webui',
  ...DISCOVERABLE_LOCAL_PROVIDERS,
];
export const LOCAL_PROVIDERS = ['ollama', ...LOCAL_OPENAI_PROVIDERS];

export const isConcreteOpenAIEndpoint = (providerId, apiUrl) => {
  if (!LOCAL_OPENAI_PROVIDERS.includes(providerId) || !apiUrl) return false;
  const normalized = apiUrl.trim().replace(/\/+$/, '').toLowerCase();
  return ['/responses', '/chat/completions'].some((endpoint) => normalized.endsWith(endpoint));
};

export const applyDiscoveredModels = (form, models) => ({
  ...form,
  models: [...new Set([...form.models, ...models])],
  selectedModel: form.selectedModel || models[0],
});
